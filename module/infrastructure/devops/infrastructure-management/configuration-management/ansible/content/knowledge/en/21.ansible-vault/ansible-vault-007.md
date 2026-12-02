# Luân chuyển mật khẩu bằng rekey và kiểm tra dữ liệu sau chuyển đổi

> **Chương:** Ansible Vault  
> **Phạm vi học:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Mục tiêu và tình huống thực tế

Ansible Vault giúp mã hóa dữ liệu nhạy cảm ở trạng thái lưu trữ, chẳng hạn các tệp biến chứa mật khẩu dịch vụ, khóa truy cập API hoặc thông tin kết nối mà playbook cần. Sau một thời gian vận hành, nhóm có thể cần **luân chuyển mật khẩu dùng để mở Vault** vì thay đổi nhân sự, cập nhật quy trình quản lý khóa, phát hiện nguy cơ lộ mật khẩu hoặc áp dụng chu kỳ quản trị bí mật.

Lệnh `ansible-vault rekey` dùng để **đổi mật khẩu mã hóa của tệp Vault đã được mã hóa**. Lệnh đọc dữ liệu bằng mật khẩu hiện tại, rồi mã hóa lại bằng mật khẩu mới. Quy trình đúng phải bảo đảm hai kết quả đồng thời:

1. **Mật khẩu mới giải mã được tệp sau chuyển đổi; mật khẩu cũ không còn giải mã được phiên bản tệp mới.**
2. **Nội dung rõ trước và sau khi chuyển đổi giống nhau**, nên playbook tiếp tục nhận cùng các biến và giá trị.

Bài học này tập trung vào việc thực hiện rekey an toàn, kiểm tra dữ liệu trước/sau, cập nhật môi trường chạy Ansible và khắc phục lỗi. Các ví dụ sử dụng tên host, biến và đường dẫn giả định; không chứa khóa hay mật khẩu thật.

### Bạn sẽ làm được gì?

- Phân biệt mật khẩu Vault với **bí mật nằm bên trong Vault**.
- Xác định đúng tệp cần rekey và phạm vi từng Vault ID.
- Thao tác `ansible-vault rekey` cho một hoặc nhiều tệp, với hoặc không có Vault ID.
- Kiểm tra kết quả bằng việc giải mã có kiểm soát, đối chiếu nội dung và chạy thử playbook.
- Lập phương án phục hồi khi mật khẩu mới bị mất, đổi sai tệp hoặc một phần tệp bị lỗi.
- Hiểu giới hạn của rekey đối với biến mã hóa bằng `encrypt_string` và đối với các bản sao cũ trong Git/backup.

## 2. Hiểu chính xác thứ gì được luân chuyển

Giả sử playbook dùng tệp biến:

~~~text
project/
├── inventory/
│   └── hosts.yml
├── group_vars/
│   ├── production/
│   │   ├── main.yml
│   │   └── vault.yml
│   └── staging/
│       └── vault.yml
└── playbooks/
    └── deploy.yml
~~~

`group_vars/production/vault.yml` là một tệp YAML **được mã hóa toàn bộ** bằng Ansible Vault. Khi ở trạng thái mã hóa, nội dung nhìn giống:

~~~text
$ANSIBLE_VAULT;1.2;AES256;prod
<những dòng dữ liệu mã hóa dạng hex; không phải giá trị thực>
~~~

Đây chỉ là **minh họa định dạng**; dòng trong ngoặc nhọn không phải ciphertext hợp lệ. Một tệp Vault thật do Ansible tạo sẽ chứa các dòng hex và có thể dùng header `1.1` không gắn nhãn hoặc `1.2` có nhãn Vault ID. Header thể hiện định dạng và có thể có **nhãn** `prod`; header không cho biết mật khẩu và không tự bảo vệ nội dung nếu kẻ khác đã biết mật khẩu.

Ví dụ nội dung sau khi giải mã *trong môi trường thử nghiệm* có thể là:

~~~yaml
# Ví dụ để hiểu cấu trúc, KHÔNG lưu bản rõ trong repository
app_db_user: "app_reader"
app_db_password: "<DEMO_SECRET>"
external_api_token: "<DEMO_TOKEN>"
~~~

Mục tiêu của rekey là giữ nguyên các khóa `app_db_user`, `app_db_password`, `external_api_token` và giá trị của chúng, đồng thời thay khóa bảo vệ tệp. Đối với dữ liệu được Vault mã hóa, “mật khẩu Vault” và “mật khẩu cơ sở dữ liệu” là **hai khái niệm riêng**.

