# Tác dụng phụ của script, lệnh ngoài và thao tác không lũy đẳng

Infrastructure as Code (IaC) hướng đến việc mô tả trạng thái hạ tầng mong muốn để công cụ có thể đưa môi trường thực tế về trạng thái đó. Trong quá trình triển khai, nhóm thường kết hợp mã khai báo với script, lệnh shell, API bên ngoài hoặc thao tác cơ sở dữ liệu. Những thao tác này có thể tạo tác dụng phụ ngoài phần state mà công cụ IaC quản lý.

Một script chạy thành công một lần chưa chắc an toàn khi chạy lại. Pipeline có thể retry sau timeout, người vận hành có thể chạy lại job, hoặc một lần triển khai có thể thất bại sau khi một phần thao tác đã hoàn tất. Nếu lệnh tạo thêm người dùng, nối thêm dòng vào tệp, gửi yêu cầu tạo tài nguyên hay ghi dữ liệu mới mỗi lần chạy, việc lặp lại có thể tạo trùng lặp hoặc làm môi trường lệch khỏi trạng thái mong muốn.

Hiểu tác dụng phụ và tính lũy đẳng giúp thiết kế script có thể chạy lặp lại, xử lý lỗi từng phần và phối hợp an toàn với quy trình IaC.

## 1. Tác dụng phụ là gì?

Tác dụng phụ (*side effect*) là thay đổi mà một thao tác tạo ra bên ngoài giá trị trả về trực tiếp của nó. Trong quản lý hạ tầng, tác dụng phụ có thể là:

- Tạo, sửa hoặc xóa tài nguyên trên cloud.
- Thay đổi tệp cấu hình, quyền sở hữu, quyền truy cập hoặc trạng thái dịch vụ trên máy chủ.
- Tạo tài khoản, nhóm, khóa hoặc quyền trong hệ thống định danh.
- Ghi bản ghi vào cơ sở dữ liệu, gửi thông báo hoặc kích hoạt một quy trình khác.
- Thay đổi DNS, firewall, cấu hình cân bằng tải hoặc hệ thống giám sát.
- Gửi yêu cầu đến API của nhà cung cấp hoặc một dịch vụ bên thứ ba.

Tác dụng phụ không mặc nhiên là xấu. Tạo một subnet hay cập nhật cấu hình máy chủ đều là tác dụng phụ cần thiết khi triển khai hạ tầng. Rủi ro xuất hiện khi tác dụng phụ không được mô tả rõ, không được theo dõi, hoặc tạo ra kết quả khác nhau mỗi lần cùng một thao tác được thực hiện.

Một vấn đề thường gặp là công cụ IaC quản lý state của tài nguyên khai báo, nhưng không nhất thiết hiểu hết những gì script hoặc lệnh ngoài đã thay đổi. Ví dụ, Terraform có thể biết một máy ảo đã được tạo, nhưng không biết script đã gửi bao nhiêu email, tạo bao nhiêu tài khoản ứng dụng hoặc thêm bao nhiêu dòng vào một tệp trên máy đó. Phần trạng thái bên ngoài này dễ trở thành nguồn sai lệch.

## 2. Phân biệt thao tác lũy đẳng và không lũy đẳng

Một thao tác là **lũy đẳng** (*idempotent*) nếu thực hiện nó một lần hay nhiều lần trên cùng một trạng thái ban đầu đều đưa hệ thống đến cùng một trạng thái cuối. Có thể biểu diễn ý tưởng này bằng:

\[
f(f(x)) = f(x)
\]

Trong đó, `x` là trạng thái trước thao tác và `f` là thao tác cần thực hiện. Sau lần đầu, việc chạy lại không làm trạng thái đích thay đổi thêm.

Một thao tác **không lũy đẳng** có thể tạo ra thay đổi tích lũy mỗi lần chạy. Chẳng hạn, lệnh nối thêm một dòng vào tệp sẽ làm tệp dài hơn sau mỗi lần thực hiện. Gọi API tạo một đối tượng mới cũng có thể tạo thêm một đối tượng khác khi retry.

