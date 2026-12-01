# Mã hóa cả tệp hoặc một giá trị bằng encrypt_string

Khi quản lý nhiều máy bằng Ansible, playbook thường cần mật khẩu cơ sở dữ liệu, token API, khóa truy cập dịch vụ hoặc các tham số chứa thông tin nhạy cảm. Nếu ghi thẳng những giá trị này vào **inventory**, **group_vars**, **host_vars** hay **roles**, người đọc kho mã nguồn có thể lấy được bí mật ngay cả khi không có quyền truy cập máy chủ. **Ansible Vault** cho phép mã hóa dữ liệu được lưu cùng cấu hình và giải mã khi Ansible thực thi với mật khẩu hoặc nguồn khóa hợp lệ.

Có hai cách tổ chức dữ liệu mã hóa thường gặp:

- **Mã hóa toàn bộ tệp** bằng **ansible-vault encrypt**: thích hợp khi hầu hết nội dung của một tệp là nhạy cảm hoặc muốn che toàn bộ cấu trúc của tệp.
- **Mã hóa một giá trị** bằng **ansible-vault encrypt_string**: thích hợp khi chỉ vài trường bí mật cần mã hóa, còn tên biến và cấu hình thông thường vẫn cần đọc, review và sửa dễ dàng.

Bài thuộc chương **Ansible Vault** của module quản lý cấu hình hạ tầng bằng Ansible. Các ví dụ kết hợp Vault với inventory, biến YAML/Jinja2, playbook, roles, kiểm tra trước khi chạy và vận hành nhất quán trên nhiều máy.

> **Phạm vi bảo vệ:** Vault mã hóa nội dung *khi lưu trữ* trong file hoặc repository. Khi playbook chạy, Ansible phải giải mã để dùng giá trị. Vault không tự che bí mật trong log, kết quả module, file đích, biến môi trường hoặc output từ lệnh khác.

## 1. Chọn cách mã hóa nào?

| Tiêu chí | Mã hóa toàn bộ tệp | Mã hóa một giá trị bằng encrypt_string |
| --- | --- | --- |
| Lệnh chính | **ansible-vault encrypt path/to/file.yml** | **ansible-vault encrypt_string --name ten_bien** hoặc **--stdin-name ten_bien** |
| Kết quả | File chứa dữ liệu mã hóa, bắt đầu bằng header Vault | Một cặp khóa YAML có giá trị dạng **!vault** và khối ciphertext |
| Mức độ hiển thị khi review | Không thấy tên biến và cấu trúc YAML bên trong | Vẫn thấy tên biến, các trường không mã hóa và vị trí bí mật |
| Phù hợp | File secrets riêng, credential bundle, dữ liệu nhạy cảm gần như toàn bộ | File group_vars/host_vars có cả cấu hình công khai lẫn một vài secrets |
| Cách dùng trong playbook | Ansible đọc và giải mã file khi được nạp qua cơ chế hỗ trợ Vault | Ansible giải mã scalar **!vault** khi giá trị được sử dụng |
| Bảo trì | Thường dùng **ansible-vault edit/view/rekey** để quản lý | Sửa các trường thường như YAML; khi đổi bí mật phải tạo lại khối **!vault** |
| Rủi ro cần kiểm soát | Dễ che hết thay đổi nội dung trong Git diff | Có thể lộ bí mật ở phần YAML không được mã hóa hoặc trong comment |

Không có lựa chọn nào mặc định “an toàn hơn” trong mọi tình huống. Quyết định phụ thuộc vào ranh giới dữ liệu nhạy cảm, cách nhóm kiểm tra thay đổi, số lượng biến, quy trình quản lý khóa và nhu cầu vận hành.

## 2. Chuẩn bị mô hình ví dụ

Giả sử cần triển khai cấu hình cho nhóm máy **app**. Ứng dụng có một mật khẩu cơ sở dữ liệu mang tên biến **vault_app_db_password**. Cây thư mục project có thể như sau:

~~~text
ansible-project/
├── inventory.ini
├── site.yml
├── templates/
│   └── app.conf.j2
└── group_vars/
    └── prod/
        └── vault.yml
~~~

Inventory minh họa:

~~~ini
[prod:children]
app