| Thành phần | Được thay đổi khi `rekey` thành công? | Ý nghĩa |
|---|---|---|
| Mật khẩu dùng để giải mã tệp Vault mới | **Có** | Tệp mới cần mật khẩu mới |
| Ciphertext, nonce/salt và thông tin bảo vệ tệp | **Có thể thay đổi** | Bản mã hóa mới thường khác bản cũ |
| Các giá trị YAML bên trong | **Không** | Nội dung rõ cần giữ nguyên |
| Mật khẩu của tài khoản DB/API trong hệ thống bên ngoài | **Không** | Muốn đổi phải cập nhật tại hệ thống tương ứng |
| Tệp Vault cũ đã commit hoặc sao lưu trước đây | **Không** | Bản cũ vẫn giải mã được bằng mật khẩu cũ |
| Cấu hình password source của CI/controller | **Không tự cập nhật** | Nhóm phải cập nhật riêng |

**Hệ quả bảo mật quan trọng:** nếu mật khẩu Vault cũ đã bị lộ, rekey giúp bảo vệ **phiên bản tệp mới**, nhưng người có bản sao tệp cũ và mật khẩu cũ vẫn đọc được dữ liệu từng có trong đó. Khi bí mật bên trong có nguy cơ lộ, phải **luân chuyển chính các credential ở DB, API, cloud hoặc hệ thống đích**, rồi cập nhật giá trị được bảo vệ bằng Vault. Rekey không thay thế thao tác đó.

## 3. Vault ID: định danh phạm vi mật khẩu

Khi dùng nhiều môi trường, một tổ chức thường muốn quản lý riêng mật khẩu Vault cho `production` và `staging`. Ansible hỗ trợ **Vault ID** để đặt nhãn cho nguồn mật khẩu và dữ liệu mã hóa.

Ví dụ:

| Môi trường | Nhãn Vault ID | Tệp | Nguồn mật khẩu |
|---|---|---|---|
| Production | `prod` | `group_vars/production/vault.yml` | Secret manager hoặc prompt dành riêng cho prod |
| Staging | `stage` | `group_vars/staging/vault.yml` | Secret manager hoặc prompt dành riêng cho stage |

Một nguồn được truyền cho Ansible dưới dạng:

~~~text
--vault-id prod@prompt
~~~

Phần `prod` là nhãn, `@prompt` yêu cầu nhập mật khẩu qua lời nhắc tương tác. Trong môi trường tự động hóa, có thể dùng nguồn mật khẩu là tệp được bảo vệ hoặc chương trình/script lấy bí mật từ hệ thống quản lý khóa; khi đó phải kiểm soát quyền và tránh ghi mật khẩu vào log.

**Nhãn Vault ID không phải cơ chế phân quyền mật mã.** Mật khẩu đúng vẫn là yếu tố cốt lõi để giải mã; Ansible có thể thử các nguồn mật khẩu phù hợp theo cấu hình và phiên bản. Vì vậy không coi việc một tệp ghi nhãn `prod` là đủ để cách ly bí mật production với staging.

### Phân biệt hai kiểu đổi

- **Đổi mật khẩu, giữ nguyên nhãn:** vẫn gọi tệp bằng `prod`, nhưng cập nhật nguồn mật khẩu `prod` sang giá trị mới. Đây là tình huống phổ biến khi luân chuyển định kỳ.
- **Đổi cả mật khẩu lẫn nhãn:** ví dụ chuyển từ nhãn `legacy_prod` sang `prod`. Cần cập nhật những nơi dùng Vault ID cũ; tên nhãn không nên bị coi như biến thể của mật khẩu.

Phần thực hành bên dưới chọn **giữ nhãn `prod`**, chỉ đổi mật khẩu của tệp production.

## 4. Chuẩn bị trước khi chạy rekey

Không nên mở đầu bằng lệnh rekey ngay trên toàn bộ repository. Trước hết hãy xác nhận:

1. **Phạm vi tệp:** liệt kê chính xác các tệp Vault mã hóa toàn bộ thuộc `prod`. Không vô tình đưa `staging` hay tệp không dùng chung mật khẩu vào cùng lượt.
2. **Quyền truy cập:** có thể đọc tệp bằng mật khẩu cũ và đã có mật khẩu mới từ nguồn đáng tin cậy.
3. **Khả năng khôi phục:** có bản sao *đã mã hóa* trước khi thay đổi, lưu ở khu vực hạn chế truy cập, ngoài vị trí sẽ commit/publish.
4. **Quy trình cập nhật người dùng:** máy developer được ủy quyền, CI/CD và controller sẽ nhận mật khẩu mới theo kênh nào.
5. **Cửa sổ triển khai:** tránh để job đồng thời dùng hai phiên bản tệp và mật khẩu lệch nhau.
6. **Môi trường xác minh:** có máy thử hoặc `--limit` phù hợp để kiểm tra playbook sau khi đổi.
7. **Bí mật đầu vào:** không dùng mật khẩu thật làm tham số dòng lệnh, biến môi trường được log, chuỗi `-e` hoặc nội dung commit.