| Thao tác | Tính chất thường gặp | Vì sao |
|---|---|---|
| Tạo thư mục với `mkdir -p` | Lũy đẳng về trạng thái thư mục | Thư mục đã tồn tại thì lần sau vẫn giữ nguyên sự tồn tại đó |
| Ghi một nội dung cấu hình mong muốn bằng cơ chế quản lý tệp | Có thể lũy đẳng | Nội dung cuối được đối chiếu với nội dung khai báo |
| `echo "setting=value" >> app.conf` | Không lũy đẳng | Mỗi lần chạy lại nối thêm một dòng |
| Tạo người dùng mà không kiểm tra trạng thái hiện tại | Không lũy đẳng hoặc dễ lỗi khi chạy lại | Lần sau có thể báo đã tồn tại hoặc tạo danh tính khác tùy công cụ |
| Gửi API `POST /resources` để tạo tài nguyên | Thường không lũy đẳng | Mỗi yêu cầu có thể tạo một tài nguyên mới |
| Cập nhật một tài nguyên về cấu hình xác định bằng API `PUT` | Thường có thể lũy đẳng | Nhiều lần đặt cùng biểu diễn mong muốn sẽ giữ cùng trạng thái |
| Tăng bộ đếm lên một đơn vị | Không lũy đẳng | Mỗi lần chạy đều làm giá trị tăng thêm |
| Đảm bảo một gói có phiên bản xác định được cài đặt | Có thể lũy đẳng | Trạng thái cuối là gói ở phiên bản mong muốn |

Tính lũy đẳng phụ thuộc vào ngữ nghĩa thực tế của lệnh và trạng thái được xét. Ví dụ, `touch file` đảm bảo tệp tồn tại, nhưng có thể cập nhật thời gian sửa đổi mỗi lần chạy. Nếu thời gian sửa đổi được một hệ thống khác theo dõi, thao tác vẫn có tác dụng phụ quan sát được. Vì vậy, cần xác định rõ trạng thái nào phải ổn định và tác dụng phụ nào được chấp nhận.

## 3. Vì sao script và lệnh ngoài dễ tạo sai lệch?

Script thường được viết để thực hiện một chuỗi hành động: kiểm tra điều kiện, gọi lệnh, ghi tệp, khởi động dịch vụ rồi thông báo kết quả. Chuỗi đó có thể bị gián đoạn ở bất kỳ bước nào.

Ví dụ, một script có các bước:

1. Tạo tài khoản ứng dụng.
2. Tạo thư mục dữ liệu.
3. Ghi cấu hình.
4. Khởi động dịch vụ.
5. Gửi thông báo hoàn tất.

Nếu script hoàn thành ba bước đầu nhưng lỗi ở bước khởi động dịch vụ, lần chạy tiếp theo sẽ bắt đầu lại. Nếu các bước đầu không kiểm tra trạng thái, script có thể tạo tài khoản trùng, ghi lặp cấu hình hoặc tạo thư mục với quyền sở hữu không đúng. Thông báo hoàn tất cũng có thể bị gửi nhiều lần nếu thao tác gửi thành công nhưng phản hồi bị timeout.

Các nguyên nhân thường gặp gồm:

- **Retry sau timeout:** hệ thống gọi lại vì không nhận được phản hồi, dù thao tác đầu tiên có thể đã hoàn tất ở phía dịch vụ.
- **Thất bại một phần:** một số bước đã thay đổi hệ thống trước khi lệnh trả về lỗi.
- **Chạy song song:** hai pipeline hoặc hai người vận hành cùng kiểm tra rồi cùng thực hiện một thao tác, gây race condition.
- **Đầu vào thay đổi:** script phụ thuộc vào thời gian hiện tại, số ngẫu nhiên, dữ liệu từ API hoặc nội dung chưa được cố định.
- **Trạng thái ngoài state:** script cập nhật hệ thống mà công cụ IaC không theo dõi trực tiếp.
- **Hành động không thể đảo ngược:** gửi email, phát hành hóa đơn, xoay khóa, xóa dữ liệu hoặc kích hoạt một quy trình bên ngoài.

Không nên giả định một lệnh chỉ chạy đúng một lần. Trong hệ thống phân tán, người gọi có thể không biết chắc thao tác phía nhận đã hoàn tất hay chưa khi kết nối bị ngắt. Retry là cần thiết để tăng độ tin cậy, nhưng chỉ an toàn khi thao tác có tính lũy đẳng hoặc có cơ chế chống xử lý trùng.

## 4. Nhận diện các lệnh không lũy đẳng

Khi đọc script hoặc cấu hình IaC, hãy chú ý các mẫu sau:

| Mẫu lệnh hoặc hành vi | Tác dụng phụ khi chạy lại | Câu hỏi cần kiểm tra |
|---|---|---|
| Nối nội dung bằng `>>` | Tệp có thêm bản sao của dòng hoặc khối cấu hình | Có thể thay thế toàn bộ nội dung hoặc chỉ cập nhật khi khác không? |
| `useradd`, `groupadd` hoặc tạo khóa | Lỗi do đối tượng đã tồn tại hoặc sinh đối tượng khác | Có kiểm tra danh tính và thuộc tính mong muốn không? |
| `curl -X POST` tạo tài nguyên | Có thể tạo nhiều tài nguyên giống nhau | API có hỗ trợ idempotency key hoặc định danh duy nhất không? |
| `INSERT` bản ghi mới | Có thể tạo bản ghi trùng | Có khóa duy nhất, upsert hoặc migration ledger không? |
| `counter = counter + 1` | Giá trị tăng sau mỗi lần retry | Thao tác có thể đặt giá trị đích hoặc ghi nhận một lần không? |
| Tạo tên tài nguyên theo timestamp/ngẫu nhiên | Mỗi lần chạy sinh tên mới | Tên có cần ổn định và có thể suy ra từ đầu vào không? |
| Gửi email hoặc thông báo | Người nhận có thể nhận nhiều bản sao | Có mã sự kiện duy nhất và bộ chống gửi trùng không? |
| Xóa rồi tạo lại tài nguyên | Có thể gây downtime hoặc mất dữ liệu | Có thể cập nhật tại chỗ hoặc dùng chiến lược thay thế an toàn không? |

Các lệnh gọi ra ngoài cũng cần được kiểm tra theo hợp đồng của công cụ. Một lệnh có tên `deploy`, `sync` hoặc `configure` không đảm bảo nó lũy đẳng. Cần biết lệnh tạo mới hay cập nhật, có tự kiểm tra trạng thái hiện tại không, và phản ứng ra sao khi bị gọi hai lần.

## 5. Thiết kế script có thể chạy lặp lại

Nguyên tắc hữu ích là mô tả trạng thái đích, kiểm tra trạng thái hiện tại và chỉ thực hiện thay đổi cần thiết. Nếu có công cụ quản lý cấu hình khai báo, hãy ưu tiên tài nguyên khai báo thay cho script tự viết.

### Dùng thao tác bảo đảm trạng thái

Các lệnh như `mkdir -p` thể hiện ý định “đảm bảo thư mục tồn tại”. Với tệp cấu hình, nên dùng module quản lý tệp có khả năng so sánh nội dung và chỉ ghi khi cần.

Ví dụ Ansible:

```yaml
- name: Ensure application configuration directory exists
  ansible.builtin.file:
    path: /etc/myapp
    state: directory
    owner: root
    group: myapp
    mode: '0750'

- name: Ensure application configuration has desired content
  ansible.builtin.copy:
    dest: /etc/myapp/app.conf
    owner: root
    group: myapp
    mode: '0640'
    content: |
      listen_port=8080
      log_level=info
  notify: Reload myapp

handlers:
  - name: Reload myapp
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Module `file` và `copy` hướng đến trạng thái khai báo: thư mục có đúng thuộc tính và tệp có đúng nội dung. Handler chỉ được kích hoạt khi nội dung tệp thay đổi, nhờ đó tránh reload dịch vụ không cần thiết ở mỗi lần chạy. Tên service và quyền sở hữu trong ví dụ cần được điều chỉnh theo hệ điều hành và ứng dụng thực tế.

### Kiểm tra điều kiện trước khi tạo hoặc cập nhật

Nếu buộc phải dùng shell, hãy kiểm tra đối tượng đã tồn tại và thuộc tính của nó trước khi tạo. Ví dụ đơn giản:

```bash
if ! id appsvc >/dev/null 2>&1; then
  useradd --system --create-home appsvc
