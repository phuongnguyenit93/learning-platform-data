# Ánh xạ danh tính chứng chỉ sang nhóm, vai trò và chính sách quyền tối thiểu

Chứng chỉ số giúp một hệ thống xác minh danh tính của người dùng, thiết bị hoặc workload trong một miền tin cậy. Sau khi xác thực chứng chỉ thành công, hệ thống vẫn cần quyết định chủ thể đó được phép làm gì. Đây là bước phân quyền (authorization), và nó cần một quy trình ánh xạ danh tính chứng chỉ sang một định danh nội bộ, nhóm, vai trò hoặc thuộc tính chính sách có ý nghĩa.

Không nên xem chứng chỉ hợp lệ là giấy phép truy cập. Chứng chỉ chỉ cung cấp bằng chứng mật mã và các thuộc tính danh tính được CA xác nhận theo profile. Quyền truy cập phải được cấp từ chính sách có chủ sở hữu, phạm vi và vòng đời rõ ràng. Nếu hệ thống lấy trực tiếp một chuỗi như `admin`, `finance` hoặc `operator` trong Subject rồi biến nó thành quyền, một lỗi cấp phát hoặc cấu hình CA có thể dẫn tới cấp quyền vượt mức.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Phân quyền truy cập`. Nội dung trình bày ánh xạ danh tính chứng chỉ và kiểm soát quyền theo nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt xác thực chứng chỉ, ánh xạ danh tính và phân quyền.
- Chọn thuộc tính chứng chỉ phù hợp làm khóa ánh xạ tới principal nội bộ.
- Thiết kế ánh xạ an toàn từ danh tính sang nhóm, vai trò và thuộc tính.
- Kết hợp RBAC và ABAC để giới hạn quyền theo tài nguyên, hành động và ngữ cảnh.
- Áp dụng nguyên tắc quyền tối thiểu, mặc định từ chối và phân tách nhiệm vụ.
- Quản lý thay đổi vai trò, gia hạn, thu hồi và cache ánh xạ trong vòng đời chứng chỉ.
- Kiểm thử trường hợp ánh xạ trùng, chứng chỉ sai miền, quyền cũ và quyền vượt phạm vi.

## 1. Ba bước riêng biệt: xác thực, ánh xạ và phân quyền

Một hệ thống dùng chứng chỉ thường phải thực hiện ba quyết định liên tiếp:

1. **Xác thực (authentication):** chứng chỉ có được tin cậy không, có đại diện cho danh tính được mong đợi không, và bên kết nối có chứng minh được quyền sử dụng khóa riêng tương ứng không?
2. **Ánh xạ danh tính (identity mapping):** danh tính được xác thực tương ứng với principal, tài khoản, thiết bị hoặc workload nào trong hệ thống?
3. **Phân quyền (authorization):** principal đó được phép thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào?

Luồng tổng quát:

```text
Chứng chỉ và bằng chứng sở hữu khóa
                |
                v
       Xác thực chứng chỉ
   (trust, validity, identity, purpose)
                |
                v
       Danh tính chuẩn hóa
   (issuer + namespace + subject ID)
                |
                v
       Ánh xạ principal nội bộ
      (account / device / workload)
                |
                v
       Nhóm và vai trò được cấp
                |
                v
      Đánh giá chính sách quyền
    (resource + action + context)
                |
          +-----+-----+
          |           |
        Allow        Deny
