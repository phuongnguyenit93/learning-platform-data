# Admin CLI và tự động hóa tác vụ

## 1. Admin CLI là một HTTP client quản trị, không phải đường bỏ qua quyền

Keycloak cung cấp Admin CLI, thường được gọi qua `kcadm.sh` trên môi trường shell phù hợp hoặc `kcadm.bat` trên Windows. Công cụ giúp đăng nhập, lấy token và thực hiện các thao tác quản trị mà không phải viết từng HTTP request thủ công.

CLI vẫn chịu kiểm tra quyền của Keycloak. Một lệnh chạy trên máy chủ không tự có quyền quản trị nếu danh tính dùng để xác thực chưa được cấp quyền tương ứng.

Có thể dùng Admin CLI cho:

- Đọc cấu hình và kiểm tra trạng thái.
- Tạo hoặc cập nhật user, client, role, group theo tác vụ.
- Thực hiện những thay đổi quản trị lặp lại được.
- Tích hợp vào job hoặc pipeline khi có kiểm soát danh tính, phạm vi và lỗi.

Tự động hóa tốt không chỉ là thay thao tác click bằng một chuỗi lệnh. Nó phải biết tài nguyên nào thuộc quyền quản lý của job, trạng thái mong muốn là gì và xử lý ra sao khi một bước chỉ thành công một phần.

## 2. Chọn đúng công cụ và phiên bản

Admin CLI thường nằm trong thư mục `bin` của bản phân phối Keycloak. Ví dụ đường gọi:

```text
bin/kcadm.sh
bin\kcadm.bat
```

Dùng phiên bản công cụ đã được kiểm chứng tương thích với server. Khi nâng cấp Keycloak, kiểm tra lại các lệnh, representation JSON và hành vi mà automation dựa vào.

Không suy rằng mọi option trong một ví dụ trên Internet đều có ở bản đang dùng. Kiểm tra trợ giúp của đúng công cụ, chẳng hạn:

```bash
./bin/kcadm.sh help
./bin/kcadm.sh get --help
```

Các ví dụ tiếp theo dùng cú pháp shell kiểu Bash và `kcadm.sh`. Trên Windows, dùng `kcadm.bat` cùng quy tắc quoting của shell thực tế; không sao chép nguyên cách escape dấu nháy giữa các shell.

Với JSON phức tạp, truyền một file UTF-8 đã kiểm tra thường rõ ràng hơn việc ghép rất nhiều tham số có escape.

## 3. Tách realm đăng nhập khỏi realm đích

Một phiên CLI có hai ngữ cảnh cần phân biệt:

| Ngữ cảnh | Ý nghĩa |
| --- | --- |
| Realm xác thực | Nơi danh tính quản trị xin token |
| Realm đích | Realm mà lệnh đọc hoặc thay đổi |

Ví dụ, một service account của realm `training` có thể chỉ quản trị tài nguyên trong `training`. Một danh tính ở master có thể quản trị các realm khác nếu được cấp quyền phù hợp.

Không suy rằng đăng nhập master tự cấp mọi quyền, hoặc rằng mọi danh tính trong realm thường đều là admin của realm đó.

Trong script, chỉ rõ realm đích bằng option phù hợp như `-r training` cho từng thao tác. Không dựa vào giá trị mặc định hoặc ngữ cảnh còn sót lại từ một lần chạy trước.

```text
Server: https://sso.example.com
Authentication realm: training
Target realm: training
Execution identity: realm-automation
```

Một job sản xuất nên kiểm tra server và realm nằm trong tập mục tiêu được phép trước khi ghi. Cùng một tên realm trên hai môi trường không làm chúng trở thành cùng một hệ thống.

## 4. Chọn danh tính cho thao tác thủ công và automation

### Danh tính cá nhân cho công việc tương tác

CLI có thể hỗ trợ xác thực bằng tài khoản quản trị theo cơ chế của công cụ và cấu hình realm. Ví dụ cú pháp đăng nhập tương tác:

```bash
./bin/kcadm.sh config credentials \
  --server 'https://sso.example.com' \
  --realm training \
  --client admin-cli \
  --user operator
```

Cách nhập mật khẩu, yếu tố bổ sung và grant thực tế phải phù hợp với phiên bản và chính sách. Không mặc định luồng username/password của CLI tương đương mọi bước đăng nhập bằng trình duyệt, hoặc có thể dùng với mọi tổ hợp MFA và required action.

