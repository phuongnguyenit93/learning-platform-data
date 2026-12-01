# Chính sách theo người dùng, role, nhóm, client hoặc thời gian

## Mục tiêu và tình huống xuyên suốt

Trong Keycloak Authorization Services, một policy biểu diễn điều kiện để xem xét cấp quyền. Những điều kiện thường gặp là người gọi thuộc một danh sách người dùng, có role, là thành viên nhóm, sử dụng client được phép hoặc truy cập trong khoảng thời gian hợp lệ.

Bài học sử dụng tình huống xuất báo cáo tài chính của tenant A. Yêu cầu nghiệp vụ là:

> Người thuộc nhóm tài chính tenant A, có trách nhiệm xuất báo cáo, đi qua client báo cáo được duyệt và thực hiện trong cửa sổ vận hành mới được xuất dữ liệu. Một số chuyên gia kiểm toán được chỉ định có thể được cấp quyền theo một nhánh ngoại lệ được phê duyệt riêng.

Sau bài này, người học có thể chọn đúng loại policy, dự đoán phạm vi tác động và kết hợp các điều kiện mà không vô tình mở rộng quyền. Nội dung áp dụng cho API và dịch vụ nói chung, độc lập với ngôn ngữ hay framework.

## 1. Policy là điều kiện; permission gắn điều kiện với việc được bảo vệ

Cần tách ba câu hỏi:

- **Bảo vệ cái gì?** Ví dụ resource `tenant-a-financial-report`.
- **Bảo vệ hành động nào?** Ví dụ authorization scope `export`.
- **Khi nào được phép?** Ví dụ người gọi có role thích hợp và thuộc nhóm tài chính tenant A.

Một policy tên `has-report-export-role` chưa tự bảo vệ endpoint nào. Policy phải được gắn vào permission có phạm vi resource/scope phù hợp; API sở hữu dữ liệu phải thực thi kết quả quyền trước khi trả dữ liệu.

```text
Resource: tenant-a-financial-report
Scope: export
Permission: export-tenant-a-financial-report
Policies: các điều kiện được kết hợp theo yêu cầu nghiệp vụ
```

Các tên trên là ví dụ thiết kế, không phải cú pháp import cấu hình Keycloak. Không giả định tạo policy xong là mọi endpoint tự được bảo vệ.

Bảng lựa chọn ban đầu:

| Loại policy | Câu hỏi chính | Phù hợp khi |
|---|---|---|
| User | Có phải người dùng đã được chỉ định không? | Danh sách nhỏ, ngoại lệ cần quản trị trực tiếp |
| Role | Có trách nhiệm hoặc nhóm năng lực được yêu cầu không? | Quyền đi cùng chức trách |
| Group | Có thuộc nhóm tổ chức được chấp nhận không? | Quyền đi cùng đơn vị, nhóm công tác hoặc cây tổ chức |
| Client | Có phải client nằm trong tập cho phép không? | Hành động chỉ nên đi qua ứng dụng xác định |
| Time | Thời điểm đánh giá có nằm trong điều kiện cho phép không? | Cửa sổ vận hành hoặc quyền có thời hạn |

Không có loại nào trong bảng tự kiểm tra đầy đủ quyền trên từng dòng dữ liệu. Ranh giới tenant, tài nguyên thực tế và điều kiện nghiệp vụ vẫn phải được mô hình hóa hoặc kiểm tra tại dịch vụ.

## 2. User-based policy: cấp điều kiện theo người được chỉ định

User-based policy cho phép chọn một hoặc nhiều người dùng trong cấu hình `Users`. Đây là điều kiện dựa trên danh tính cụ thể, thay vì yêu cầu người đó phải có một role hoặc thuộc một group. Xem [đặc tả User policy trong tài liệu nguồn Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-user-policy.adoc).

Ví dụ, nhóm kiểm toán có hai chuyên gia được phép xem một báo cáo điều tra riêng. Một User policy có thể liệt kê đúng hai người đó, rồi gắn vào permission `view-investigation-report`.