```

Các bước này không thể thay thế cho nhau. Một chứng chỉ có thể được xác thực đúng nhưng không ánh xạ được tới tài khoản nào. Một danh tính có thể ánh xạ thành công nhưng không có quyền với tài nguyên đang yêu cầu. Ngược lại, một principal có vai trò quản trị trong hệ thống nhưng chứng chỉ trình bày không chứng minh được đúng principal đó thì không được dùng vai trò ấy.

Ví dụ, một workload trình bày chứng chỉ hợp lệ có URI định danh `urn:example:billing:prod:service:invoice`. Bộ xác thực xác minh chuỗi và khóa. Hệ thống danh tính ánh xạ URI này tới principal `billing-invoice-prod`. Principal được gán nhóm `invoice-readers`, chỉ cho phép đọc hóa đơn. Nếu workload gọi thao tác xóa hóa đơn, xác thực vẫn có thể thành công nhưng authorization phải từ chối.

## 2. Chọn định danh chứng chỉ làm khóa ánh xạ

Ánh xạ cần dựa trên thuộc tính ổn định, có kiểu và được xác minh theo profile. Không nên chọn một chuỗi dễ trùng hoặc có thể do người đăng ký tự khai mà không có kiểm soát.

Các thuộc tính có thể được dùng tùy loại chứng chỉ:

| Thuộc tính | Giá trị sử dụng | Hạn chế cần lưu ý |
|---|---|---|
| SAN dạng URI | Phù hợp định danh workload hoặc principal theo namespace | Phải có quy tắc namespace và quyền đăng ký rõ |
| SAN dạng DNS | Phù hợp ánh xạ máy chủ hoặc dịch vụ theo tên DNS | Tên có thể thay đổi hoặc được dùng chung; cần xác minh quyền kiểm soát tên |
| SAN dạng email | Có thể nhận diện người dùng trong profile phù hợp | Địa chỉ có thể đổi hoặc được cấp lại cho người khác |
| Subject Distinguished Name | Có thể dùng trong miền PKI nội bộ có quy tắc đặt tên | CN, OU hoặc tên hiển thị có thể trùng và không nhất thiết là định danh duy nhất |
| Định danh trong otherName | Có thể biểu diễn ID theo profile chuyên biệt | Cần định nghĩa kiểu, OID, nguồn cấp phát và quy tắc xác minh |
| Issuer + serial number | Nhận diện một chứng chỉ cụ thể trong hồ sơ kiểm toán | Không phải định danh chủ thể ổn định qua các lần cấp lại |
| Fingerprint chứng chỉ | Nhận diện chính xác một bản chứng chỉ | Thay đổi khi chứng chỉ được cấp lại; không phù hợp làm principal lâu dài |

Một khóa ánh xạ nên bao gồm miền tin cậy và loại định danh, không chỉ một chuỗi trần. Ví dụ, cùng giá trị `service-01` có thể xuất hiện trong hai CA hoặc hai namespace. Một khóa logic có thể là:

```text
trust-domain: corporate-workload
issuer: workload-issuing-ca
identifier-type: URI
identifier: urn:example:payments:prod:service:ledger
subject-kind: workload
```

Đây là mô hình minh họa. Hệ thống thực tế cần chuẩn hóa cách biểu diễn issuer, tên định danh, chữ hoa/chữ thường, encoding và namespace theo profile đã chọn. Nếu hai dạng biểu diễn có thể được diễn giải khác nhau, cần một quy tắc chuẩn hóa duy nhất để tránh tạo hai principal cho cùng một chủ thể hoặc gộp nhầm hai chủ thể khác nhau.

### Không dùng số sê-ri hoặc fingerprint làm danh tính lâu dài

Serial number và fingerprint rất hữu ích để nhận diện một chứng chỉ cụ thể, tra cứu trạng thái, kiểm toán và điều tra. Tuy nhiên, khi chứng chỉ được gia hạn hoặc luân chuyển khóa, serial number và fingerprint thường thay đổi. Nếu chúng là khóa principal duy nhất, mỗi lần cấp lại có thể tạo ra một danh tính mới và làm mất liên kết quyền hợp lệ.

Có thể lưu serial number và fingerprint trong bản ghi chứng chỉ gắn với principal, trong khi principal được nhận diện bằng một định danh ổn định đã xác minh. Khi chứng chỉ mới được cấp, hệ thống cập nhật danh sách chứng chỉ hiện hành của principal theo quy trình kiểm soát.

## 3. Nguồn ánh xạ phải có thẩm quyền

Chứng chỉ không phải lúc nào cũng chứa đủ thông tin để xác định nhóm hoặc vai trò. Nguồn cấp phát có thể xác nhận danh tính nhưng không phải cơ quan quản lý quyền nghiệp vụ. Vì vậy, hệ thống nên dùng một nguồn danh tính hoặc registry có thẩm quyền để ánh xạ principal và gán nhóm.

Nguồn có thể bao gồm:

- Danh bạ người dùng do tổ chức quản lý.
- Hệ thống quản lý thiết bị và tài sản.
- Registry workload hoặc danh mục dịch vụ.
- Hệ thống quản trị đối tác.
- Kho ánh xạ danh tính được quản trị và kiểm toán.
- Nguồn thuộc tính nghiệp vụ có chủ sở hữu rõ ràng.

Quy tắc quan trọng là xác định ai được phép ghi nhận hoặc thay đổi ánh xạ. Không cho phép chủ thể tự đăng ký một chứng chỉ rồi tự gán mình vào nhóm đặc quyền. Quyền tạo danh tính, quyền yêu cầu chứng chỉ, quyền phê duyệt nhóm và quyền sử dụng tài nguyên nên được phân tách phù hợp với rủi ro.

Ví dụ, CA có thể xác minh một thiết bị thuộc tổ chức và phát hành chứng chỉ chứa ID thiết bị. Tuy nhiên, việc thiết bị thuộc nhóm `managed-endpoints` hay `privileged-admin-devices` nên đến từ hệ thống quản lý thiết bị và quy trình phê duyệt, không chỉ từ tên thiết bị trong chứng chỉ.

### Thuộc tính chứng chỉ và thuộc tính quyền

Cần phân biệt:

- **Thuộc tính định danh:** xác định chủ thể là ai, ví dụ ID người dùng hoặc URI workload.
- **Thuộc tính phát hành:** cho biết chứng chỉ đến từ CA/profile nào, ví dụ issuer hoặc Certificate Policy OID.
- **Thuộc tính quyền:** mô tả nhóm, vai trò hoặc quyền đã được cơ quan có thẩm quyền cấp.
- **Thuộc tính ngữ cảnh:** trạng thái thiết bị, môi trường, thời điểm, vị trí logic hoặc mức rủi ro tại thời điểm yêu cầu.

Một số profile có thể đưa claim hoặc thuộc tính nhóm vào extension được CA ký. Nếu sử dụng cách này, phải bảo đảm CA có thẩm quyền xác nhận thuộc tính đó, có quy trình cập nhật khi quyền thay đổi, và bên xác thực kiểm tra đúng OID, issuer, profile, thời hạn và ngữ cảnh. Không được diễn giải một extension tùy ý thành quyền chỉ vì nó có tên giống một nhóm nội bộ.

Nếu quyền thay đổi thường xuyên, nên quản lý quyền trong hệ thống authorization hoặc registry riêng thay vì đóng cứng vào chứng chỉ có thời hạn dài.

## 4. Chuẩn hóa principal và tránh ánh xạ mơ hồ

Sau khi xác minh chứng chỉ, hệ thống cần tạo một định danh principal chuẩn hóa. Principal là thực thể mà chính sách truy cập dùng để đánh giá quyền.

Principal có thể là:

- Người dùng hoặc tài khoản cá nhân.
- Thiết bị được quản lý.
- Workload hoặc dịch vụ.
- Đối tác hoặc hệ thống bên ngoài.
- Tài khoản dịch vụ có chủ sở hữu nghiệp vụ.

Quy tắc ánh xạ phải xác định duy nhất một principal hoặc từ chối. Nếu một chứng chỉ khớp nhiều bản ghi, không chọn bản ghi đầu tiên, bản ghi gần giống hoặc bản ghi có quyền cao hơn. Trường hợp mơ hồ cần được xử lý như lỗi danh tính.

Các tình huống cần từ chối hoặc cách ly:

- Không tìm thấy principal tương ứng.
- Một định danh khớp nhiều tài khoản.
- Issuer không thuộc miền được phép ánh xạ.
- Namespace hoặc loại subject không đúng.
- Chứng chỉ có thuộc tính thiếu, sai định dạng hoặc không nhất quán.
- Bản ghi principal đã bị vô hiệu hóa.
- Chứng chỉ đã bị thu hồi hoặc không còn thuộc danh sách chứng chỉ hiện hành.

### Quy tắc chuẩn hóa

Quy tắc chuẩn hóa nên được xác định trước, áp dụng nhất quán và kiểm thử. Ví dụ:

- So sánh URI theo quy tắc của scheme và profile, không tự ý bỏ thành phần phân biệt.
- Không bỏ qua namespace hoặc issuer khi tra cứu.
- Không tự động chuyển đổi email alias thành tài khoản chính nếu chưa có quy tắc quản trị.
- Không dùng so khớp chuỗi con hoặc wildcard rộng cho nhóm đặc quyền.
- Không gộp hai loại GeneralName khác nhau chỉ vì phần văn bản giống nhau.

Nếu cần hỗ trợ alias hoặc tên thay thế, registry phải lưu quan hệ alias một cách rõ ràng, có thời hạn và có chủ sở hữu. Alias không nên làm thay đổi principal gốc ngoài quy trình được phê duyệt.

## 5. Ánh xạ sang nhóm và vai trò

Sau khi xác định principal, hệ thống có thể liên kết principal với nhóm và vai trò. Nhóm thường gom các chủ thể có cùng đặc điểm hoặc nhiệm vụ; vai trò biểu diễn tập quyền được định nghĩa cho một chức năng cụ thể.

Ví dụ:

| Principal | Nhóm | Vai trò | Phạm vi |
|---|---|---|---|
| Người dùng `u-1042` | `finance-analysts` | `report-reader` | Đọc báo cáo tài chính được phân công |
| Thiết bị `device-882` | `managed-endpoints` | `device-client` | Kết nối dịch vụ quản lý thiết bị |
| Workload `invoice-prod` | `billing-services` | `invoice-reader` | Đọc dữ liệu hóa đơn của tenant được gán |
| Workload `settlement-prod` | `payment-services` | `settlement-writer` | Gửi lệnh quyết toán theo giới hạn nghiệp vụ |

Tên nhóm và vai trò chỉ là nhãn. Quyền thực tế phải được định nghĩa ở chính sách, gồm hành động, tài nguyên, phạm vi và điều kiện. Không nên để tên nhóm như `admins` tự động cấp mọi quyền trên toàn hệ thống mà không có giới hạn.

### Nhóm và vai trò khác nhau thế nào?

- **Nhóm** thường mô tả tập hợp chủ thể theo tổ chức, nhiệm vụ hoặc thuộc tính.
- **Vai trò** mô tả trách nhiệm hoặc chức năng có tập quyền đã định nghĩa.
- **Quyền (permission)** mô tả hành động cụ thể trên loại tài nguyên hoặc đối tượng cụ thể.
- **Phạm vi (scope)** giới hạn nơi quyền có hiệu lực, chẳng hạn tenant, dự án, namespace hoặc tập tài nguyên.

Một principal có thể thuộc nhiều nhóm, nhưng không nên tự động hợp nhất mọi quyền của nhóm nếu điều đó vi phạm phân tách nhiệm vụ. Vai trò có thể được gán thông qua nhóm, hoặc trực tiếp theo quy trình có phê duyệt. Cần ghi nhận nguồn và lý do của từng liên kết.

## 6. RBAC: phân quyền theo vai trò

RBAC (Role-Based Access Control) gán quyền cho vai trò, sau đó gán principal vào vai trò. Cách này giúp quản lý tập quyền theo chức năng thay vì cấp từng quyền riêng lẻ cho từng chứng chỉ.

Ví dụ:

```text
Principal: workload-invoice-prod
        |
        v