Nếu cơ chế không phù hợp chính sách, chọn một luồng hoặc phương thức được hỗ trợ. Không tắt kiểm soát xác thực của quản trị viên chỉ để một lệnh CLI chạy được.

### Service account cho tác vụ máy

Automation nên dùng client và service account riêng cho tác vụ, với quyền tối thiểu. Không lưu mật khẩu admin toàn hệ thống trong pipeline.

Cú pháp minh họa cho client xác thực bằng secret:

```bash
./bin/kcadm.sh config credentials \
  --server 'https://sso.example.com' \
  --realm training \
  --client realm-automation \
  --secret '<injected-client-secret>' \
  --config '/run/keycloak-admin-job/kcadm.config'
```

Đây là minh họa cấu trúc lệnh, không phải hướng dẫn ghi secret thật vào script. Giá trị truyền qua `--secret` có thể xuất hiện trong danh sách tham số tiến trình hoặc log của runner. Việc đổi literal thành biến shell không tự loại bỏ rủi ro này.

Dùng phương thức cấp thông tin xác thực được phiên bản công cụ và môi trường hỗ trợ, cùng runner cô lập và cơ chế quản lý secret phù hợp. Nếu cách truyền credential của CLI không đáp ứng yêu cầu, cân nhắc một client Admin REST có cơ chế xác thực và kênh cấp bí mật phù hợp hơn.

Service account cũng cần đúng role quản trị và role scope mapping. Lấy token thành công không chứng minh lệnh quản trị sẽ được phép.

## 5. File cấu hình CLI chứa dữ liệu nhạy cảm

CLI có thể lưu server, realm và dữ liệu token phục vụ những lệnh tiếp theo trong file cấu hình. File đó phải được đối xử như dữ liệu xác thực, không phải một file cấu hình vô hại để đưa vào kho mã.

Với automation:

1. Tạo thư mục làm việc có quyền truy cập giới hạn.
2. Dùng file config riêng cho lần chạy hoặc danh tính theo thiết kế.
3. Chỉ rõ `--config` để tránh dùng nhầm dữ liệu của người khác.
4. Không chia sẻ cùng file cho những job đồng thời có thể ghi token lên nhau.
5. Không xuất file vào artifact hoặc log.
6. Dọn dữ liệu xác thực khi kết thúc theo chính sách và loại lưu trữ.

Ví dụ các biến không chứa giá trị secret:

```bash
KCADM='./bin/kcadm.sh'
CLI_CONFIG='/run/keycloak-admin-job/kcadm.config'
TARGET_REALM='training'
```

Thư mục `/run/keycloak-admin-job` trong ví dụ phải được chuẩn bị với quyền phù hợp. Không giả định đặt một file ở đường dẫn tạm tự làm nó bí mật.

Tắt shell tracing và kiểm tra cách hệ thống CI lưu command line, environment, standard output và standard error.

## 6. Đọc tài nguyên và hiểu các loại ID

Ví dụ tìm user theo username:

```bash
"$KCADM" get users \
  -r "$TARGET_REALM" \
  -q username=cli-demo-user \
  -q exact=true \
  --fields id,username,enabled \
  --config "$CLI_CONFIG"
```

Không lấy phần tử đầu tiên rồi cập nhật ngay. Kiểm tra kết quả có đúng một đối tượng theo hợp đồng, đúng username đã chuẩn hóa và đúng phạm vi quản lý của job.

Ví dụ tìm client:

```bash
"$KCADM" get clients \
  -r "$TARGET_REALM" \
  -q clientId=sample-web \
  --fields id,clientId \
  --config "$CLI_CONFIG"
```

`clientId` mà ứng dụng sử dụng và `id` nội bộ dùng trong nhiều đường dẫn quản trị là hai giá trị khác nhau.

```text
clientId: sample-web
id nội bộ: một định danh của tài nguyên client
```

Những lệnh thao tác đường dẫn `clients/<id>` thường cần ID nội bộ. Không đưa clientId vào vị trí đó chỉ vì hai giá trị đều là chuỗi.

Tương tự, username và user ID không thay thế nhau. Sau khi xác định đúng tài nguyên, giữ ID rõ ràng trong ngữ cảnh xử lý và kiểm tra lại khi cần.