Chạy các lệnh kiểm tra môi trường từ thư mục `project/`:

~~~bash
ansible --version
ansible-vault --version

# Chỉ xem dòng header, không in nội dung rõ
head -n 1 group_vars/production/vault.yml
head -n 1 group_vars/staging/vault.yml
~~~

Với tệp có header Vault hợp lệ, dòng đầu thường bắt đầu bằng `$ANSIBLE_VAULT;`. Tuy nhiên chỉ nhìn header **không chứng minh** mật khẩu hiện có mở được tệp hay nội dung YAML hợp lệ.

### 4.1. Xác nhận khả năng mở tệp trước khi chuyển đổi

Trên terminal đáng tin cậy, có thể chạy:

~~~bash
ansible-vault view \
  --vault-id prod@prompt \
  group_vars/production/vault.yml
~~~

Lệnh này yêu cầu mật khẩu cũ rồi hiển thị **nội dung rõ**. Chỉ dùng khi thiết bị, terminal và quy trình ghi log phù hợp; tránh chiếu màn hình, ghi hình, chụp log hoặc copy nội dung ra kênh trao đổi. Không đưa đầu ra lệnh này vào ticket/CI log.

Nếu không mở được bằng mật khẩu cũ, **dừng rekey** và xác minh Vault ID, nguồn mật khẩu và tệp. Đổi khóa khi chưa chứng minh được trạng thái ban đầu khiến việc chẩn đoán và phục hồi khó hơn.

### 4.2. Lưu bản sao mã hóa an toàn

Ví dụ trên Linux hoặc macOS, từ thư mục `project/`:

~~~bash
# Tạo thư mục backup ở ngoài repository (cần điều chỉnh đường dẫn thực tế)
umask 077
mkdir -p ../vault-rotation-backup

# Sao lưu bản mã hóa, chưa có dữ liệu rõ nào được ghi ra
cp group_vars/production/vault.yml \
  ../vault-rotation-backup/production-vault.yml.before-rekey
~~~

Bản sao này vẫn được bảo vệ bằng **mật khẩu cũ**, nên phải phân quyền, quản lý thời hạn giữ và xóa theo chính sách của nhóm sau khi hoàn tất quá trình chuyển đổi. Không thêm backup vào Git hoặc artifact công khai. Nếu nơi lưu không đáp ứng yêu cầu bảo mật, hãy dùng hệ thống backup hoặc secret-management đã được tổ chức phê duyệt.

Ở giai đoạn này cần bảo đảm tên bản sao không trùng với tệp của một lượt luân chuyển trước; tránh ghi đè bản khôi phục đang được dùng.

## 5. Luân chuyển mật khẩu bằng `ansible-vault rekey`

### 5.1. Trường hợp đơn giản: tệp Vault không dùng nhãn

Nếu tệp Vault được mã hóa theo quy trình không gắn Vault ID, cú pháp cơ bản là:

~~~bash
ansible-vault rekey path/to/secrets.yml
~~~

Ansible lần lượt hỏi mật khẩu hiện tại và mật khẩu mới (kèm xác nhận mật khẩu mới theo giao diện phiên bản). Khi hoàn tất thành công, nội dung tệp vẫn được mã hóa nhưng cần mật khẩu mới để mở.

Cú pháp này thích hợp để hiểu cơ chế. Với nhiều môi trường, nên chọn cách gọi tường minh bằng Vault ID để tránh nhầm nguồn mật khẩu.

### 5.2. Đổi mật khẩu tệp production và giữ Vault ID

~~~bash
# Chạy từ project/, trên máy được phép thao tác với bí mật production
ansible-vault rekey \
  --vault-id prod@prompt \
  --new-vault-id prod@prompt \
  group_vars/production/vault.yml
~~~

Ý nghĩa:

- `--vault-id prod@prompt` cung cấp **nguồn mật khẩu hiện tại** để đọc tệp.
- `--new-vault-id prod@prompt` cung cấp **nguồn mật khẩu mới** để mã hóa lại và gắn nhãn `prod` cho bản kết quả.
- Đường dẫn cuối cùng là tệp được rekey **tại chỗ**, nên bản sao mã hóa trước đó rất quan trọng.
- Lệnh trả về thành công có nghĩa thao tác rekey ở mức công cụ đã hoàn tất, **chưa thay thế** phần kiểm chứng dữ liệu và chạy thử.