Role: invoice-reader
        |
        +--> invoice.read
        +--> invoice.metadata.read
        |
        v
Scope: tenant-42
```

Vai trò `invoice-reader` có thể được định nghĩa chỉ cho phép đọc hóa đơn và metadata trong tenant cụ thể. Nó không bao gồm tạo, sửa, xóa hoặc hoàn tiền.

RBAC phù hợp khi nhiệm vụ tương đối ổn định và có thể mô tả bằng một tập vai trò rõ ràng. Tuy nhiên, nếu vai trò quá rộng hoặc số lượng vai trò quá lớn, quản trị sẽ khó khăn. Cần thiết kế vai trò theo trách nhiệm thực tế và tránh tạo vai trò tổng hợp có quyền vượt nhu cầu.

### Phân tách nhiệm vụ

Một số hành động không nên được thực hiện bởi cùng một vai trò trong cùng quy trình. Ví dụ, người tạo giao dịch không đồng thời có quyền phê duyệt giao dịch đó. Hai workload có thể tách vai trò tạo lệnh và xác nhận lệnh.

Cần áp dụng:

- Tách quyền tạo, phê duyệt và thực thi khi rủi ro yêu cầu.
- Hạn chế một principal có đồng thời các vai trò xung đột.
- Kiểm tra xung đột vai trò khi gán nhóm hoặc thay đổi membership.
- Ghi nhận ngoại lệ và yêu cầu phê duyệt bổ sung.
- Rà soát định kỳ vai trò không còn được sử dụng.

Chứng chỉ chỉ xác thực principal. Việc principal có được đồng thời nhận hai vai trò hay không phải do chính sách authorization quyết định.

## 7. ABAC: phân quyền theo thuộc tính và ngữ cảnh

ABAC (Attribute-Based Access Control) đánh giá quyền dựa trên thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Nó hữu ích khi chỉ dùng vai trò không đủ biểu đạt phạm vi hoặc điều kiện.

Một quyết định ABAC có thể xét:

- Thuộc tính chủ thể: principal ID, loại principal, nhóm, vai trò, tenant.
- Thuộc tính tài nguyên: chủ sở hữu, phân loại dữ liệu, tenant, trạng thái.
- Thuộc tính hành động: read, write, approve, delete hoặc execute.
- Thuộc tính môi trường: mức rủi ro, trạng thái thiết bị, thời điểm hoặc yêu cầu bảo mật.

Ví dụ chính sách:

```text
ALLOW invoice.read
WHEN
  principal.type == "workload"
  AND principal.role == "invoice-reader"
  AND principal.tenant == resource.tenant
  AND resource.classification <= "internal"
  AND request.context.device_state == "compliant"