fi
```

Đoạn mã tránh gọi `useradd` khi người dùng đã tồn tại, nhưng chỉ kiểm tra sự tồn tại chưa đảm bảo UID, nhóm, shell hoặc thư mục home hiện tại đúng với mong muốn. Script hoàn chỉnh cần kiểm tra và điều chỉnh các thuộc tính đó, hoặc dùng module quản lý người dùng có tính khai báo. Kiểm tra rồi tạo cũng có thể gặp race condition nếu nhiều tiến trình chạy đồng thời; cần khóa hoặc một cơ chế quản lý có phối hợp khi môi trường cho phép chạy song song.

### Tránh nối thêm dữ liệu mỗi lần chạy

Mẫu sau không an toàn khi retry:

```bash
echo "APP_PORT=8080" >> /etc/myapp/app.env
```

Mỗi lần chạy sẽ thêm một dòng mới. Nếu chương trình đọc biến theo thứ tự, giá trị cuối cùng có thể ghi đè giá trị trước; nếu đọc tất cả dòng, cấu hình trùng có thể gây hành vi khó dự đoán.

Hãy dùng công cụ quản lý tệp để đặt nội dung đích. Nếu cần tự viết script, hãy tạo nội dung mong muốn, so sánh với tệp hiện tại và chỉ thay thế khi khác. Có thể ghi vào tệp tạm cùng filesystem rồi đổi tên để giảm nguy cơ người đọc thấy nội dung ghi dở. Cần xử lý quyền, cleanup tệp tạm và lỗi reload riêng; thao tác thay tệp nguyên tử không làm cho mọi bước sau đó tự động nguyên tử.

## 6. Gọi API và lệnh bên ngoài một cách an toàn

API tạo tài nguyên thường có dạng `POST`. Nếu client gửi yêu cầu, server tạo tài nguyên nhưng phản hồi bị mất, client không thể biết chắc tài nguyên đã được tạo hay chưa. Gửi lại một `POST` có thể tạo đối tượng thứ hai.

Các cách giảm rủi ro gồm:

- **Idempotency key:** gửi một mã duy nhất đại diện cho một ý định nghiệp vụ. Server lưu kết quả của mã đó và trả lại kết quả tương ứng khi nhận yêu cầu lặp lại, thay vì thực hiện lần tạo mới.
- **Định danh ổn định:** dùng tên hoặc khóa tự nhiên được xác định từ môi trường và dịch vụ, sau đó gọi thao tác tạo hoặc cập nhật theo định danh đó nếu API hỗ trợ.
- **PUT hoặc upsert:** ưu tiên thao tác đặt tài nguyên về biểu diễn mong muốn khi hợp đồng API định nghĩa hành vi thay thế rõ ràng.
- **Đọc lại sau timeout:** truy vấn theo định danh hoặc idempotency key để xác định thao tác trước đã thành công chưa trước khi quyết định gửi lại.
- **Ràng buộc duy nhất:** dùng unique constraint hoặc điều kiện phía server để ngăn hai yêu cầu đồng thời tạo cùng một đối tượng logic.

Chỉ thực hiện `GET` rồi mới `POST` không đủ bảo đảm chống trùng. Hai client có thể cùng đọc thấy tài nguyên chưa tồn tại rồi cùng gửi `POST`. Việc kiểm tra và tạo cần được bảo vệ bằng thao tác nguyên tử, khóa, ràng buộc duy nhất hoặc cơ chế idempotency ở phía server.

Với lệnh ngoài, hãy cố định phiên bản công cụ, đầu vào và phạm vi môi trường. Kiểm tra exit code, timeout, đầu ra và trạng thái sau khi chạy. Không suy luận rằng lệnh thành công chỉ vì tiến trình đã kết thúc; một số lệnh có thể trả mã lỗi sau khi đã thực hiện một phần thay đổi.

## 7. Tác dụng phụ trong Terraform và quy trình IaC

Terraform được thiết kế để quản lý tài nguyên thông qua cấu hình và state. Các provisioner như `local-exec` và `remote-exec` cho phép chạy lệnh ngoài, nhưng chúng không biến lệnh đó thành một tài nguyên khai báo đầy đủ.

- `local-exec` chạy lệnh trên máy đang thực thi Terraform, chẳng hạn máy runner của CI/CD.
- `remote-exec` chạy lệnh trên máy từ xa thông qua cấu hình kết nối.
- Provisioner thường được dùng trong những tình huống mà nhà cung cấp hoặc tài nguyên không có cơ chế phù hợp hơn. Tác dụng phụ của chúng có thể nằm ngoài khả năng theo dõi và hội tụ trực tiếp của Terraform.

Ví dụ, nếu một provisioner chạy `echo instance-id >> inventory.txt`, mỗi lần provisioner được thực thi có thể nối thêm một bản ghi. File inventory sau đó không còn phản ánh một trạng thái duy nhất mà chứa lịch sử tích lũy, có thể gồm các ID trùng hoặc tài nguyên đã bị xóa.

Nếu phải dùng provisioner, cần:

- Làm cho script có thể chạy nhiều lần mà không tạo kết quả trùng.
- Dùng đầu vào ổn định và ghi nhận phiên bản hoặc checksum của nội dung cần thực thi.
- Xử lý rõ timeout, lỗi một phần và retry.
- Không dùng provisioner làm cơ chế chính để cài đặt, cấu hình ứng dụng nếu có image, cloud-init, user data, công cụ quản lý cấu hình hoặc pipeline triển khai phù hợp hơn.
- Kiểm tra kết quả ở hệ thống đích thay vì chỉ dựa vào exit code.

Các thuộc tính như `triggers` trên `null_resource` hoặc `terraform_data` có thể điều khiển thời điểm provisioner chạy lại dựa trên giá trị đầu vào. Chúng không tự làm cho lệnh trở nên lũy đẳng. Nếu trigger thay đổi hoặc tài nguyên bị thay thế, lệnh có thể chạy lại; script vẫn phải tự xử lý trường hợp chạy lặp và trạng thái đã thay đổi một phần.

Ưu tiên tài nguyên provider và module khai báo để mô tả hạ tầng. Dùng provisioner như lựa chọn cuối cùng cho phần việc không có cơ chế quản lý phù hợp, đồng thời giới hạn tác dụng phụ và ghi nhận trạng thái bên ngoài nếu cần.

## 8. Migration cơ sở dữ liệu và thao tác có tác động lâu dài

Migration cơ sở dữ liệu là ví dụ điển hình của thao tác cần kiểm soát cẩn thận. Một lệnh `CREATE TABLE` có thể thất bại khi bảng đã tồn tại; một lệnh `INSERT` có thể tạo bản ghi trùng; một lệnh thay đổi schema có thể không thể đảo ngược đơn giản.

Các thực hành thường dùng:

- Quản lý migration theo phiên bản và lưu lịch sử migration đã áp dụng trong một bảng ledger.
- Mỗi migration có định danh duy nhất; công cụ migration kiểm tra ledger trước khi thực hiện lại.
- Dùng transaction khi hệ quản trị và loại thay đổi hỗ trợ giao dịch nguyên tử.
- Thiết kế seed data với khóa duy nhất và thao tác upsert phù hợp để không tạo bản ghi trùng.
- Với thay đổi schema lớn, cân nhắc chiến lược expand-and-contract: thêm cấu trúc tương thích, triển khai ứng dụng chuyển đổi, di chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ ở bước riêng.
- Sao lưu và kiểm tra khả năng phục hồi trước các thao tác có nguy cơ mất dữ liệu.

Không phải mọi lệnh DDL đều được mọi hệ quản trị thực hiện trong transaction theo cùng một cách. Cần xác minh đặc tính của cơ sở dữ liệu cụ thể, thời gian khóa, ảnh hưởng đến truy vấn đang chạy và khả năng rollback. Đánh dấu migration đã chạy chỉ sau khi có bằng chứng thao tác hoàn tất theo quy tắc của công cụ.

## 9. Xử lý retry, lỗi một phần và chạy đồng thời

Một quy trình đáng tin cậy cần giả định rằng thao tác có thể bị gọi lại và có thể thất bại giữa chừng. Thiết kế nên phân biệt:

- **Trạng thái trước khi chạy:** những tài nguyên và dữ liệu đã tồn tại.
- **Trạng thái mong muốn:** kết quả cần đạt sau cùng.
- **Tiến độ đã thực hiện:** các bước nào đã hoàn tất và được xác nhận.
- **Trạng thái lỗi:** thao tác nào thất bại, có thể thử lại hay cần phục hồi.

Các kỹ thuật quan trọng:

1. **Chia thao tác thành bước nhỏ:** mỗi bước có đầu vào, kết quả và điều kiện hoàn tất rõ ràng.
2. **Lưu dấu tiến độ:** ghi nhận định danh thao tác, phiên bản migration hoặc trạng thái workflow để retry có thể tiếp tục an toàn.
3. **Dùng khóa hoặc điều phối:** ngăn nhiều tiến trình cùng thay đổi một tài nguyên hay cùng ghi state.
4. **Dùng transaction khi phù hợp:** nhóm các cập nhật cần thành công cùng nhau thành một đơn vị nguyên tử.
5. **Thiết kế idempotency ở nơi nhận:** không chỉ dựa vào client; dịch vụ đích cần nhận diện yêu cầu lặp.
6. **Dùng retry có giới hạn và backoff:** tránh gửi liên tục khi dịch vụ đang quá tải hoặc chưa sẵn sàng.
7. **Có thao tác bù (compensation):** với quy trình nhiều hệ thống không thể dùng một transaction chung, xác định hành động bù để xử lý khi bước sau thất bại.
8. **Xác minh sau retry:** đọc trạng thái thực tế và xác nhận kết quả cuối, không chỉ kiểm tra lệnh đã trả mã 0.

Không nên hứa hẹn “exactly once” chỉ bằng cách retry ở client. Trong môi trường phân tán, kết nối có thể mất sau khi phía nhận đã thực hiện thao tác. Cách thực tế là kết hợp xử lý ít nhất một lần (at-least-once) với idempotency key, ràng buộc duy nhất, transaction hoặc cơ chế chống trùng phù hợp để đạt hiệu quả tương đương một lần cho nghiệp vụ.

## 10. Đưa kiểm soát tác dụng phụ vào CI/CD

Pipeline IaC nên kiểm tra cả mã khai báo và các script được gọi từ mã đó. Một quy trình có thể gồm:

| Giai đoạn | Kiểm soát cần thực hiện |
|---|---|
| Pull request | Rà soát script, lệnh ngoài, API endpoint và tác dụng phụ dự kiến |
| Kiểm tra tĩnh | Phát hiện lệnh nguy hiểm, bí mật nhúng, thao tác xóa hoặc thay đổi ngoài phạm vi |
| Kiểm thử | Chạy script nhiều lần trên môi trường thử nghiệm và so sánh trạng thái sau mỗi lần |
| Plan | Kiểm tra tài nguyên IaC được tạo, cập nhật, thay thế hoặc xóa |
| Phê duyệt | Xem xét tác động không nằm trong plan, như gửi thông báo hoặc migration |
| Apply | Dùng quyền tối thiểu, khóa state và kiểm soát chạy đồng thời |
| Xác minh | Kiểm tra trạng thái tài nguyên, hệ thống ngoài và log của thao tác |

Một phép thử hữu ích là chạy cùng script hai lần với cùng đầu vào, sau đó so sánh trạng thái hệ thống. Lần chạy thứ hai không nên tạo thêm tài khoản, bản ghi, dòng cấu hình, tài nguyên hoặc thông báo ngoài dự kiến. Có thể kiểm tra thêm trường hợp chạy lần đầu thành công một phần rồi bị dừng, sau đó chạy lại để xác nhận script phục hồi đúng.

Log nên ghi mã thao tác, tài nguyên đích, phiên bản script, thời điểm, kết quả và lỗi cần xử lý. Không ghi token, mật khẩu, khóa riêng hay dữ liệu nhạy cảm. Đối với thao tác tạo/xóa có tác động lớn, nên có phê duyệt, giới hạn phạm vi và phương án phục hồi được xác định trước.

## 11. Danh sách kiểm tra trước khi dùng script hoặc lệnh ngoài

- [ ] Đã xác định rõ tác dụng phụ và hệ thống bên ngoài bị thay đổi.
- [ ] Cùng đầu vào chạy nhiều lần có đưa hệ thống về cùng trạng thái cuối không?
- [ ] Có kiểm tra trạng thái hiện tại trước khi tạo hoặc cập nhật không?
- [ ] Có thể xảy ra timeout sau khi phía nhận đã hoàn tất thao tác không?
- [ ] API có idempotency key, định danh ổn định hoặc ràng buộc chống trùng không?
- [ ] Script có xử lý lỗi một phần và chạy lại an toàn không?
- [ ] Có nguy cơ race condition khi hai pipeline chạy đồng thời không?
- [ ] Có lưu tiến độ, khóa, transaction hoặc thao tác bù khi cần không?
- [ ] Bí mật và quyền truy cập được quản lý an toàn không?
- [ ] Kết quả được xác minh ở hệ thống đích sau khi chạy không?

Script và lệnh ngoài là phần mở rộng hữu ích của quy trình IaC, nhưng chúng cũng có thể tạo trạng thái mà công cụ không quản lý trực tiếp. Khi mô tả rõ tác dụng phụ, ưu tiên thao tác khai báo, thiết kế script lũy đẳng và chuẩn bị cho retry hoặc lỗi một phần, nhóm có thể chạy lại quy trình an toàn hơn và giữ hạ tầng hội tụ về trạng thái mong muốn.