Tuy hai nguồn đều có nhãn `prod`, chúng đại diện hai **giá trị mật khẩu khác nhau theo thời điểm**. Hãy đọc đúng lời nhắc và nhập mật khẩu cũ ở phần mở khóa, mật khẩu mới ở phần mã hóa lại.

Với phiên bản không hỗ trợ tùy chọn hoặc hành vi mong đợi, xác minh `ansible-vault rekey --help` trong môi trường đang dùng; không tự suy luận rằng mọi phiên bản CLI đều giống nhau.

### 5.3. Dùng nguồn mật khẩu được quản lý cho CI/controller

Trong pipeline, không nên cần người nhập mật khẩu. Một mô hình được quản lý có thể cung cấp hai nguồn mật khẩu tạm thời, chỉ máy thực thi được quyền đọc:

~~~bash
# Đường dẫn minh họa: hai tệp chỉ được cấp tạm thời bởi hệ thống bí mật
ansible-vault rekey \
  --vault-id prod@/run/secrets/vault-prod-old \
  --new-vault-id prod@/run/secrets/vault-prod-new \
  group_vars/production/vault.yml
~~~

Các đường dẫn ở trên **không tự tồn tại**; nhóm phải tích hợp nguồn bí mật thực sự. Mật khẩu cũ và mới phải được phân biệt, cấp quyền tối thiểu, không đưa vào output và thu hồi sau khi job kết thúc. Có thể dùng password client/script được Ansible hỗ trợ để truy xuất secret manager, nhưng script phải được kiểm soát quyền thực thi và bảo mật đầu ra.

**Tuyệt đối tránh** ghi mật khẩu thẳng vào lệnh shell, ví dụ `echo 'mat-khau-that'`, vì lịch sử terminal, quá trình quan sát tiến trình, log CI hoặc bản ghi audit có thể lưu lại.

### 5.4. Đổi cả Vault ID khi có kế hoạch thay nhãn

Khi muốn thay nhãn `legacy_prod` bằng `prod`:

~~~bash
ansible-vault rekey \
  --vault-id legacy_prod@prompt \
  --new-vault-id prod@prompt \
  group_vars/production/vault.yml
~~~

Sau đó playbook, controller, job CI và tài liệu vận hành cần dùng nhãn mới. Không thay đổi nhãn một cách tùy tiện nếu nhiều hệ thống vẫn đang gọi nhãn cũ.

### 5.5. Luân chuyển nhiều tệp

Nếu nhiều tệp được mã hóa bằng **cùng mật khẩu cũ** và cùng chuyển sang **một mật khẩu mới**, có thể truyền nhiều đường dẫn:

~~~bash
ansible-vault rekey \
  --vault-id prod@prompt \
  --new-vault-id prod@prompt \
  group_vars/production/vault.yml \
  group_vars/production/extra-vault.yml
~~~

Trước khi chạy phải xác nhận cả hai tệp thực sự thuộc cùng phạm vi bảo vệ. Trong thực tế, nên ghi rõ danh sách tệp và kết quả xử lý từng tệp, tránh rekey hàng loạt bằng glob thiếu kiểm soát.

**Không giả định cập nhật nhiều tệp là một giao dịch nguyên tử.** Nếu thao tác gặp lỗi giữa chừng, có thể có tệp đã chuyển sang mật khẩu mới và tệp khác vẫn ở mật khẩu cũ. Khi đó cần đối chiếu từng tệp bằng đúng nguồn mật khẩu tương ứng và dùng bản sao mã hóa để khôi phục nếu cần.

## 6. Kiểm tra dữ liệu sau khi rekey: ba lớp xác minh

Rekey thành công ở cấp câu lệnh chưa đủ. Quy trình đáng tin cậy phải kiểm tra **khả năng giải mã**, **tính toàn vẹn của nội dung rõ** và **khả năng hoạt động của playbook**.

### Lớp 1: xác nhận mật khẩu mới và nhãn tệp

~~~bash
# Quan sát header mà không cần giải mã
head -n 1 group_vars/production/vault.yml

# Kiểm tra mật khẩu mới giải mã được
ansible-vault view \
  --vault-id prod@prompt \
  group_vars/production/vault.yml
~~~

Ở lệnh `view`, nhập **mật khẩu mới**. Nếu không mở được, kiểm tra việc nhập sai mật khẩu, nhãn, cấu hình nguồn hoặc trạng thái tệp; chưa cập nhật CI production.