```

Đây là biểu diễn logic minh họa, không phải cú pháp của một nền tảng cụ thể. Hệ thống cần xác định nguồn thuộc tính, cách xác minh và thời hạn hiệu lực của chúng.

ABAC cho phép quyền phụ thuộc vào ngữ cảnh. Tuy nhiên, thuộc tính không đáng tin nếu được lấy từ dữ liệu do chủ thể tự khai. Ví dụ, client không được tự gửi `principal.role=admin` rồi yêu cầu hệ thống tin giá trị đó. Thuộc tính phải đến từ chứng chỉ đã xác minh, registry đáng tin, hệ thống quản lý thiết bị hoặc nguồn ngữ cảnh có thẩm quyền.

### Kết hợp RBAC và ABAC

Một mô hình thực tế thường dùng RBAC để xác định chức năng và ABAC để giới hạn phạm vi:

- RBAC xác định workload có vai trò `invoice-reader`.
- ABAC kiểm tra workload chỉ đọc hóa đơn thuộc tenant của nó.
- Chính sách ngữ cảnh có thể yêu cầu thiết bị hoặc môi trường đáp ứng điều kiện.
- Quy tắc mặc định từ chối mọi hành động không được cho phép rõ ràng.

Cách kết hợp này giúp vai trò không trở thành quyền rộng không giới hạn.

## 8. Nguyên tắc quyền tối thiểu

Quyền tối thiểu (least privilege) yêu cầu mỗi principal chỉ có quyền cần thiết để hoàn thành nhiệm vụ được giao, trong phạm vi nhỏ nhất và thời gian ngắn nhất hợp lý.

Các nguyên tắc áp dụng:

**Giới hạn hành động.** Chỉ cấp đúng hành động cần thiết. Nếu workload chỉ cần đọc, không cấp write, delete hoặc admin.

**Giới hạn tài nguyên.** Quyền cần gắn với tenant, dự án, namespace hoặc tập đối tượng cụ thể, không cấp toàn hệ thống nếu không cần.

**Giới hạn thời gian.** Quyền tạm thời cần tự hết hạn hoặc được rà soát sau thời gian xác định. Không để quyền khẩn cấp tồn tại vĩnh viễn.

**Giới hạn loại chủ thể.** Chứng chỉ thiết bị không tự nhận vai trò người dùng; chứng chỉ workload không tự nhận quyền quản trị cá nhân.

**Giới hạn nguồn CA.** Chỉ principal từ CA và profile được chấp nhận mới được ánh xạ vào nhóm tương ứng.

**Mặc định từ chối.** Nếu không tìm được ánh xạ, thuộc tính thiếu, chính sách không xác định hoặc có xung đột, từ chối thay vì tự cấp quyền mặc định rộng.

**Tách quyền quản trị.** Quyền thay đổi mapping, gán vai trò và thực thi nghiệp vụ cần được phân tách khi rủi ro yêu cầu.

### Quyền tối thiểu theo từng chiều

| Chiều giới hạn | Câu hỏi | Ví dụ |
|---|---|---|
| Chủ thể | Ai được nhận quyền? | Chỉ workload có principal ID đã đăng ký |
| Hành động | Được làm gì? | Chỉ `invoice.read` |
| Tài nguyên | Được làm trên đối tượng nào? | Chỉ hóa đơn thuộc tenant-42 |
| Ngữ cảnh | Khi nào và từ trạng thái nào? | Chỉ khi thiết bị đạt trạng thái compliant |
| Thời gian | Quyền tồn tại bao lâu? | Quyền tạm thời hết hạn sau phiên xử lý |
| Nguồn tin cậy | Chứng chỉ từ miền nào được ánh xạ? | Chỉ CA workload production |
| Số lượng | Có giới hạn tốc độ hoặc hạn mức không? | Tối đa số yêu cầu theo hạn mức dịch vụ |

## 9. Không nhúng quyền biến động vào danh tính chứng chỉ

Chứng chỉ thường tồn tại trong một khoảng thời gian và được phân phối tới nhiều thành phần. Nhóm và vai trò có thể thay đổi nhanh hơn: nhân viên chuyển nhóm, workload đổi nhiệm vụ, thiết bị bị cách ly hoặc quyền đối tác bị rút.

Nếu quyền được nhúng trực tiếp vào chứng chỉ, thay đổi quyền có thể yêu cầu thu hồi và cấp lại chứng chỉ. Điều này làm tăng tải vận hành và tạo khoảng thời gian mà quyền cũ vẫn còn hiệu lực nếu các điểm xác thực chưa cập nhật trạng thái.

Một thiết kế thường phù hợp hơn:

- Chứng chỉ mang định danh ổn định và các ràng buộc xác thực cần thiết.
- Registry hoặc hệ thống danh tính quản lý principal và thuộc tính có thẩm quyền.
- Hệ thống authorization quản lý nhóm, vai trò và permission.
- Quyền được đánh giá tại thời điểm yêu cầu hoặc theo cache có thời hạn ngắn, được kiểm soát.
- Thay đổi quyền được áp dụng độc lập với việc cấp lại chứng chỉ khi danh tính mật mã không thay đổi.

Nếu profile bắt buộc đưa claim quyền vào chứng chỉ, cần xác định rõ issuer nào có thẩm quyền cấp claim, claim nào được phép, thời gian hiệu lực, cách xử lý thay đổi và yêu cầu thu hồi. Không được dùng claim cũ sau khi nguồn quyền đã thay đổi mà không có chính sách kiểm tra freshness.

## 10. Ánh xạ theo từng loại danh tính

### 10.1. Người dùng

Chứng chỉ người dùng có thể ánh xạ tới một tài khoản trong danh bạ bằng định danh ổn định đã xác minh. Email hoặc tên hiển thị có thể thay đổi; nếu dùng chúng làm khóa ánh xạ, cần có quy trình cập nhật và ngăn tái sử dụng gây nhầm lẫn.

Quy trình nên:

1. Xác minh đường dẫn và mục đích chứng chỉ người dùng.
2. Lấy định danh chuẩn hóa theo profile, chẳng hạn ID người dùng đã xác minh.
3. Tra cứu đúng một tài khoản đang hoạt động trong nguồn danh bạ có thẩm quyền.
4. Lấy nhóm và vai trò từ hệ thống quản lý quyền.
5. Áp dụng quyền theo tài nguyên, hành động và ngữ cảnh.
6. Ghi nhận principal và kết quả quyết định mà không lưu khóa riêng.

Nếu người dùng chuyển đơn vị hoặc rời tổ chức, membership và quyền phải được cập nhật. Chứng chỉ còn hạn không giữ lại quyền cũ nếu tài khoản đã bị vô hiệu hóa.

### 10.2. Thiết bị

Chứng chỉ thiết bị ánh xạ tới bản ghi tài sản hoặc thiết bị đã đăng ký. Hệ thống có thể dùng ID thiết bị ổn định, nhưng cần xác minh nó được cấp bởi cơ quan quản lý thiết bị và không thể tự do đăng ký trùng.

Nhóm thiết bị có thể phản ánh trạng thái quản lý như `managed-endpoints`, `quarantined-devices` hoặc `restricted-sensors`. Tuy nhiên, trạng thái tuân thủ cần được lấy từ nguồn quản lý thiết bị có thẩm quyền và có thời hạn cập nhật, không suy ra chỉ từ việc chứng chỉ vẫn còn hiệu lực.

Nếu thiết bị bị mất, không còn được quản lý hoặc bị nghi ngờ xâm phạm, hệ thống cần thu hồi chứng chỉ hoặc ngừng chấp nhận, loại thiết bị khỏi nhóm được phép và chấm dứt phiên hoặc token liên quan theo chính sách.

### 10.3. Workload và dịch vụ

Chứng chỉ workload thường mang định danh dịch vụ hoặc workload trong SAN dạng URI hay namespace theo profile. Hệ thống ánh xạ nó tới một principal dịch vụ, sau đó gán vai trò theo chức năng và môi trường.

Ví dụ:

- Workload đọc báo cáo chỉ nhận vai trò reader.
- Workload tạo hóa đơn chỉ nhận quyền tạo hóa đơn trong tenant được gán.
- Workload xử lý thanh toán có thể được tách quyền khởi tạo và phê duyệt.
- Workload thử nghiệm không được ánh xạ sang nhóm production.

Vì workload có thể được tạo và hủy tự động, việc cấp và thu hồi membership cần gắn với vòng đời triển khai. Không dùng một chứng chỉ chung cho nhiều dịch vụ độc lập nếu cần phân biệt quyền và trách nhiệm.

### 10.4. Đối tác

Chứng chỉ đối tác cần ánh xạ tới một tổ chức và một principal kỹ thuật đã đăng ký. Không suy ra quyền từ tên công ty hoặc Subject do đối tác tự khai. Hợp đồng và thỏa thuận tích hợp cần xác định CA, namespace, mục đích, dịch vụ được phép và quy trình thu hồi.

Quyền đối tác nên bị giới hạn theo API, tenant, dữ liệu và hành động. Việc đối tác có chứng chỉ hợp lệ không có nghĩa họ được truy cập mọi dịch vụ trong tổ chức.

## 11. Xử lý nhiều chứng chỉ cho cùng một principal

Một principal có thể có nhiều chứng chỉ do luân chuyển khóa, dự phòng thiết bị hoặc nhiều điểm kết nối. Hệ thống cần xác định chứng chỉ nào được phép đại diện cho principal và trong khoảng thời gian nào.

Các trường hợp thường gặp:

- Chứng chỉ cũ và mới cùng tồn tại trong cửa sổ chuyển đổi.
- Một workload có chứng chỉ riêng cho từng môi trường.
- Một người dùng có chứng chỉ trên nhiều thiết bị.
- Chứng chỉ dự phòng được giữ để phục hồi theo quy trình.
- Hai chứng chỉ có cùng định danh nhưng đến từ issuer khác nhau.

Không nên chỉ dựa vào SAN giống nhau để chấp nhận mọi chứng chỉ. Cần kiểm tra issuer, profile, mục đích, trạng thái và danh sách chứng chỉ được liên kết với principal. Nếu chính sách cho phép nhiều chứng chỉ, phải xác định rõ giới hạn và cách thu hồi riêng từng chứng chỉ.

Khi chứng chỉ mới được cấp, có thể cập nhật danh sách chứng chỉ hợp lệ của principal trước khi vô hiệu hóa chứng chỉ cũ. Nhưng nếu khóa cũ bị xâm phạm, không nên duy trì cửa sổ chấp nhận chỉ để thuận tiện chuyển đổi; cần xử lý sự cố và thu hồi nhanh.

## 12. Cache ánh xạ và hiệu lực quyền

Để giảm độ trễ, hệ thống có thể cache kết quả ánh xạ principal, nhóm và vai trò. Cache có thể tạo ra rủi ro nếu quyền bị thu hồi hoặc thay đổi nhưng giá trị cũ vẫn được sử dụng.

Cần xác định:

- Cache key có bao gồm issuer, namespace và định danh chuẩn hóa không?
- Cache entry có gắn với chứng chỉ cụ thể hay principal ổn định?
- Thời hạn cache tối đa là bao lâu?
- Sự kiện thay đổi membership có thể vô hiệu hóa cache ngay không?
- Khi nguồn danh tính hoặc authorization không khả dụng, hệ thống xử lý thế nào?
- Phiên hoặc token đã phát hành có thể tiếp tục dùng quyền cũ bao lâu?

Không nên dùng cache dài hạn cho quyền đặc quyền hoặc thuộc tính thay đổi nhanh. Có thể dùng TTL ngắn, cơ chế invalidation theo sự kiện hoặc kiểm tra lại quyền cho hành động nhạy cảm.

Nếu hệ thống phát hành token sau khi xác thực chứng chỉ, token cần có thời hạn phù hợp và audience rõ ràng. Việc thu hồi chứng chỉ không nhất thiết tự động vô hiệu hóa mọi token đã phát hành. Cần chính sách riêng cho token, session và phiên kết nối dài hạn, gồm thời gian sống, thu hồi, introspection hoặc tái xác thực khi cần.

## 13. Thay đổi quyền, thu hồi và kết thúc vòng đời

Ánh xạ danh tính và quyền phải phản ánh trạng thái hiện tại của chủ thể. Các sự kiện quan trọng gồm:

| Sự kiện | Hành động cần xem xét |
|---|---|
| Người dùng chuyển nhóm | Cập nhật membership và vai trò theo phê duyệt mới |
| Người dùng rời tổ chức | Vô hiệu hóa principal, gỡ quyền, thu hồi chứng chỉ nếu cần |
| Thiết bị bị mất | Cách ly thiết bị, thu hồi chứng chỉ và chấm dứt quyền liên quan |
| Workload bị hủy | Gỡ principal hoặc đánh dấu kết thúc, thu hồi chứng chỉ và token |
| Workload đổi môi trường | Cấp danh tính mới hoặc cập nhật mapping qua quy trình được phê duyệt |
| Đối tác hết hợp đồng | Gỡ quyền, vô hiệu hóa mapping và xử lý chứng chỉ đối tác |
| Khóa bị lộ | Thu hồi chứng chỉ, tạo khóa mới, điều tra và đánh giá quyền |
| Vai trò thay đổi | Cập nhật policy/role binding, làm mới cache và đánh giá phiên hiện tại |
| CA hoặc profile bị loại bỏ | Ngừng chấp nhận đường dẫn và rà soát các principal phụ thuộc |

Thu hồi chứng chỉ và thu hồi quyền là hai thao tác khác nhau. Chứng chỉ bị thu hồi cần bị từ chối ở bước xác thực. Principal có thể vẫn tồn tại trong registry nhưng không còn chứng chỉ hợp lệ. Ngược lại, một principal có thể bị khóa hoặc gỡ vai trò dù chứng chỉ của nó vẫn còn hạn và chưa bị thu hồi.

Khi quyền bị rút, cần xác định thời gian tối đa để thay đổi có hiệu lực trên tất cả điểm thực thi. Phiên kết nối lâu dài, cache nhóm và token có thể giữ quyền cũ. Chính sách phải xác định cách kết thúc phiên, làm mới token và vô hiệu hóa cache.

## 14. Quy tắc mặc định từ chối và xử lý lỗi ánh xạ

Hệ thống nên mặc định từ chối khi không thể xác định một principal duy nhất hoặc không thể chứng minh nguồn quyền có thẩm quyền. Những lỗi cần xử lý rõ:

- Không có bản ghi principal.
- Nhiều bản ghi khớp cùng định danh.
- Issuer hoặc trust domain không nằm trong danh sách được phép.
- Namespace hoặc loại subject không phù hợp.
- Bản ghi principal đã bị vô hiệu hóa.
- Không truy cập được nguồn nhóm hoặc vai trò.
- Thuộc tính cần thiết thiếu hoặc đã quá cũ.
- Policy không xác định được hoặc có xung đột.
- Cache chứa mapping đã hết hạn.
- Chứng chỉ hoặc principal đã bị thu hồi.

Không nên tự động gán vai trò mặc định rộng khi không tìm thấy mapping. Nếu cần một vai trò hạn chế để hỗ trợ quy trình đăng ký, vai trò đó phải chỉ cho phép các thao tác onboarding cần thiết và không cấp quyền truy cập dữ liệu nghiệp vụ.

Thông báo bên ngoài có thể chung như “danh tính không được phép cho yêu cầu này”. Log nội bộ nên phân biệt lỗi xác thực, lỗi mapping, principal bị vô hiệu hóa, thiếu vai trò, policy deny hoặc nguồn thuộc tính không khả dụng. Không ghi khóa riêng, token bí mật hoặc toàn bộ dữ liệu nhạy cảm vào log.

## 15. Ví dụ chính sách ánh xạ và quyền

Giả sử hệ thống có ba loại principal:

| Principal ID | Nguồn danh tính | Nhóm | Vai trò | Phạm vi |
|---|---|---|---|---|
| `user:emp-204` | CA người dùng nội bộ + danh bạ | `finance-analysts` | `report-reader` | Báo cáo của đơn vị được gán |
| `device:asset-771` | CA thiết bị + registry tài sản | `managed-endpoints` | `device-client` | Dịch vụ quản lý thiết bị |
| `workload:billing:prod:invoice` | CA workload production + URI SAN | `billing-services` | `invoice-writer` | Tạo hóa đơn trong tenant-42 |

Một quyết định có thể được mô tả bằng chính sách:

```text
IF certificate_path_is_trusted
AND certificate_purpose_is_allowed
AND certificate_status_is_acceptable
THEN resolve exactly one principal