Cách này thuận tiện khi ngoại lệ nhỏ và có thời gian rà soát rõ ràng. Tuy nhiên, nếu hàng trăm người được cấp cùng quyền theo chức trách, liệt kê từng người sẽ làm quản trị quyền khó kiểm soát hơn role hoặc group.

Một mẫu quản trị cho ví dụ:

```text
Policy: named-auditors-2026
Type: User
Users: kiểm toán viên An, kiểm toán viên Bình
Logic: Positive
Mục đích: điều kiện danh tính cho quyền xem bộ báo cáo kiểm toán 2026
```

Những điểm cần quyết định:

- Ai chịu trách nhiệm bổ sung và gỡ người khỏi danh sách?
- Ngoại lệ hết hiệu lực khi nào?
- Người dùng bị chuyển công tác hoặc ngừng hợp tác có được gỡ đúng hạn không?
- Quyền đã cấp từ các permission khác có làm ngoại lệ trở nên rộng hơn dự kiến không?

Không dùng email hay tên hiển thị do request tự gửi để xác định người trong policy. API phải có ngữ cảnh danh tính đã xác thực; dữ liệu hiển thị chỉ giúp người quản trị chọn và kiểm tra đúng tài khoản.

Một User policy cũng không tự diễn đạt “chủ sở hữu của tài liệu đang được yêu cầu”. Danh sách người dùng được chọn trước khác với quan hệ động giữa subject và từng tài nguyên.

## 3. Role-based policy: dựa trên chức trách nhưng phải hiểu nguồn role

Role-based policy sử dụng realm role hoặc client role để đánh giá điều kiện. Với client role, cần xác định cả client sở hữu role, vì tên `exporter` của hai client có thể biểu diễn hai miền quyền khác nhau.

Theo cấu hình được mô tả trong [tài liệu Role policy của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-role-policy.adoc), các role được thêm vào mặc định không là `Required`; khớp một role có thể đủ cho điều kiện đó. Có thể đánh dấu role cần bắt buộc. `Fetch Roles` đổi nguồn đánh giá từ role trong token sang role gắn với người dùng.

### 3.1. Không mặc định rằng thêm hai role nghĩa là cần cả hai

Giả sử người quản trị chọn:

```text
report-viewer
report-exporter
```

Nếu mục tiêu là người xem **hoặc** người xuất đều được xem báo cáo, một policy chấp nhận bất kỳ role nào có thể phù hợp. Nhưng nếu xuất dữ liệu đòi hỏi đồng thời `finance-member` và `report-exporter`, cần thể hiện hai điều kiện bắt buộc rõ ràng.

Một cách dễ đọc là tạo hai Role policy, mỗi policy kiểm tra một role, rồi kết hợp cả hai bằng AND qua aggregated policy có chiến lược phù hợp. Cách khác là dùng cấu hình `Required` đúng với yêu cầu và kiểm tra các trường hợp chỉ có một role.

Khi trộn role Required và không Required trong một policy, không suy diễn semantics chỉ từ giao diện. Hãy đối chiếu phiên bản triển khai và thử các tổ hợp thiếu role bắt buộc, chỉ có role tùy chọn và có đủ role. Một biểu thức đơn giản, tường minh thường dễ rà soát hơn cấu hình trộn nhiều ngoại lệ.

### 3.2. Fetch Roles là thay đổi nguồn quyền

Nếu API hoặc authorization request dùng token đã được lọc role theo client scope, việc bật `Fetch Roles` có thể làm policy nhìn thấy những role gắn với người dùng mà token không mang. Vì vậy, đây là quyết định thiết kế về nguồn quyền, không phải thao tác sửa lỗi thiếu role một cách vô điều kiện.

Khi gặp từ chối ngoài dự kiến, nên kiểm tra:

1. Role được gán trực tiếp, qua group hay composite role?
2. Role thuộc realm hay client nào?
3. Token dùng để đánh giá có đúng issuer, subject và ngữ cảnh client không?
4. Role scope mappings và mapper có đưa role dự kiến vào token không?
5. Chính sách có chủ ý dùng quyền trong token hay quyền tra từ nguồn quản trị?

Không bật một tùy chọn nguồn dữ liệu chỉ để biến một ca bị từ chối thành được phép mà chưa xác định giới hạn quyền mong muốn.

## 4. Group-based policy: dựa trên tổ chức và phạm vi cây nhóm

Group-based policy đánh giá theo membership của nhóm được chọn. Tùy chọn `Extend to Children` cho phép mở điều kiện sang nhóm con; nếu không bật, không được tự coi mọi thành viên nhóm con đều thuộc phạm vi được cấp. `Groups Claim` quy định nguồn claim nhóm khi sử dụng; cách ưu tiên claim và fallback cần đối chiếu phiên bản triển khai. Xem [tài liệu Group policy của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-group-policy.adoc).

Ví dụ cây nhóm:

```text
/tenants
  /tenant-a
    /finance
      /accounting
      /treasury
    /operations
  /tenant-b
    /finance
```

Yêu cầu “mọi thành viên khối tài chính tenant A, gồm kế toán và ngân quỹ” khác với “chỉ thành viên gắn trực tiếp vào nhóm finance”. Tùy chọn bao gồm nhóm con phải phản ánh đúng khác biệt đó.

Tác động quản trị đáng chú ý: khi mở quyền cho cả cây con, việc thêm một nhóm con mới có thể đưa thêm người vào phạm vi quyền mà không sửa policy. Người quản trị cơ cấu nhóm vì thế có thể gián tiếp ảnh hưởng quyền truy cập.

### 4.1. Tên giống nhau ở hai tenant không đồng nghĩa cùng nhóm

Trong ví dụ, `/tenants/tenant-a/finance` và `/tenants/tenant-b/finance` đều kết thúc bằng `finance`. Nếu tích hợp chỉ nhìn tên ngắn, ranh giới tenant dễ bị mất.

Một thiết kế an toàn hơn là dùng định danh nhóm hoặc đường dẫn đầy đủ theo hợp đồng dữ liệu, xác định mapper và kiểm tra đường dẫn thực tế trong token nếu đánh giá từ claim. Đường dẫn đầy đủ vẫn cần được quản trị khi đổi tên hoặc di chuyển cây nhóm.

Ví dụ payload minh họa, không phải tập claim mặc định của mọi deployment:

```json
{
  "sub": "user-minh",
  "groups": [
    "/tenants/tenant-a/finance/accounting"
  ]
}
```

Không giả định claim `groups` luôn tồn tại hoặc group hierarchy tự được phát hành như mong muốn. Cần cấu hình và xác minh nguồn dữ liệu thực tế.

### 4.2. Group và role có ý nghĩa khác nhau

“Thuộc bộ phận tài chính” là quan hệ tổ chức. “Được xuất báo cáo” là năng lực thực hiện hành động. Một người có thể thuộc tài chính nhưng chưa được cấp trách nhiệm xuất dữ liệu.

Trong tình huống bài học, kết hợp Group policy và Role policy có ích nếu nghiệp vụ yêu cầu cả membership lẫn chức trách. Nếu role đã được tổ chức định nghĩa chính xác bao gồm toàn bộ điều kiện và được quản trị như vậy, không cần thêm điều kiện trùng lặp chỉ để làm policy có vẻ chi tiết hơn.

## 5. Client-based policy: kiểm soát ứng dụng trong ngữ cảnh đánh giá

Client-based policy cho phép xác định một tập client được chấp nhận. Cấu hình cơ bản gồm danh sách `Clients` và `Logic`. Xem [tài liệu Client policy của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-client-policy.adoc).

Ví dụ, báo cáo tài chính chỉ được xuất qua ứng dụng `finance-portal`, trong khi một client dùng cho phần mềm thử nghiệm không được phép yêu cầu cùng hành động.