Để kiểm tra khả năng từ chối mật khẩu cũ, thử mở **tệp sau rekey** bằng nguồn mật khẩu cũ trong một môi trường kiểm thử được kiểm soát. Kết quả mong đợi là lỗi giải mã. Không cần để lệnh thất bại trong job production chỉ để tạo “bằng chứng”; có thể ghi nhận bằng bước kiểm tra riêng, không lưu bí mật vào log.

Lưu ý: nếu mật khẩu mới được nhập trùng mật khẩu cũ thì dù lệnh rekey báo hoàn tất, mục tiêu **luân chuyển khóa** vẫn chưa đạt. Quy trình cấp phát cần đảm bảo hai giá trị khác nhau.

### Lớp 2: đối chiếu nội dung rõ trước và sau

Tính chất cần bảo toàn là:

~~~text
Giải mã(backup-trước-rekey, mật-khẩu-cũ)
        ==
Giải mã(file-sau-rekey, mật-khẩu-mới)
~~~

Việc hai ciphertext khác nhau **không đủ** để kết luận giá trị YAML bằng nhau. So sánh header hoặc kích thước tệp cũng không đủ. Khi có thể, hãy so sánh **byte của nội dung rõ** mà không ghi bản rõ lên đĩa.

Một phương án kiểm chứng nâng cao trên **Bash** có `sha256sum` và `awk` là tính fingerprint tạm thời cho hai luồng giải mã:

~~~bash
# Chỉ chạy trong terminal/môi trường riêng tư, không bật shell xtrace (-x)
# Dừng ngay khi một lệnh giải mã hoặc bước băm bị lỗi
set -euo pipefail

old_digest="$(
  ansible-vault view \
    --vault-id prod@prompt \
    ../vault-rotation-backup/production-vault.yml.before-rekey \
  | sha256sum | awk '{print $1}'
)"

new_digest="$(
  ansible-vault view \
    --vault-id prod@prompt \
    group_vars/production/vault.yml \
  | sha256sum | awk '{print $1}'
)"

if [ "$old_digest" = "$new_digest" ]; then
  printf '%s\n' "PASS: nội dung rõ trước và sau rekey trùng nhau"
else
  printf '%s\n' "FAIL: nội dung rõ khác nhau; chưa đưa vào production"
  exit 1
fi

unset old_digest new_digest
~~~

**Cách chạy và giới hạn:**

- Lệnh `view` với **bản backup** cần **mật khẩu cũ**; với **tệp mới** cần **mật khẩu mới**. Do dùng `prod@prompt` cho cả hai, hãy chú ý thời điểm nhập.
- Nội dung rõ đi qua pipeline trong bộ nhớ thay vì được tạo thành tệp YAML plaintext. Đầu ra chỉ có checksum và trạng thái. Tuy vậy, việc xử lý plaintext trong bộ nhớ vẫn cần môi trường đáng tin cậy.
- Không bật `set -x`, không in biến ra console, không ghi checksum vào artifact/log công khai và không dùng các giá trị băm này làm “bằng chứng mật mã” công bố cho bên ngoài: khi bí mật có entropy thấp, fingerprint có thể giúp đoán thông tin.
- `set -o pipefail` làm pipeline thất bại khi `ansible-vault view` không giải mã được, tránh trường hợp vô tình băm chuỗi rỗng. Đoạn mã dành cho Bash, không áp dụng nguyên dạng trong PowerShell hay POSIX `sh`.
- Phép so sánh này xác nhận **nội dung byte-for-byte** theo đầu ra giải mã. Nó chưa kiểm tra rằng ứng dụng, role hay template tiêu thụ giá trị đúng.

Nếu chính sách tổ chức không cho phép so sánh bằng checksum, hãy dùng công cụ kiểm chứng nội bộ đã được phê duyệt chạy trong bộ nhớ với quyền tối thiểu. Việc giải mã ra hai tệp tạm trên đĩa nên tránh vì khó kiểm soát bản sao rõ và cơ chế xóa an toàn.

### Lớp 3: kiểm chứng với Ansible và máy thử

Sau khi mật khẩu mới đã mở được tệp và nội dung rõ trùng khớp, kiểm tra playbook của ứng dụng ở phạm vi nhỏ:

~~~bash
# Chạy từ project/; giả sử playbook tham chiếu đúng group_vars/production
ansible-playbook \
  -i inventory/hosts.yml \
  playbooks/deploy.yml \
  --syntax-check \
  --vault-id prod@prompt