## 7. Tạo tài nguyên bằng JSON có chủ đích

Một representation cho user thử nghiệm có thể là:

```json
{
  "username": "cli-demo-user",
  "enabled": true,
  "firstName": "Demo",
  "attributes": {
    "automation-owner": ["identity-sync"]
  }
}
```

Giả sử dữ liệu đó được lưu trong `desired-user.json` của job, lệnh tạo có thể là:

```bash
"$KCADM" create users \
  -r "$TARGET_REALM" \
  -f desired-user.json \
  -i \
  --config "$CLI_CONFIG"
```

Option trả ID giúp automation sử dụng dữ liệu có cấu trúc hơn so với việc phân tích một câu thông báo thành công. Hãy kiểm tra hành vi đúng của phiên bản công cụ.

File mẫu không chứa mật khẩu. Nếu tác vụ cần thao tác credentials, phải có quy trình bảo vệ riêng, không nhét bí mật thật vào một JSON sẽ được commit hoặc tải lên artifact.

Attribute `automation-owner` chỉ là ví dụ đánh dấu. Nó không tự là bằng chứng quyền sở hữu nếu người dùng có thể sửa attribute đó. Có thể cần registry quản lý riêng hoặc cấu hình bảo vệ nguồn dữ liệu này.

Không nhận một JSON tùy ý từ nguồn không tin cậy rồi truyền thẳng vào CLI bằng danh tính quản trị. Chỉ chấp nhận field, giá trị và loại tài nguyên trong hợp đồng của job.

## 8. Cập nhật, role mapping và thao tác phá hủy

Ví dụ cập nhật một field của user đã được xác định đúng:

```bash
"$KCADM" update "users/$USER_ID" \
  -r "$TARGET_REALM" \
  -s firstName=Demo \
  --config "$CLI_CONFIG"
```

`USER_ID` phải đến từ bước phân giải đã kiểm tra, không phải dữ liệu caller tùy ý.

Không mặc định lệnh `update` là một HTTP PATCH nguyên tử chỉ thay đúng field theo mọi endpoint. CLI có thể có hành vi đọc và merge trước khi gửi cập nhật, tùy lệnh, option và phiên bản. Cần hiểu request thực tế và nguy cơ ghi đè khi nhiều bên cùng quản lý tài nguyên.

Ví dụ gán một client role nghiệp vụ theo cú pháp hỗ trợ:

```bash
"$KCADM" add-roles \
  -r "$TARGET_REALM" \
  --uusername cli-demo-user \
  --cclientid sample-api \
  --rolename reader \
  --config "$CLI_CONFIG"
```

Phải phân biệt role nghiệp vụ của `sample-api` với role quản trị Keycloak. Kiểm tra hiệu lực composite và quyền kế thừa nếu job quản lý role mapping.

Với xóa, disable hoặc thay thông tin xác thực, cần kiểm tra chặt hơn: target realm, ID, phạm vi job quản lý, ảnh hưởng tới tài khoản dùng chung và trạng thái hiện tại. Không dùng kết quả tìm kiếm gần đúng để xóa tài nguyên.

Không coi việc tài nguyên không nằm trong một file input là lý do tự động xóa nó. Quyền quản lý và ý nghĩa của việc thiếu bản ghi phải được xác định trước.

## 9. Idempotency: chạy lại không tạo tài nguyên hoặc quyền ngoài ý muốn

Một script chỉ chứa lệnh create thường thất bại hoặc tạo hành vi khó đoán khi chạy lại. Automation nên có vòng hòa giải trạng thái:

```text
Đọc trạng thái mong muốn
Đọc trạng thái quan sát được
Xác định đúng đối tượng và quyền quản lý của job
Tính khác biệt trên những field job sở hữu
Lập kế hoạch thay đổi
Áp dụng các thay đổi cần thiết
Đọc lại và xác nhận trạng thái
```

Ví dụ tạo user theo username:

- Không có đối tượng phù hợp: tạo nếu hợp đồng cho phép.
- Có đúng đối tượng thuộc phạm vi quản lý: chỉ cập nhật field job sở hữu.
- Có đối tượng trùng tên nhưng không xác định được quyền quản lý: dừng và báo xung đột.
- Có nhiều kết quả hoặc dữ liệu không nhất quán: không chọn ngẫu nhiên một đối tượng.