Một policy như vậy không có nghĩa:

- Mọi người dùng đi qua `finance-portal` đều được xuất dữ liệu.
- Chuỗi `client_id=finance-portal` trong body do caller tự khai là bằng chứng đủ.
- Token dành cho API khác trở nên hợp lệ chỉ vì client được đưa vào policy.
- Một public client có client ID được biết đến là một môi trường có thể bảo mật secret.

Client được đánh giá phải đến từ ngữ cảnh xác thực và luồng authorization đã thiết kế. Trong các luồng có backend trung gian, token exchange hoặc service account, cần thử nghiệm client mà policy thực sự nhìn thấy; không ánh xạ máy móc một header hay một claim tùy ý thành kết luận về client.

Đặc biệt, `client` và `audience` trả lời hai câu hỏi khác nhau. Danh tính ứng dụng tham gia lời gọi không thay thế việc API kiểm tra token có được phát hành cho chính API đó hay không.

Một mẫu kết hợp cho portal:

```text
Được xuất = client phù hợp
            AND người dùng có trách nhiệm xuất
            AND thuộc phạm vi tenant A
            AND tài nguyên được yêu cầu thuộc tenant A
```

Nhánh “tài nguyên thuộc tenant A” không được suy ra chỉ vì người gọi đăng nhập qua portal tài chính. Dữ liệu đích vẫn phải được xác minh.

## 6. Time-based policy: cửa sổ được phép không phải thời hạn token

Time-based policy hỗ trợ điều kiện như thời điểm bắt đầu, hết hạn và các thành phần ngày, tháng, năm, giờ, phút. Các điều kiện được cấu hình trong cùng Time policy phải cùng thỏa mãn. Xem [tài liệu Time policy của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-time-policy.adoc).

Hai yêu cầu cần tách biệt:

- Quyền được sử dụng từ một thời điểm cụ thể đến một thời điểm cụ thể.
- Quyền chỉ được sử dụng trong một khung giờ lặp lại.

Một token chưa hết hạn không tự chứng minh rằng hiện tại vẫn nằm trong cửa sổ xuất dữ liệu. Ngược lại, đang trong giờ cho phép không làm token hết hạn trở nên hợp lệ.

### 6.1. Viết yêu cầu bằng múi giờ và mốc chính xác

“Giờ làm việc” là yêu cầu chưa đủ để cấu hình. Cần ghi rõ, chẳng hạn:

```text
Múi giờ nghiệp vụ: Asia/Ho_Chi_Minh
Khoảng cho phép: từ 09:00:00 đến trước 17:00:00
Ngày áp dụng: theo lịch vận hành đã được phê duyệt
```

Sau đó đối chiếu cách provider của phiên bản đang chạy diễn giải thời gian và cấu hình môi trường. Không suy ra rằng múi giờ trình duyệt quản trị hoặc vị trí người dùng tự quyết định thời gian đánh giá.

Trong môi trường nhiều node, đồng hồ và cấu hình múi giờ phải nhất quán. Một node lệch thời gian có thể cho quyết định khác node còn lại ngay tại biên cửa sổ.

### 6.2. Cẩn thận với điều kiện theo thành phần thời gian

Nếu cấu hình Hour là khoảng 9 đến 17 theo so sánh giá trị giờ có bao gồm hai đầu, thì 17:30 vẫn có thành phần giờ bằng 17. Điều đó không diễn đạt yêu cầu “trước 17:00”. Với cùng cách so sánh, khoảng giờ 9 đến 16 và không hạn chế phút mới tương ứng với 09:00 đến 16:59 theo độ phân giải phút.

Đây là ví dụ phân tích logic để kiểm tra cấu hình, không phải cam kết về mọi định dạng giao diện. Hãy thử sát các biên, bao gồm giây nếu nghiệp vụ cần.