# Xem trước các thay đổi trên một máy có chủ đích
ansible-playbook \
  -i inventory/hosts.yml \
  playbooks/deploy.yml \
  --check \
  --limit canary01.example.net \
  --vault-id prod@prompt
~~~

Trong cả hai lệnh, nguồn `prod@prompt` phải cung cấp **mật khẩu mới**. `--syntax-check` hỗ trợ phát hiện nhiều lỗi cú pháp và tra cứu cấu trúc nhưng không chứng minh tất cả biến bí mật được dùng đúng ở runtime. `--check` có giới hạn tùy module; phải dùng môi trường kiểm thử và xác minh hành vi trước khi áp dụng thật.

**Không tự động bật `--diff` trong bài toán chứa bí mật.** Một số task có thể hiển thị dữ liệu nhạy cảm khi in thay đổi; sử dụng `no_log: true` cho task thích hợp và cấu hình logging/CI phù hợp. `no_log` giúp giảm lộ thông tin trong kết quả task nhưng không thay thế quản lý quyền truy cập controller và tệp bí mật.

Nếu playbook dùng nhiều Vault ID, cần cung cấp tất cả nguồn liên quan theo cấu hình tổ chức, ví dụ cả `--vault-id prod@prompt` lẫn `--vault-id stage@prompt` khi thật sự có dữ liệu từ hai phạm vi. Không truyền mật khẩu staging vào nơi chỉ cần production.

## 7. Cập nhật nguồn mật khẩu ở các môi trường thực thi

Rekey tệp trong Git hoặc workspace chỉ là một phần của thay đổi. Môi trường điều khiển Ansible phải biết nguồn mật khẩu mới.

| Nơi sử dụng | Việc phải cập nhật | Cách kiểm tra |
|---|---|---|
| Máy developer được cấp quyền | Mật khẩu Vault mới hoặc đường dẫn đến password client mới | `ansible-vault view` với tệp mới |
| CI/CD | Secret/credential được quản lý của job, hạn chế đọc | Job thử nghiệm chạy với mã/tệp mới |
| Automation controller | Credential Vault tương ứng với nhãn `prod` | Job test hoặc launch kiểm soát trước rollout |
| Playbook và role | Tên Vault ID khi nhãn thay đổi; biến vẫn giữ hợp đồng | `--syntax-check` và thử trên host nhỏ |
| Repository | Commit những **tệp đã mã hóa** sau rekey | Review diff chỉ thấy ciphertext và metadata cần thiết |
| Backup | Lưu bản trước/sau theo chính sách, biết rõ mật khẩu tương ứng | Thử khả năng khôi phục ở môi trường cô lập |

Một sơ đồ luồng công việc:

~~~mermaid
flowchart TD
  A["Tệp Vault + mật khẩu cũ"] --> B["Sao lưu bản mã hóa có kiểm soát"]
  B --> C["Chạy ansible-vault rekey"]
  C --> D{"Mật khẩu mới mở được?"}
  D -->|Không| R["Dừng và phục hồi / điều tra"]
  D -->|Có| E{"Nội dung giải mã trùng?"}
  E -->|Không| R
  E -->|Có| F["Cập nhật secret source của CI/controller"]
  F --> G["Kiểm tra playbook trên host thử"]
  G --> H{"Thành công?"}
  H -->|Không| R
  H -->|Có| I["Triển khai có kiểm soát và xác nhận hoàn tất"]
~~~

Nên thống nhất thời điểm đổi source với thời điểm deploy ciphertext mới: **job nhận tệp mới nhưng còn password cũ sẽ lỗi**, và **job nhận password mới nhưng đang checkout bản cũ có thể lỗi**. Vì vậy, trong khoảng chuyển tiếp cần khóa lịch chạy không đồng bộ hoặc có cơ chế điều phối phù hợp để tránh job đụng hai trạng thái.

## 8. Trường hợp không dùng được `rekey` trực tiếp

### 8.1. Biến mã hóa riêng bằng `encrypt_string`

Ansible Vault hỗ trợ hai dạng sử dụng:

1. **Mã hóa toàn bộ tệp**, nhận dạng bằng header `$ANSIBLE_VAULT;...` ngay từ dòng đầu.
2. **Mã hóa một giá trị YAML trong tệp còn đọc được**, thường thể hiện bằng tag `!vault |`.

Ví dụ cấu trúc loại hai:

~~~yaml
app_name: demo
api_token: !vault |
  $ANSIBLE_VAULT;1.2;AES256;prod
  <các dòng mã hóa minh họa>
~~~