IF principal is active
AND role permits requested action
AND resource belongs to principal's scope
AND required context attributes are valid
THEN ALLOW
ELSE DENY
```

Ví dụ workload `invoice` có vai trò `invoice-writer`. Nó được phép tạo hóa đơn trong tenant-42 nhưng không được phép đọc dữ liệu tenant-99 hoặc xóa hóa đơn đã phát hành. Nếu cùng workload trình bày chứng chỉ đúng nhưng yêu cầu nằm ngoài phạm vi, hệ thống phải từ chối hành động.

Chính sách cần được kiểm tra ở điểm thực thi gần tài nguyên. Không chỉ dựa vào gateway ngoài cùng nếu có đường truy cập trực tiếp tới backend hoặc thành phần khác có thể bỏ qua gateway.

## 16. Kiểm thử ánh xạ và quyền tối thiểu

Bộ kiểm thử nên bao phủ xác thực, mapping, role binding, phạm vi và thay đổi vòng đời. Cần kiểm tra cả trường hợp hợp lệ lẫn trường hợp hệ thống phải từ chối.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Ánh xạ chính xác | Chứng chỉ hợp lệ, issuer và URI/SAN khớp đúng một principal | Resolve đúng principal |
| Không có mapping | Chứng chỉ hợp lệ nhưng không có principal tương ứng | Từ chối, không gán quyền mặc định rộng |
| Mapping trùng | Một định danh khớp nhiều principal | Từ chối và tạo sự kiện điều tra |
| Sai issuer | Cùng định danh nhưng issuer ngoài trust domain cho phép | Từ chối mapping |
| Sai loại định danh | DNS name được dùng trong ngữ cảnh yêu cầu URI workload | Từ chối |
| Subject trùng | Hai chủ thể có tên hiển thị giống nhau | Không gộp principal; dùng định danh chuẩn hóa |
| Serial number đổi khi cấp lại | Chứng chỉ mới có serial khác nhưng cùng principal ổn định | Ánh xạ về đúng principal sau quy trình đăng ký |
| Fingerprint khác | Chứng chỉ mới được cấp sau luân chuyển khóa | Không tạo principal mới ngoài ý muốn |
| Principal bị khóa | Mapping trỏ tới tài khoản đã vô hiệu hóa | Từ chối |
| Vai trò reader gọi write | Principal chỉ có quyền đọc nhưng yêu cầu ghi | Từ chối |
| Sai tenant | Vai trò hợp lệ nhưng tài nguyên thuộc tenant khác | Từ chối |
| Vai trò xung đột | Principal nhận đồng thời hai vai trò không tương thích | Ngăn gán hoặc yêu cầu phê duyệt ngoại lệ |
| Thuộc tính tự khai | Client gửi role/admin trong header hoặc metadata | Bỏ qua dữ liệu không đáng tin |
| Claim chứng chỉ cũ | Quyền trong extension không còn phản ánh trạng thái hiện tại | Từ chối hoặc làm mới theo profile |
| Cache chưa cập nhật | Membership đã bị gỡ nhưng cache còn quyền cũ | Invalidate hoặc hết hạn trong giới hạn quy định |
| Chứng chỉ bị thu hồi | Chứng chỉ bị thu hồi nhưng principal vẫn tồn tại | Không hoàn tất xác thực bằng chứng chỉ đó |
| Principal bị thu hồi quyền | Chứng chỉ còn hạn nhưng tài khoản đã bị vô hiệu hóa | Authorization từ chối |
| Token còn hiệu lực | Quyền đã bị gỡ nhưng token cũ vẫn tồn tại | Token bị giới hạn hoặc vô hiệu hóa theo chính sách |
| Workload test gọi production | Chứng chỉ và mapping thuộc namespace test | Từ chối |
| Không truy cập được registry | Không thể xác minh mapping hoặc thuộc tính bắt buộc | Áp dụng fail-secure hoặc chính sách dự phòng hạn chế |
| Quyền tạm thời hết hạn | Binding đã quá thời gian được phê duyệt | Tự động từ chối sau thời hạn |

Ngoài kết quả allow/deny, cần kiểm tra:

- Log ghi đúng principal, chứng chỉ và policy version đã được dùng.
- Không ghi khóa riêng hoặc token bí mật.
- Quyết định có thể truy vết tới nguồn mapping và người phê duyệt.
- Thay đổi nhóm và vai trò có hiệu lực trong thời gian quy định.
- Cache và token không giữ quyền cũ vượt giới hạn.
- Không có đường truy cập backend bỏ qua authorization.
- Các thành phần áp dụng cùng một cách chuẩn hóa principal.
- Vai trò đặc quyền được rà soát định kỳ và có cơ chế thu hồi nhanh.

## 17. Checklist thiết kế

Trước khi đưa ánh xạ chứng chỉ vào vận hành, hãy trả lời:

1. Chứng chỉ đại diện cho người dùng, thiết bị, workload hay đối tác?
2. Thuộc tính nào là định danh chuẩn hóa và được CA xác minh?
3. Khóa ánh xạ có bao gồm trust domain, issuer, kiểu định danh và namespace không?
4. Nguồn nào có thẩm quyền tạo principal và quản lý trạng thái principal?
5. Ai có quyền gán nhóm, vai trò và thay đổi permission?
6. Một chứng chỉ có thể ánh xạ tới nhiều principal không, và hệ thống xử lý mơ hồ thế nào?
7. Nhóm và vai trò được định nghĩa với hành động, tài nguyên và scope cụ thể chưa?
8. Quyền có được giới hạn theo tenant, namespace, môi trường và thời gian không?
9. Có quy tắc phân tách nhiệm vụ và phát hiện vai trò xung đột không?
10. Thuộc tính động được lấy từ registry hay bị tin từ dữ liệu tự khai?
11. Cache mapping, nhóm, role và token có TTL/invalidation phù hợp không?
12. Khi principal bị vô hiệu hóa hoặc chứng chỉ bị thu hồi, phiên hiện tại được xử lý thế nào?
13. Có mặc định từ chối khi mapping thiếu, trùng hoặc nguồn quyền không khả dụng không?
14. Có kiểm thử cấp lại chứng chỉ, luân chuyển khóa và thay đổi membership không?
15. Log có hỗ trợ kiểm toán mà không làm lộ bí mật hoặc dữ liệu cá nhân không?

## Kết luận

Ánh xạ chứng chỉ sang nhóm và vai trò là cầu nối giữa danh tính mật mã và chính sách truy cập. Hệ thống trước hết phải xác minh đường dẫn, mục đích và danh tính của chứng chỉ; sau đó chuẩn hóa principal bằng định danh ổn định, có namespace và nguồn xác minh rõ ràng. Principal được ánh xạ tới nhóm, vai trò và thuộc tính từ nguồn có thẩm quyền. Chính sách authorization mới quyết định hành động nào được phép trên tài nguyên và trong ngữ cảnh nào.

Quyền tối thiểu yêu cầu giới hạn hành động, tài nguyên, tenant, thời gian và loại chủ thể. RBAC giúp quản lý quyền theo vai trò; ABAC bổ sung điều kiện theo thuộc tính và ngữ cảnh. Không dùng tên nhóm tự khai hoặc chứng chỉ hợp lệ làm giấy phép truy cập. Khi mapping mơ hồ, principal bị vô hiệu hóa, nguồn quyền không khả dụng hoặc điều kiện không đạt, hệ thống cần từ chối theo chính sách. Việc cập nhật membership, cache, token, phiên và thu hồi chứng chỉ phải được phối hợp để quyền cũ không tồn tại lâu hơn dự kiến.