Nếu lệnh create trả conflict, đọc lại và xác định nguyên nhân. Không tự xóa đối tượng hiện có rồi tạo lại chỉ để script tiếp tục.

Việc xóa và tạo lại có thể đổi ID, làm hỏng liên kết, membership, token hoặc cấu hình ở hệ thống khác. Nó không phải cách cập nhật tương đương.

## 10. Dry run là trách nhiệm của lớp automation

Không giả định Admin CLI có một option dry run dùng chung cho mọi thao tác. Nếu cần review trước khi áp dụng, automation phải có chế độ tính kế hoạch mà chưa gửi lệnh ghi.

Một kế hoạch có thể gồm:

```text
Target: training / user cli-demo-user
Observed: firstName = Old
Desired:  firstName = Demo
Action:   update field do job quản lý
```

Không đưa token, secret hoặc nội dung credentials vào diff. Nếu có thay đổi nhạy cảm, mô tả loại thay đổi và tham chiếu phiên bản secret thay vì giá trị thật.

Dry run cũng không bảo đảm trạng thái sẽ giữ nguyên tới lúc apply. Trước khi ghi, kiểm tra lại các tiền điều kiện cần thiết và phát hiện thay đổi đồng thời.

Giữ ranh giới field ownership rõ ràng. Một job đồng bộ hồ sơ không nên ghi đè role hoặc cấu hình do nhóm khác quản lý chỉ vì nó đọc được một representation đầy đủ.

## 11. Phân trang và dữ liệu thay đổi trong khi quét

Danh sách user hoặc tài nguyên có thể được phân trang. Không suy rằng một response đã chứa toàn bộ dữ liệu.

Ví dụ:

```bash
"$KCADM" get users \
  -r "$TARGET_REALM" \
  -q first=0 \
  -q max=100 \
  --fields id,username,enabled \
  --config "$CLI_CONFIG"
```

Một job quét nhiều trang cần có điều kiện dừng, giới hạn tải và xử lý lỗi rõ ràng. Dùng dữ liệu có cấu trúc để đếm bản ghi, không đếm dòng văn bản JSON.

Phân trang theo offset không tự là một snapshot nhất quán khi user được tạo hoặc xóa đồng thời. Có thể xảy ra lặp hoặc bỏ sót giữa các trang. Tùy yêu cầu, cần checkpoint, loại trùng theo ID, chạy hòa giải lại hoặc chọn cửa sổ vận hành phù hợp.

Không tăng kích thước trang vô hạn chỉ để tránh viết vòng lặp. Xem cả giới hạn server, user federation và tải của môi trường.

Đặc biệt, không thực hiện xóa hàng loạt dựa trên một lần quét chưa hoàn chỉnh rồi kết luận những đối tượng chưa thấy đã biến mất khỏi nguồn.

## 12. Xử lý lỗi theo ngữ nghĩa thao tác

| Tín hiệu | Hướng xử lý |
| --- | --- |
| Exit code thất bại hoặc dữ liệu đầu ra không hợp lệ | Dừng bước phụ thuộc; không đánh dấu thành công |
| `401` hoặc lỗi thông tin xác thực | Kiểm tra token, client và cơ chế xác thực; khôi phục có giới hạn |
| `403` | Kiểm tra quyền của danh tính và target realm; không retry bằng cách thêm quyền rộng tùy tiện |
| `404` | Xác minh ID, realm và vòng đời resource; không mặc định có thể bỏ qua mọi trường hợp |
| `409` | Đọc lại, xác định trùng hoặc thay đổi đồng thời và hòa giải |
| `429` | Tôn trọng giới hạn và chỉ dẫn phù hợp, giảm tải |
| `5xx` hoặc timeout | Có thể thử lại có giới hạn nếu ngữ nghĩa và trạng thái cho phép |

Không chỉ kiểm tra một câu trong standard output. Thu thập exit code và phân tích response hoặc lỗi theo cách công cụ hỗ trợ.

Retry phải có số lần và tổng thời gian tối đa, backoff phù hợp và điều kiện dừng. Lỗi cấu hình dứt khoát không được thử lại vô hạn.

Với create hoặc tác vụ có tác dụng phụ, timeout có thể xảy ra sau khi Keycloak đã xử lý. Trước khi gửi lại, đối chiếu trạng thái bằng khóa nghiệp vụ và ID đáng tin cậy theo thiết kế. Không giả định POST là idempotent chỉ vì được gọi qua CLI.