Đây là ví dụ định dạng không chứa ciphertext hợp lệ. `ansible-vault rekey` được thiết kế cho **tệp Vault được mã hóa toàn bộ**; không dùng nó để đổi password của các chuỗi `!vault` nhúng trong YAML. Nếu cần luân chuyển lớp mã hóa của một giá trị nhúng, phải giải mã giá trị cũ trong môi trường bảo mật và mã hóa lại bằng mật khẩu mới, rồi thay đúng block `!vault` đó.

Cách nhập giá trị rõ qua stdin khi **tạo lại** chuỗi mã hóa (tránh truyền plaintext trực tiếp trong đối số lệnh):

~~~bash
ansible-vault encrypt_string \
  --vault-id prod@prompt \
  --stdin-name api_token
~~~

Lệnh yêu cầu mật khẩu Vault và nhận giá trị rõ từ stdin theo cách công cụ hỗ trợ; đầu ra là đoạn YAML đã mã hóa, cần chèn vào tệp phù hợp. Đừng nhập hoặc paste bí mật trên terminal có ghi log. Nếu tệp chứa nhiều chuỗi `!vault`, phải xử lý và xác minh đúng từng giá trị; không thể suy ra “đã rekey toàn bộ” chỉ vì một tệp YAML chứa chúng được sửa.

### 8.2. Tệp bị chỉnh sửa sai hoặc không còn là Vault ciphertext

Nếu header không đúng, dữ liệu mã hóa bị cắt hoặc file đã bị giải mã ra plaintext từ trước, `rekey` có thể báo lỗi. Không cố sửa ciphertext bằng tay. Đối chiếu bản lưu có thể giải mã, khôi phục trạng thái đúng rồi thực hiện lại qua công cụ.

### 8.3. Một file mở bằng nhiều nguồn mật khẩu

Một số hệ thống dùng nhiều `--vault-id` để mở các tệp thuộc các phạm vi khác nhau. Khi chạy rekey, hãy chắc chắn mật khẩu cũ dùng để giải mã tệp mục tiêu là đúng nguồn cần thay. Không dùng việc Ansible “tình cờ thử được một mật khẩu khác” để xác định phạm vi sở hữu của file.

## 9. Xử lý sự cố và phương án quay lại

| Tình huống | Cách nhận biết | Hành động |
|---|---|---|
| Mật khẩu cũ không mở được backup | `ansible-vault view` báo lỗi giải mã | Kiểm tra đúng file, Vault ID và secret source; chưa rekey tiếp |
| Lệnh rekey báo lỗi hoặc bị gián đoạn | Exit status khác 0, có tệp không rõ trạng thái | Phân loại từng tệp: thử bằng mật khẩu mới/cũ trên bản sao, đối chiếu backup |
| Mật khẩu mới không mở được file vừa rekey | Không giải mã được | Dừng cập nhật controller; kiểm tra source, nhãn, nhập liệu và quyền |
| Tệp đã rekey nhưng dữ liệu rõ khác bản backup | Digest/đối chiếu thất bại | Không deploy; truy vết thay đổi, khôi phục bản mã hóa đã xác nhận |
| CI báo lỗi decrypt sau merge | Secret source chưa cập nhật hoặc CI dùng revision cũ | Đồng bộ phiên bản tệp và phiên bản credential; chạy thử có kiểm soát |
| Một phần tệp được đổi, phần khác chưa | Nhiều tệp cho kết quả decrypt khác nhau | Lập bảng trạng thái từng file rồi xử lý có chọn lọc; không chạy lại hàng loạt thiếu kiểm soát |
| Người dùng vẫn đọc được bản mã hóa cũ bằng mật khẩu cũ | Backup/Git history tồn tại | Đây là hành vi bình thường; quản lý bản sao cũ và xoay credential thực nếu có nguy cơ lộ |
| Mật khẩu mới bị mất sau khi đã rekey | Không có nguồn nào mở được bản mới | Phục hồi từ backup **còn mở bằng mật khẩu cũ** và lặp lại luân chuyển có kiểm soát |

### Phục hồi một tệp bằng bản sao mã hóa

Nếu đã xác nhận bản backup là đúng và có quyền khôi phục, có thể thực hiện trên **máy thử hoặc nhánh khôi phục** trước:

~~~bash
# Ví dụ thủ công: chỉ chạy sau khi xác nhận đúng nguồn và đích
cp ../vault-rotation-backup/production-vault.yml.before-rekey \
  group_vars/production/vault.yml
~~~