[app]
app01 ansible_host=192.0.2.21 ansible_user=deploy
app02 ansible_host=192.0.2.22 ansible_user=deploy
~~~

Các địa chỉ **192.0.2.x** chỉ dùng trong tài liệu; hãy thay bằng thông tin kết nối thật. Trong ví dụ này, **app** là nhóm con của **prod**, nên host ở nhóm **app** cũng thuộc **prod**. Ansible có thể tự tìm các file hợp lệ trong **group_vars/prod/** khi inventory/playbook được tổ chức đúng đường dẫn.

Ví dụ dùng tên biến tiền tố **vault_** để phân biệt dữ liệu bí mật với cấu hình thông thường; đây là quy ước đặt tên, **không phải cơ chế bảo mật**. Người đọc nên giữ tên biến nhất quán giữa file Vault, playbook và role dùng giá trị đó.

### Hai thành phần mật khẩu khác nhau

- **Mật khẩu Vault**: cho phép Ansible giải mã ciphertext; không phải mật khẩu đăng nhập ứng dụng.
- **Mật khẩu ứng dụng/cơ sở dữ liệu**: chính là nội dung bí mật được mã hóa rồi truyền cho task/module ở thời điểm cần dùng.

Nếu mật khẩu Vault bị tiết lộ cùng file ciphertext, dữ liệu bên trong có nguy cơ bị giải mã. Cần bảo vệ cả file mã hóa, quyền truy cập repository và nguồn cung cấp khóa.

## 3. Cách 1: mã hóa toàn bộ file YAML với ansible-vault encrypt

Giả sử tạo file **group_vars/prod/vault.yml** ban đầu:

~~~yaml
# group_vars/prod/vault.yml — chỉ dùng tạm thời trước khi mã hóa
---
vault_app_db_password: "DEMO_ONLY_REPLACE_ME"
vault_app_api_token: "DEMO_TOKEN_ONLY"
~~~

Đây là các giá trị giả để học. Trong công việc thật, đừng commit tệp chứa mật khẩu chưa mã hóa và tránh để plaintext tồn tại trong bản sao lưu, terminal history hoặc công cụ đồng bộ.

Tại thư mục project, chạy:

~~~bash
ansible-vault encrypt group_vars/prod/vault.yml --vault-id prod@prompt
~~~

Lệnh yêu cầu mật khẩu Vault từ terminal và **ghi đè nội dung file bằng bản mã hóa**. Sau khi mã hóa, nội dung file không còn là YAML ở dạng đọc trực tiếp; đầu file sẽ có dạng tương tự:

~~~text
$ANSIBLE_VAULT;1.2;AES256;prod
<những dòng ciphertext do Ansible Vault sinh ra>
~~~

Dòng trong ngoặc nhọn là ký hiệu minh họa, **không phải ciphertext hợp lệ**. Không chép ví dụ này thay kết quả lệnh mã hóa.

**--vault-id prod@prompt** yêu cầu nguồn mật khẩu tương tác và gắn định danh Vault **prod** vào dữ liệu mã hóa. Khi dùng định danh này, phiên bản format Vault được ghi vào header có thể kèm nhãn **prod**. Định danh là một nhãn hỗ trợ lựa chọn khóa, **không phải ranh giới phân quyền độc lập**: chính khả năng nắm được mật khẩu giải mã mới quyết định quyền đọc dữ liệu.

### Kiểm tra, xem và sửa file đã mã hóa

~~~bash
# Xem plaintext tại terminal mà không ghi file đã giải mã ra đĩa
ansible-vault view group_vars/prod/vault.yml --vault-id prod@prompt

# Mở trình soạn thảo qua Ansible Vault rồi lưu lại ở dạng mã hóa
ansible-vault edit group_vars/prod/vault.yml --vault-id prod@prompt
~~~

**view** đưa nội dung giải mã lên màn hình: màn hình chia sẻ, session recording và log terminal đều có thể làm lộ giá trị. **edit** tạo môi trường soạn thảo bản rõ trong quá trình chỉnh sửa; cần chú ý trình soạn thảo, thư mục tạm, swap file, backup và quyền truy cập trên control node.

Khi muốn ngừng mã hóa file, **ansible-vault decrypt** sẽ ghi bản rõ ra file. Đó là thay đổi nhạy cảm, nên chỉ dùng trong quy trình được kiểm soát; để đọc thông thường, ưu tiên **view** hoặc **edit**.

### Sử dụng file đã mã hóa trong playbook

~~~yaml
# site.yml
---
- name: Cấu hình ứng dụng trên nhóm app
  hosts: app
  become: true
  gather_facts: false

  vars_files:
    - group_vars/prod/vault.yml

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0700'

    - name: Triển khai cấu hình ứng dụng
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: '0600'
      no_log: true
~~~

Template minh họa:

~~~jinja2
# templates/app.conf.j2
db_password={{ vault_app_db_password }}
~~~

Chạy playbook và cung cấp khóa Vault:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt \
  --limit app01
~~~

**vars_files** bảo đảm file bí mật được nạp theo đường dẫn minh họa. Nếu sử dụng khả năng tự nạp **group_vars/prod/**, không nhất thiết cần thêm **vars_files**, nhưng nên chọn một cách tổ chức rõ ràng và tránh định nghĩa trùng tên biến giữa nhiều nguồn.

**no_log: true** hạn chế Ansible hiển thị dữ liệu của task triển khai cấu hình. Quyền **mode: '0600'** bảo vệ file cấu hình trên managed node ở mức file permission. Tuy nhiên, file đích chứa mật khẩu **dạng bản rõ** vì ứng dụng cần đọc nó; hãy kiểm soát quyền hệ điều hành, backup, chính sách truy cập và vòng đời của secret.

## 4. Cách 2: mã hóa một scalar với ansible-vault encrypt_string

Trong thực tế, file group_vars có thể chứa rất nhiều cấu hình không nhạy cảm:

~~~yaml
---
app_port: 8080
app_environment: production
app_log_level: info
# Chỉ riêng mật khẩu cần mã hóa.
~~~

Thay vì mã hóa toàn bộ file, có thể tạo một giá trị YAML dùng tag **!vault**. Lệnh **ansible-vault encrypt_string** hỗ trợ đầu vào chuỗi và có thể in ra một cặp khóa YAML sẵn để dán vào file cấu hình.

### 4.1. Ví dụ giá trị giả có thể nhập trực tiếp

~~~bash
ansible-vault encrypt_string \
  --vault-id prod@prompt \
  --name vault_app_db_password \
  'DEMO_ONLY_NOT_A_SECRET'
~~~

Giá trị **DEMO_ONLY_NOT_A_SECRET** là dữ liệu giả. **Không truyền mật khẩu thật trực tiếp trong đối số dòng lệnh** vì chúng có thể xuất hiện trong shell history, process listing, log thu thập lệnh hoặc công cụ giám sát.

Đầu ra sẽ có **cấu trúc** tương tự:

~~~yaml
vault_app_db_password: !vault |
          $ANSIBLE_VAULT;1.2;AES256;prod
          <ciphertext-do-cong-cu-sinh-ra>
~~~

Đây chỉ là sơ đồ cấu trúc, **không chạy được** vì placeholder không phải ciphertext thật. Khi thực hành, phải dùng **nguyên vẹn đầu ra thật** mà lệnh tạo ra, bao gồm khoảng thụt đầu dòng YAML và các dòng bản mã.

### 4.2. Không đặt bí mật trong command history

Trong shell Bash, có thể đọc bí mật ẩn ký tự, sau đó gửi trực tiếp qua stdin:

~~~bash
read -r -s -p "Nhập bí mật ứng dụng: " APP_SECRET
printf '\n'
printf '%s' "$APP_SECRET" | ansible-vault encrypt_string \
  --vault-id prod@prompt \
  --stdin-name vault_app_db_password
unset APP_SECRET
~~~

Giải thích:

- **read -r -s** đọc bí mật từ terminal mà không hiển thị ký tự nhập.
- **printf '%s'** gửi chính xác chuỗi, không tự thêm ký tự xuống dòng vào cuối giá trị. Dùng **echo** có thể tạo thêm newline, ảnh hưởng đến password/token.
- **--stdin-name vault_app_db_password** đọc chuỗi từ stdin và đặt tên cho khóa YAML ở đầu ra.
- **unset APP_SECRET** xóa shell variable sau khi sử dụng; không bảo đảm xóa được mọi bản sao trong bộ nhớ hệ điều hành.

Cách nhập này giảm nguy cơ lộ bí mật qua đối số lệnh nhưng không biến shell thông thường thành kho lưu bí mật tuyệt đối. Trên CI, nên dùng nguồn secret được quản lý và truyền cho bước mã hóa qua cơ chế an toàn của nền tảng.

Một biến thể tương tác là:

~~~bash
ansible-vault encrypt_string --vault-id prod@prompt \
  --stdin-name vault_app_db_password
~~~

Khi đó lệnh đọc từ stdin cho đến EOF. Cách gửi EOF phụ thuộc shell/terminal (trên Unix thường là **Ctrl+D**). Cần lưu ý việc nhập trực tiếp có thể hiện ký tự lên terminal nếu terminal không được đặt ở chế độ ẩn.

### 4.3. Dán ciphertext vào YAML và giữ nguyên phần cấu hình công khai

Sau khi chạy **encrypt_string**, dán đầu ra thật vào **group_vars/prod/main.yml**:

~~~yaml
---
app_port: 8080
app_environment: production

# Dán toàn bộ cặp khóa sinh ra bởi encrypt_string vào đây:
# vault_app_db_password: !vault |
#           $ANSIBLE_VAULT;1.2;AES256;prod
#           ...ciphertext thực tế...
~~~

Trong ví dụ trên, các dòng bắt đầu bằng **#** chỉ là chú thích minh họa vị trí. Phải thay chúng bằng **giá trị thật do lệnh sinh ra**; một tệp chỉ có comment sẽ không tạo biến **vault_app_db_password**.

Sau khi dán, file vẫn là YAML đọc được:

- **app_port** và **app_environment** ở dạng bản rõ.
- **vault_app_db_password** là scalar có tag **!vault**.
- Bản mã được đặt trong block scalar YAML bắt đầu bằng dấu **|**.

Giữ nguyên tag **!vault**, dấu **|**, indentation và các dòng ciphertext. Nếu thụt dòng sai, YAML có thể lỗi parse hoặc Ansible không nhận đúng bản mã.

**Điểm khác biệt thiết yếu:** với **encrypt_string**, chỉ phần giá trị được mã hóa; tên biến **vault_app_db_password** vẫn hiện trong Git diff. Không đưa tên tài khoản đặc biệt nhạy cảm, token thật hoặc phần bí mật khác vào key, comment hay biến không mã hóa.

### 4.4. Sử dụng biến !vault trong task hoặc role

Khi Ansible nạp YAML chứa **!vault** bằng cơ chế hỗ trợ Vault và nhận đúng mật khẩu, task có thể dùng biến như các biến thông thường:

~~~yaml
---
- name: Dùng mật khẩu từ biến mã hóa
  hosts: app
  become: true
  tasks:
    - name: Bảo đảm thư mục cấu hình tồn tại
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        mode: '0700'

    - name: Ghi credential cho ứng dụng
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
        mode: '0600'
      no_log: true
~~~

Nếu file chứa scalar **!vault** nằm ở **group_vars/prod/main.yml**, Ansible có thể tự nạp biến đó cho host thuộc nhóm **prod**. Task triển khai không cần biết giá trị được mã hóa theo kiểu toàn bộ file hay scalar; nó tham chiếu **vault_app_db_password**.

Chạy với cùng định danh Vault:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01
~~~

**Lưu ý:** ví dụ dùng file **group_vars/prod/main.yml** ở đây là phương án *thay thế* cho cách mã hóa toàn bộ file ở mục 3. Không nên đồng thời định nghĩa **vault_app_db_password** ở hai file của cùng nhóm, vì thứ tự nạp và precedence có thể khiến một giá trị ghi đè giá trị khác. Hãy chọn một nơi định nghĩa duy nhất cho mỗi secret.

## 5. Vault ID, nguồn khóa và phạm vi môi trường

Với một hệ thống có môi trường **dev**, **staging** và **prod**, nên tránh dùng chung một khóa Vault cho tất cả dữ liệu nhạy cảm nếu chính sách truy cập yêu cầu tách biệt. Có thể đặt nhãn và cung cấp các nguồn mật khẩu khác nhau:

~~~bash
# Ví dụ mã hóa một file thuộc môi trường dev
ansible-vault encrypt group_vars/dev/vault.yml \
  --vault-id dev@prompt

# Ví dụ mã hóa một file thuộc môi trường prod
ansible-vault encrypt group_vars/prod/vault.yml \
  --vault-id prod@prompt
~~~

Những đường dẫn là minh họa; chúng phải tồn tại và chứa YAML hợp lệ trước khi chạy lệnh **encrypt**.

Khi chạy playbook cần đọc nhiều nhóm secret, có thể cung cấp nhiều Vault ID:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
~~~

Nhãn **dev**, **prod** giúp Ansible ưu tiên nguồn khóa phù hợp theo header Vault và giúp người vận hành hiểu nguồn khóa nào được dùng. **Đừng xem nhãn là biện pháp cách ly bảo mật**: tùy cấu hình, Ansible có thể thử các mật khẩu khả dụng để giải mã dữ liệu. Biện pháp phân quyền thực sự nằm ở việc **quản lý riêng các mật khẩu và người/hệ thống được phép nhận chúng**.

Ansible còn hỗ trợ nguồn khóa dạng file hoặc script thay vì luôn nhập tương tác, ví dụ **--vault-id prod@/path/to/vault-password-source**. Tệp/script chứa hoặc cung cấp khóa phải có quyền truy cập chặt chẽ, không commit vào Git, không để lọt vào log hoặc artifact CI. Đối với tự động hóa, tích hợp một secret manager phù hợp thường giúp cấp phát, thu hồi và kiểm toán quyền truy cập tốt hơn.

### Nếu quên khóa hoặc không có quyền truy cập

Vault **không có cơ chế giải mã hợp lệ mà không có khóa thích hợp**. Không nên giải quyết bằng cách ghi mật khẩu Vault vào playbook. Trường hợp mất khóa phải xử lý theo chính sách sao lưu và quản lý bí mật của tổ chức; nếu nghi khóa lộ, cần thay khóa và cân nhắc **xoay vòng chính các credential ứng dụng** đã được bảo vệ.

## 6. Khi cần chỉnh sửa, xoay vòng và chuyển cách tổ chức

### Tệp được mã hóa toàn bộ

Dùng **view** để xem có kiểm soát, **edit** để chỉnh và lưu mã hóa. Khi cần thay khóa mã hóa, dùng **ansible-vault rekey** với nguồn khóa cũ và mới phù hợp. Việc đổi mật khẩu Vault (mã hóa lại ciphertext) **không tự đổi mật khẩu cơ sở dữ liệu hoặc token bên trong**.

Không sửa trực tiếp dòng ciphertext bằng trình soạn thảo thông thường vì thay một ký tự có thể khiến dữ liệu không thể giải mã.

### Một giá trị mã hóa bằng encrypt_string

Để đổi mật khẩu ứng dụng:

1. Cập nhật credential ở dịch vụ/secret manager nguồn theo quy trình.
2. Chạy lại **ansible-vault encrypt_string** với giá trị mới và Vault ID phù hợp.
3. Thay toàn bộ khối **!vault** của biến tương ứng trong YAML bằng đầu ra mới.
4. Kiểm tra YAML, triển khai trên phạm vi nhỏ và xác minh ứng dụng nhận đúng credential.
5. Thu hồi credential cũ sau khi xác nhận migration hoàn thành.

Nếu chỉ sửa các trường như **app_port** hoặc **app_environment**, không cần tạo lại ciphertext của **vault_app_db_password**. Đây là lợi ích lớn của mã hóa từng giá trị khi thường xuyên review cấu hình không nhạy cảm.

### So sánh thay đổi qua Git

Với file Vault toàn phần, Git thường chỉ hiển thị ciphertext đổi; không thể review giá trị bí mật như diff YAML thông thường. Với **!vault**, các thay đổi của biến công khai vẫn có thể review độc lập, nhưng thay đổi ciphertext không tiết lộ nội dung bên trong. Cần có quy trình review secret riêng (ai thay, lý do, version, xác nhận ứng dụng đã đổi khóa), không yêu cầu đưa plaintext vào pull request.

Nếu một bí mật **đã từng được commit ở dạng bản rõ**, mã hóa lại file hiện tại **không xóa được bản rõ trong lịch sử Git** hoặc bản sao đã đồng bộ. Phải xem secret đó có nguy cơ bị lộ, xoay vòng credential và xử lý lịch sử/bản sao theo quy trình ứng cứu phù hợp.

## 7. Kiểm tra trước khi áp dụng trên nhiều máy

Vault chỉ đảm nhận việc giải mã, không thay thế những bước kiểm tra Ansible bình thường. Với playbook dùng các file Vault, áp dụng quy trình kiểm soát phạm vi:

~~~bash
# Kiểm tra playbook cùng nguồn khóa cần thiết
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --syntax-check

# Xác định host đích, không triển khai thay đổi
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01 --list-hosts

# Thử mô phỏng trên một host trước khi chạy thật
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01 --check

# Sau khi xác minh phạm vi, chạy thật trên một host
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01
~~~

**--syntax-check** phát hiện một số lỗi cú pháp/cấu trúc; không xác nhận ứng dụng kết nối được cơ sở dữ liệu. **--check** giúp dự đoán thay đổi khi module hỗ trợ, nhưng không luôn mô phỏng đầy đủ các bước tạo file hoặc command. Nếu kết hợp **--diff**, phải xem xét dữ liệu cấu hình có chứa secret; **no_log: true** ở task nhạy cảm giúp giảm nguy cơ lộ thông tin, song vẫn cần cấu hình logging an toàn.

Lưu ý liên hệ với roles và collections:

- Role chỉ nên yêu cầu **tên biến** và mô tả cách truyền secret trong README; tránh đóng cứng password/token trong **defaults/main.yml**, templates hoặc code.
- Khi nhiều host dùng chung biến nhóm, **group_vars** giúp áp dụng nhất quán. Nếu mỗi host dùng credential riêng, cân nhắc **host_vars** hoặc một nguồn secret manager có cơ chế lấy bí mật theo host.
- Nếu playbook dùng **--tags** hoặc **--skip-tags**, task xử lý secret vẫn bị ảnh hưởng bởi bộ lọc tag; mã hóa không làm task được chạy tự động.
- Vai trò của Vault kết thúc ở bước bảo vệ dữ liệu lưu trữ và cung cấp plaintext hợp lệ cho Ansible. Quyền trên file đích, lịch sử backup, secret trong process và chính sách network vẫn phải được quản lý riêng.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Ansible báo thiếu mật khẩu để giải mã dữ liệu Vault | Chưa truyền **--vault-id** hoặc **--ask-vault-pass** theo cách phù hợp | Truyền nguồn khóa đúng với file được nạp. |
| Có nguồn mật khẩu nhưng giải mã thất bại | Mật khẩu sai, file hỏng hoặc không trùng dữ liệu đã mã hóa | Xác nhận Vault ID, mật khẩu, nguồn khóa và tính toàn vẹn file. |
| YAML lỗi ngay sau khi dán kết quả **encrypt_string** | Thiếu **!vault**, sai indentation hoặc cắt mất dòng ciphertext | Dán đầy đủ đầu ra lệnh và kiểm tra cấu trúc YAML. |
| Biến không tồn tại khi task chạy | Đặt file sai **group_vars/host_vars**, sai tên group hoặc quên nạp bằng **vars_files** | Kiểm tra inventory, đường dẫn biến và tên tham chiếu trong playbook. |
| Secret đổi nhưng ứng dụng vẫn dùng giá trị cũ | Có nhiều nguồn biến trùng tên hoặc dịch vụ chưa đọc lại cấu hình | Kiểm tra variable precedence, handlers và cơ chế reload/restart. |
| Ciphertext có nhãn **prod** nhưng vẫn giải mã được bằng khóa ở nguồn khác | Vault ID chủ yếu là nhãn gợi ý chọn khóa | Tách khóa thực sự và kiểm soát quyền cấp phát, không dựa vào nhãn. |
| Log/diff hiển thị mật khẩu sau khi triển khai | Vault không tự ẩn plaintext sau giải mã | Dùng **no_log**, giới hạn thông tin log và bảo vệ file đích. |
| Vẫn tìm thấy password trong Git history | Bí mật đã được commit trước khi mã hóa | Xoay vòng credential và xử lý dấu vết theo quy trình bảo mật. |
| Mật khẩu có ký tự xuống dòng ngoài ý muốn | Dùng **echo** hoặc nhập stdin chứa newline | Chú ý byte đầu vào; **printf '%s'** tránh thêm newline cuối. |

### Vì sao không nên kiểm tra bằng debug?

Lệnh sau có thể làm lộ giá trị giải mã vào đầu ra playbook:

~~~yaml
# KHÔNG dùng với credential thật:
- name: In bí mật ra log
  ansible.builtin.debug:
    var: vault_app_db_password
~~~

Để xác minh một secret đã được nạp, hãy kiểm tra **kết quả của thao tác sử dụng secret** (ví dụ dịch vụ xác thực thành công) qua task có **no_log** hoặc kiểm tra hậu điều kiện không in secret. Việc ghi lại bí mật để “debug cho nhanh” làm vô hiệu hóa lợi ích bảo vệ lưu trữ của Vault.

## 9. Bài tập thực hành

### Bài 1 — Chọn phạm vi mã hóa

Một nhóm có file YAML gồm **http_port**, **log_level**, **database_password** và **api_token**. Hãy chọn giữa mã hóa toàn tệp và **encrypt_string** cho hai tình huống: nhóm thường xuyên review cổng/log level; hoặc toàn bộ file là bundle credential không cần review tên trường. Giải thích đánh đổi về khả năng đọc Git diff.

### Bài 2 — Tạo và sử dụng file Vault

Tạo một project thử nghiệm với inventory localhost và file **vars/secrets.yml** chứa một **giá trị giả**. Mã hóa file bằng **ansible-vault encrypt**, nạp qua **vars_files** rồi gọi một task kiểm tra không in giá trị ra log. Xác nhận điều gì xảy ra nếu bỏ tham số cung cấp Vault ID.

### Bài 3 — Mã hóa một scalar

Sử dụng **encrypt_string --stdin-name** tạo biến **vault_service_token** từ giá trị giả. Dán kết quả vào YAML cùng biến thông thường **service_port**. Kiểm tra YAML còn đọc được và **service_port** vẫn hiện rõ, trong khi token không hiển thị plaintext.

### Bài 4 — Phát hiện rủi ro lộ bí mật

Xem xét chuỗi lệnh sau:

~~~bash
ansible-vault encrypt_string --name api_token 'REAL_SECRET_SHOULD_NOT_BE_HERE'
~~~

Hãy chỉ ra các kênh có thể làm lộ giá trị và viết lại quy trình bằng stdin, prompt hoặc cơ chế truyền secret của CI. Giải thích vì sao vẫn phải kiểm soát output/log sau khi giải mã.

### Bài 5 — Vận hành hai môi trường

Tạo **dev** và **prod** với Vault ID riêng. Thiết kế vị trí file, tên biến, nguồn khóa và lệnh chạy cho một host mỗi môi trường. Nêu cách ngăn người không được cấp quyền production sử dụng khóa production, kể cả khi họ đọc được ciphertext trong repository.

## 10. Ghi nhớ

- Dùng **ansible-vault encrypt** khi muốn mã hóa toàn bộ file; dùng **ansible-vault encrypt_string** khi cần giữ YAML dễ đọc và chỉ mã hóa một số scalar.
- Với **encrypt_string**, phải giữ nguyên đầu ra **!vault |** cùng toàn bộ ciphertext; với file mã hóa toàn phần, dùng **view/edit** để đọc hoặc sửa thông qua Vault.
- Chạy playbook với **--vault-id** hoặc nguồn mật khẩu tương ứng để Ansible giải mã dữ liệu trước khi module sử dụng.
- Phân biệt **mật khẩu Vault** và **credential ứng dụng**; thay khóa mã hóa không đồng nghĩa đổi credential bên trong.
- Vault bảo vệ dữ liệu lúc lưu trữ. Vẫn phải kiểm soát **no_log**, quyền file đích, quản lý khóa, Git history, CI và việc phân phối bí mật khi vận hành nhiều máy.