`Day of Month` là ngày trong tháng, không phải ngày trong tuần. Không mặc định rằng chọn một khoảng ngày trong tháng tạo được lịch thứ Hai đến thứ Sáu hoặc tự loại ngày nghỉ lễ. Nếu yêu cầu có lịch làm việc phức tạp, cần kiểm tra khả năng provider và chọn cách tích hợp hoặc kiểm soát nghiệp vụ phù hợp.

### 6.3. Quyền được cấp trước đó có thể sống lâu hơn cửa sổ

Nếu quyền được đánh giá lúc 16:59 và API dùng token quyền hoặc cache quyết định trong 15 phút, request lúc 17:05 có thể vẫn dùng kết quả cũ nếu không có cơ chế giới hạn độ mới.

Do đó, thiết kế phải quy định một trong các cách phù hợp: kiểm tra lại tại thời điểm thao tác, giới hạn thời gian tái sử dụng quyết định đến biên cửa sổ hoặc có cơ chế chặn tại API. Chỉ thêm Time policy mà không xem xét vòng đời quyền đã cấp sẽ không bảo đảm thực thi đúng mốc đóng cửa.

## 7. Kết hợp policy: biểu thức nghiệp vụ phải xuất hiện rõ ràng

Quay lại báo cáo tenant A, thiết kế thông thường có thể là:

```text
RegularExport = FinanceGroup
                AND ReportExporterRole
                AND ApprovedClient
                AND ExportWindow
```

Nhánh ngoại lệ cho kiểm toán viên cần được viết riêng:

```text
AuditorExport = NamedAuditors
                AND ApprovedAuditorClient
                AND AuditWindow

FinalDecision = RegularExport OR AuditorExport
```

Ngoại lệ vẫn bị giới hạn bởi tài nguyên và scope của permission. Một người thuộc danh sách kiểm toán không tự được xuất mọi báo cáo của mọi tenant.

```mermaid
flowchart TD
    F[Thành viên nhóm Finance tenant A] --> R[Nhánh xuất thông thường: AND]
    E[Có role Report Exporter] --> R
    C[Client đã duyệt] --> R
    T[Trong cửa sổ xuất] --> R
    U[Kiểm toán viên được chỉ định] --> A[Nhánh kiểm toán: AND]
    AC[Client kiểm toán đã duyệt] --> A
    AT[Trong cửa sổ kiểm toán] --> A
    R --> O[Kết hợp hai nhánh: OR]
    A --> O
    O --> P[Permission export đúng resource tenant A]
    P --> API[API kiểm tra và thực thi]
```

### 7.1. Decision strategy và Logic là hai cấu hình khác nhau

Aggregated policy có thể kết hợp nhiều policy. `Unanimous` yêu cầu mọi policy thành phần cho kết quả dương; `Affirmative` yêu cầu ít nhất một kết quả dương; `Consensus` yêu cầu số kết quả dương lớn hơn số âm và từ chối khi bằng nhau. Xem [tài liệu aggregated policy](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-aggregated-policy.adoc).

`Logic: Negative` đảo kết quả policy, trong khi `Positive` giữ kết quả. Đây không phải cơ chế bảo đảm “deny luôn thắng mọi permission khác”. Xem [Positive and negative logic](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-logic.adoc).

Ví dụ, ghép bốn điều kiện bắt buộc của nhánh thông thường bằng `Affirmative` sẽ cho phép chỉ cần một điều kiện đạt. Người thuộc nhóm Finance có thể được phép dù sai client hoặc ngoài giờ. Đó là lỗi biểu diễn AND thành OR.

Tương tự, một policy phủ định nhóm “bị hạn chế” có thể là một điều kiện của nhánh AND; không được suy ra chỉ cần gắn nó đâu đó là mọi đường cấp quyền khác đều bị chặn. Cần kiểm tra quyết định cuối cùng qua toàn bộ permission liên quan.

## 8. Quy trình cấu hình và kiểm chứng theo yêu cầu

Các nhãn giao diện có thể thay đổi theo phiên bản. Một quy trình khái niệm cho resource server đã bật Authorization Services gồm:

1. Xác định resource và scope `export` cần bảo vệ.
2. Viết điều kiện nghiệp vụ bằng biểu thức AND/OR, kèm phạm vi tenant.
3. Trong phần quản lý policy của resource server, tạo từng policy theo loại tương ứng.
4. Đặt tên, mô tả, nguồn dữ liệu và người chịu trách nhiệm cho từng policy.
5. Tạo aggregated policy nếu cần kết hợp; đặt chiến lược và logic tường minh.
6. Gắn policy vào permission có resource/scope đúng.
7. Dùng chức năng đánh giá của phiên bản đang chạy để kiểm tra các tổ hợp dữ liệu.
8. Kiểm tra tích hợp tại API thật: token, client, tài nguyên và hành động phải khớp với quyết định đã dùng.

Không chỉ kiểm tra một tài khoản được phép. Một ma trận tối thiểu cho nhánh thông thường:

| Membership | Role xuất | Client | Thời gian | Kết quả mong đợi |
|---|---|---|---|---|
| Finance tenant A | Có | Đúng | Trong cửa sổ | Cho phép nếu tài nguyên và điều kiện chung hợp lệ |
| Finance tenant A | Không | Đúng | Trong cửa sổ | Từ chối |
| Finance tenant B | Có | Đúng | Trong cửa sổ | Từ chối |
| Finance tenant A | Có | Sai | Trong cửa sổ | Từ chối |
| Finance tenant A | Có | Đúng | Ngoài cửa sổ | Từ chối |
| Nhóm con Finance A | Có | Đúng | Trong cửa sổ | Phụ thuộc chủ ý của Extend to Children |
| Chỉ được liệt kê trong User policy kiểm toán | Không | Client thường | Trong cửa sổ thường | Không tự vượt các điều kiện của nhánh kiểm toán |

Các kịch bản trong bảng là tiêu chí triển khai, chưa phải kết quả chạy thử một hệ thống thực tế trong bài học này.

Cần bổ sung ca quyền thay đổi sau khi token hoặc cache đã được tạo: gỡ role, chuyển nhóm, hết cửa sổ và thay đổi client tham gia luồng. Chức năng đánh giá policy thành công không thay thế kiểm tra rằng API thực sự từ chối yêu cầu trái phép.

## 9. Quản trị vòng đời policy để tránh quyền trôi dạt

Mỗi policy nên có mô tả trả lời được: điều kiện này phục vụ quy tắc nào, bảo vệ scope nào, lấy dữ liệu từ đâu và ai chịu trách nhiệm sửa đổi. Với ngoại lệ, nên có mốc rà soát và hồ sơ phê duyệt tương ứng trong quy trình quản trị.

Những thay đổi nhìn có vẻ thuộc quản lý danh tính vẫn có thể ảnh hưởng phân quyền:

- Thêm người vào group hoặc thêm nhóm con.
- Thêm composite role hoặc đổi role scope mappings.
- Bật Fetch Roles.
- Thay mapper của claim nhóm.
- Thêm client vào danh sách được phép.
- Đổi múi giờ hoặc cơ chế cache quyết định.
- Gắn cùng policy vào permission rộng hơn dự kiến.

Audit nên liên kết được subject, client trong ngữ cảnh đáng tin cậy, resource, scope, tenant, quyết định và thời điểm. Nếu khả thi, ghi thêm phiên bản chính sách hoặc thông tin thay đổi giúp giải thích vì sao một lời gọi được phép vào thời điểm đó. Không ghi client secret hoặc toàn bộ bearer token vào log.

Chọn policy tốt bắt đầu bằng việc xác định đúng câu hỏi: người nào, chức trách nào, quan hệ tổ chức nào, ứng dụng nào và thời điểm nào. Kết quả chỉ trở thành kiểm soát bảo mật khi các điều kiện được kết hợp đúng, gắn vào đúng tài nguyên và được API thực thi bằng dữ liệu đáng tin cậy.