Thao tác này đưa tệp trở về **ciphertext cũ**, nghĩa là cần **mật khẩu cũ**; không được tiếp tục dùng credential mới rồi kỳ vọng tệp cũ mở được. Phải đồng bộ rollback với CI/controller, review thay đổi trong Git và xác minh các job chưa chạy lẫn phiên bản.

Khi không còn bản backup hay mật khẩu cũ/mới hợp lệ, Ansible Vault không có “mật khẩu khôi phục” mặc định. Cần dựa vào chính sách sao lưu/khôi phục của tổ chức và có thể phải cấp lại các bí mật ở hệ thống nguồn.

### Checklist xác nhận hoàn tất

- [ ] Liệt kê được các tệp Vault thuộc phạm vi luân chuyển.
- [ ] Bản sao **mã hóa** trước rekey được lưu an toàn, có thể mở bằng mật khẩu cũ.
- [ ] Tất cả các tệp mục tiêu đã rekey thành công và mở được bằng mật khẩu mới.
- [ ] Nội dung rõ được đối chiếu với bản trước chuyển đổi, không phát sinh khác biệt ngoài dự kiến.
- [ ] Nhãn Vault ID và nguồn mật khẩu mới được cấu hình nhất quán.
- [ ] Playbook chạy qua kiểm thử phù hợp, ít nhất trên môi trường hoặc host thử nghiệm.
- [ ] CI/controller và developer được cấp quyền đã nhận hướng dẫn chuyển đổi.
- [ ] Backup, Git history và việc thu hồi mật khẩu cũ được xử lý theo chính sách.
- [ ] Nếu có dấu hiệu lộ dữ liệu, bí mật của DB/API/service bên trong được đánh giá để luân chuyển riêng.

## 10. Bài tập thực hành: đổi mật khẩu prod mà giữ nguyên dữ liệu

**Bối cảnh:** Nhóm Platform đang quản lý hai nhóm host `production` và `staging` bằng Ansible. Hai tệp `group_vars/production/vault.yml` và `group_vars/staging/vault.yml` dùng hai Vault ID khác nhau. Chỉ mật khẩu mở tệp **production** phải được đổi; mật khẩu staging cần giữ nguyên.

**Yêu cầu:**

1. Tạo một tệp YAML demo chứa các giá trị **không nhạy cảm** và mã hóa toàn bộ bằng Ansible Vault với nhãn `prod` trong môi trường thực hành cô lập. Không dùng credential thật.
2. Tạo bản sao đã mã hóa và kiểm tra mở bằng mật khẩu ban đầu.
3. Chạy `ansible-vault rekey` bằng `--vault-id prod@prompt` và `--new-vault-id prod@prompt`.
4. Kiểm tra mật khẩu mới mở được, mật khẩu cũ không còn mở được **bản mã mới**.
5. Đối chiếu nội dung rõ trước và sau bằng cách không ghi plaintext xuống đĩa.
6. Mô tả vì sao tệp staging phải giữ nguyên và cách kiểm tra nó không bị thay đổi.
7. Giả sử có một token nằm trong block `!vault` của tệp YAML plaintext: giải thích vì sao phải xử lý riêng và nêu cách mã hóa lại bằng `encrypt_string`.
8. Giả sử job CI bị lỗi sau khi code được merge: đề xuất thứ tự kiểm tra ciphertext, Vault ID, secret source và revision của job.

**Tiêu chí hoàn thành:** Bạn phân biệt được mật khẩu Vault với credential bên trong; có bản sao phục hồi hợp lệ; công cụ rekey đúng tệp; có kiểm tra mật khẩu mới, nội dung giải mã và playbook; không để lộ secret khi thử; và có phương án phối hợp CI/controller.

## 11. Những điểm cần nhớ

`ansible-vault rekey` là thao tác luân chuyển **mật khẩu mã hóa tệp Vault**, bảo toàn nội dung rõ nhưng tạo bản mã mới. Dùng `--vault-id` và `--new-vault-id` khi cần chỉ rõ nguồn cũ/mới; kiểm tra các file mục tiêu theo đúng nhãn và tránh nhầm phạm vi giữa production, staging.

Một lần chuyển đổi chỉ có thể coi là xong khi **mật khẩu mới hoạt động**, **nội dung rõ trước/sau trùng nhau**, **playbook được kiểm thử** và **nguồn mật khẩu của controller/CI đã đồng bộ với phiên bản tệp mới**. Bản sao mã hóa cũ và Git history không tự mất hiệu lực, nên nếu có nguy cơ lộ bí mật phải xử lý cả các credential trong hệ thống đích. Đây là cách vận hành Vault an toàn cùng inventory, roles, collections và playbook trên nhiều máy nhất quán.