Nếu cần khôi phục credential, không dùng cơ chế “mọi lỗi đều đăng nhập lại” gây vòng lặp và tăng tải token endpoint.

## 13. Thay đổi nhiều bước không tự là một giao dịch

Một tác vụ có thể gồm:

```text
Tạo user
Thêm vào group
Gán role
Gửi bước tiếp theo của quy trình
```

Nếu bước thứ ba thất bại, hai bước trước có thể đã tồn tại. Một chuỗi lệnh CLI không tự cung cấp rollback nguyên tử.

Cần thiết kế:

- Trạng thái của từng bước và checkpoint cần thiết.
- Cách chạy lại tiếp tục từ trạng thái đã quan sát.
- Bước nào có thể bù trừ an toàn.
- Bước nào phải dừng để xử lý riêng.
- Cách báo cáo kết quả từng phần.

Không xóa user như một rollback mặc định nếu user có thể đã được hệ thống khác liên kết hoặc có hoạt động sau khi tạo. Bù trừ cũng là một thao tác có quyền và tác dụng phụ.

Chỉ báo thành công khi đã đọc lại hoặc xác minh trạng thái cuối cùng theo hợp đồng. Exit code của bước cuối không đại diện cho toàn bộ job nếu những bước trước đã bị bỏ qua hoặc che lỗi.

## 14. Kiểm thử automation trước khi dùng rộng

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Chạy trên trạng thái rỗng | Tạo đúng những tài nguyên thuộc hợp đồng |
| Chạy lần hai cùng input | Không tạo bản sao hoặc thay đổi không cần thiết |
| Đối tượng trùng tên ngoài quyền quản lý | Báo xung đột, không chiếm hoặc xóa |
| Sai server hoặc realm đích | Dừng trước thao tác ghi |
| Danh tính chỉ đọc thử ghi | Bị từ chối, không có tác dụng phụ |
| Secret hoặc token không còn hợp lệ | Có điểm dừng và lỗi rõ |
| Dữ liệu nhiều trang | Quét đúng phạm vi, không suy danh sách đầu là toàn bộ |
| Job dừng giữa các bước | Chạy lại hòa giải đúng trạng thái từng phần |
| Hai job cùng tác động một resource | Phát hiện hoặc xử lý cạnh tranh theo thiết kế |
| Timeout sau create | Không tạo đối tượng trùng do retry mù quáng |
| Role hoặc schema thay đổi sau nâng cấp | Kiểm thử lại, không giả định tương thích |
| File config hoặc log được thu thập | Không lộ dữ liệu xác thực vào artifact |

Dùng tài nguyên thử nghiệm và profile quyền gần với vận hành thật. Chạy mọi ca bằng admin toàn quyền sẽ che lỗi thiếu hoặc quá rộng quyền của danh tính automation thực tế.

## 15. Audit và kết quả của một lần chạy

Một báo cáo job nên có:

```text
Mã lần chạy
Phiên bản công cụ và cấu hình automation
Server và realm đích
Danh tính thực thi, không ghi token hoặc secret
Số đối tượng đã đọc, tạo, cập nhật, bỏ qua và lỗi
Các thay đổi đã xác minh
Những bước còn dang dở hoặc cần xử lý
Correlation ID hoặc mốc thời gian để đối chiếu sự kiện
```

Admin Events tại Keycloak có thể giúp xác nhận thao tác được ghi nhận. Tuy nhiên, không mặc định mọi lần đọc đều có cùng mức audit. Job cần lưu dấu vết phù hợp của chính nó, với dữ liệu tối thiểu và quyền truy cập được kiểm soát.

Nếu automation được một người yêu cầu, có thể cần giữ cả actor khởi tạo lẫn service account thực thi. Không lấy `requestedBy` do nguồn không tin cậy tự khai làm bằng chứng duy nhất.

Admin CLI giúp chuẩn hóa thao tác quản trị khi đi cùng một lớp automation có kỷ luật: danh tính hẹp, target rõ, dữ liệu có cấu trúc, hòa giải trạng thái, retry có giới hạn và kiểm tra kết quả. Giá trị của công cụ nằm ở khả năng lặp lại một hành vi đã được kiểm chứng, chứ không chỉ ở việc chạy được nhiều lệnh liên tiếp.