# Bảo toàn sự kiện, cấu hình và dấu vết thay đổi

## 1. Mục tiêu của bảo toàn bằng chứng

Trong một sự cố danh tính, nhóm vận hành cần trả lời những câu hỏi như: ai đã thay đổi client, quyền nào được cấp thêm, khóa nào được sử dụng, phiên nào có thể bị ảnh hưởng và thay đổi xảy ra trước hay sau khi khoanh vùng.

Nếu chỉ lưu một ảnh chụp màn hình lỗi, nhiều dữ kiện sẽ mất khi log xoay vòng, event hết thời gian lưu, cấu hình được sửa hoặc một nút được thay thế. Ngược lại, thu thập không kiểm soát có thể làm lộ thêm token, credential và dữ liệu người dùng.

**Bảo toàn** là giữ dữ liệu liên quan cùng ngữ cảnh nguồn, thời điểm và dấu vết xử lý để có thể kiểm tra lại. Nó không đồng nghĩa phải thu thập toàn bộ dữ liệu của hệ thống.

Sau bài học, người học có thể:

- Xác định nguồn bằng chứng quan trọng trong hệ thống dùng Keycloak.
- Giữ cấu hình hiện tại trước khi thay đổi và đối chiếu với baseline.
- Phân biệt bản gốc được bảo vệ với bản đã che dùng để phân tích/chia sẻ.
- Lập manifest, kiểm tra toàn vẹn và ghi chuỗi bàn giao.
- Dựng timeline từ nhiều nguồn có độ tin cậy khác nhau.
- Ghi rõ khoảng trống và giới hạn của kết luận.

Nội dung tập trung vào vận hành IAM chung, không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 2. Ưu tiên giữa bảo toàn và khoanh vùng

Một hệ thống đang bị lạm dụng cần được khoanh vùng. Không trì hoãn hành động cần thiết chỉ để chờ có bộ bằng chứng hoàn hảo.

Tuy nhiên, nhiều hành động khắc phục làm mất hoặc thay đổi dữ liệu quan trọng:

| Hành động | Dấu vết có thể thay đổi hoặc mất |
|---|---|
| Chấm dứt phiên | Trạng thái phiên đang tồn tại và liên kết liên quan |
| Xóa client/provider/tài khoản | Cấu hình, quyền và quan hệ cần điều tra |
| Xoay hoặc loại khóa | Thông tin khóa đang hoạt động và trust trước thay đổi |
| Redeploy hoặc thay container | Log cục bộ, trạng thái tạm và thông tin runtime |
| Phục hồi cơ sở dữ liệu | Dữ liệu sau điểm khôi phục và thứ tự thay đổi |
| Thay đổi logging | Nội dung, định dạng và điều kiện quan sát sau đó |

Khi có thể thực hiện an toàn trong thời gian ngắn, ghi trạng thái cần thiết trước khi thay đổi. Nếu phải hành động ngay, ghi rõ thao tác, người thực hiện, thời điểm, lý do và dữ liệu chưa kịp giữ.

Timeline nên phân biệt thay đổi do người tấn công, thay đổi hợp lệ trước sự cố và thay đổi của đội ứng phó. Một lệnh quản trị khẩn cấp cũng có thể tạo audit event mới.

## 3. Lập phạm vi thu thập

Bắt đầu từ một mã sự cố và phạm vi giả định:

```text
Sự cố: thay redirect URI của một client ngoài quy trình
Phạm vi ban đầu: realm đối tác, client portal, khoảng thời gian nghi ngờ
Câu hỏi: ai thay đổi, thay đổi gì, token/phiên nào có thể liên quan?
Nguồn ưu tiên: admin events, cấu hình client, log quản trị và triển khai
```

Sau đó mở rộng theo bằng chứng. Nếu cùng tài khoản quản trị đã sửa provider hoặc role, cần đánh giá các đối tượng liên quan; không giới hạn điều tra vào client đầu tiên chỉ vì đó là nơi cảnh báo xuất hiện.

Ghi:

- Realm, client, tenant và môi trường.
- Phiên bản, bản phân phối và artifact đang chạy.
- Khoảng thời gian nghi ngờ cùng độ không chắc chắn.
- Các câu hỏi mà từng nguồn dữ liệu dự kiến trả lời.
- Chủ sở hữu nguồn và thời gian lưu còn lại.
- Giới hạn truy cập, độ nhạy cảm và dung lượng ước tính.

Không mặc định mọi nguồn đều có dữ liệu từ trước. Bật admin events sau khi phát hiện không tái tạo các sự kiện chưa từng được lưu.

## 4. Kiểm kê các nguồn bằng chứng

| Nguồn | Thông tin có thể cung cấp | Giới hạn cần nhớ |
|---|---|---|
| User events của Keycloak | Đăng nhập, lỗi và các sự kiện danh tính được cấu hình | Chỉ có loại sự kiện đã bật và còn trong thời gian lưu |
| Admin events | Thao tác quản trị, tài nguyên và ngữ cảnh quản trị tùy cấu hình | Không mặc nhiên chứa đầy đủ trạng thái trước/sau |
| Log server Keycloak | Lỗi, xử lý runtime, khởi động và thành phần liên quan | Có thể phân tán theo nút, bị xoay hoặc thiếu chi tiết |
| Cấu hình qua Admin API/export phù hợp | Trạng thái cấu hình tại thời điểm thu thập | Không phải lịch sử; một số dữ liệu có thể bị ẩn hoặc không được xuất |
| Cơ sở dữ liệu và backup nhất quán | Trạng thái và dữ liệu được lưu tại điểm chụp | Cần quy trình phù hợp để có snapshot sử dụng được |
| Proxy/ingress/gateway | Request, tuyến, status và upstream | Có thể không biết quyết định IAM bên trong |
| IdP/LDAP bên ngoài | Xác thực, thay đổi tài khoản/group hoặc quản trị nguồn | Có thể là chính nguồn bị xâm phạm hoặc không đủ retention |
| Ứng dụng/API | Token được chấp nhận, quyết định quyền và hành vi nghiệp vụ | Không tự phản ánh mọi thay đổi tại Keycloak |
| CI/CD, Git và registry | Cấu hình dự kiến, review, triển khai và image | Tác giả/commit time không tự chứng minh ai thực sự thực hiện |
| Secret manager/KMS/HSM | Truy cập bí mật, phiên bản khóa và hoạt động quản lý | Phạm vi audit và mức chi tiết phụ thuộc dịch vụ/cấu hình |

Không coi một nguồn duy nhất là toàn bộ sự thật. Một tài khoản quản trị bị chiếm vẫn có thể tạo log mang tên tài khoản hợp lệ. Một hệ thống bị xâm phạm có thể bị xóa hoặc sửa log cục bộ.

## 5. Hiểu user events và admin events

User events tập trung vào các hoạt động danh tính. Admin events tập trung vào thao tác quản trị. Các loại được lưu, trường dữ liệu, nơi lưu và chính sách hết hạn cần được xác nhận trên đúng phiên bản và cấu hình.

Khi thu thập, giữ cả cấu hình ghi sự kiện:

- Những loại sự kiện nào đang bật?
- Có lưu sự kiện hay chỉ chuyển tới listener ngoài?
- Thời gian hết hạn và cơ chế xóa là gì?
- Admin event có kèm representation không?
- Những listener hoặc đích log nào đang hoạt động?

Nếu không lưu representation, một event vẫn có thể cho biết tài nguyên nào bị cập nhật nhưng không cho biết đầy đủ nội dung thay đổi. Nếu có representation, dữ liệu có thể nhạy cảm và vẫn không nhất thiết bao gồm toàn bộ trạng thái trước/sau.

Không dùng một admin event cập nhật làm bản diff hoàn chỉnh nếu chưa đối chiếu cách event được tạo. Cần kết hợp snapshot, baseline hoặc các nguồn khác.

## 6. Chụp cấu hình hiện tại trước khi sửa

Một snapshot cấu hình có giá trị cần gắn với thời điểm, nguồn và phạm vi cụ thể.

Những nhóm cấu hình thường liên quan:

- Realm, chính sách phiên, token và xác thực.
- Client, loại giao thức, redirect URI, web origin và URL đăng xuất.
- Client scope, protocol mapper và hợp đồng claim.
- Realm/client role, composite role, group và các liên kết quyền.
- Identity Provider, LDAP provider và mapper tương ứng.
- Luồng xác thực, required action và chính sách credential.
- Cấu hình quản trị, tài khoản/quyền quản trị liên quan.
- Metadata khóa công khai, định danh provider khóa và trạng thái sử dụng.
- Hostname, proxy, đường dẫn công khai và cấu hình triển khai.
- Image digest, extension, theme và manifest vận hành liên quan.

Không xuất private key, mật khẩu hoặc mọi biến môi trường vào một file làm việc thông thường chỉ để có “snapshot đầy đủ”. Thu thập metadata và tham chiếu phiên bản khi đủ cho câu hỏi. Nếu bí mật thật sự cần được giữ làm bằng chứng, nó phải có chế độ bảo vệ riêng.

### 6.1. Realm export không phải bản sao toàn hệ thống

Một bản export realm không nên được coi là backup đầy đủ của cơ sở dữ liệu, phiên, sự kiện, khóa bên ngoài, extension và hạ tầng tích hợp. Nội dung phụ thuộc phương thức export, quyền truy cập và phiên bản.

Admin API cũng có thể trả dữ liệu đã ẩn hoặc một phần. Ghi rõ phương thức thu thập và những gì nó không bao phủ.

Không import lại bản export vào môi trường đang điều tra chỉ để kiểm tra file. Thử nghiệm phục hồi hoặc phân tích sâu nên dùng môi trường cách ly phù hợp.

## 7. Giữ dữ liệu nhất quán và hạn chế thay đổi nguồn

Ưu tiên phương thức chỉ đọc với quyền tối thiểu đáp ứng nhiệm vụ. Ghi lại tài khoản/công cụ thu thập, vì chính các request thu thập có thể xuất hiện trong audit hoặc log truy cập.

Với cơ sở dữ liệu, dùng quy trình snapshot/backup nhất quán được hệ quản trị và tổ chức hỗ trợ. Một bản sao file đang ghi hoặc các truy vấn rời rạc ở thời điểm khác nhau có thể không thể hiện cùng một trạng thái logic.

Với log nhiều nút, thu theo đúng phạm vi và xác định các khoảng thời gian chồng lấn. Giữ thông tin instance/pod, thời gian bắt đầu-kết thúc và quá trình thay thế nút.

Không sửa trực tiếp database, xóa dữ liệu sự kiện hoặc khởi động lại hàng loạt chỉ để làm nguồn “dễ thu thập hơn”. Nếu cần thay đổi phục vụ ứng phó, tách rõ đó là hành động khắc phục và ghi vào timeline.

Dữ liệu dễ mất cần được ưu tiên: log sắp xoay, sự kiện gần hết hạn và trạng thái tạm liên quan. Việc thu bộ nhớ hoặc dữ liệu đặc biệt nhạy cảm chỉ nên thực hiện khi có mục tiêu, năng lực và quy trình phù hợp; không phải bước bắt buộc cho mọi sự cố.

## 8. Bản gốc, bản làm việc và bản chia sẻ

Nên phân biệt ba loại artifact:

| Loại | Mục đích | Quy tắc chính |
|---|---|---|
| Bản gốc đã thu thập | Giữ nguyên dữ liệu tại thời điểm thu | Bảo vệ chặt, hạn chế sửa và truy cập |
| Bản làm việc | Phân tích, chuẩn hóa hoặc đối chiếu | Có liên kết đến bản gốc và ghi phép biến đổi |
| Bản chia sẻ | Báo cáo, hỗ trợ và phối hợp | Đã che dữ liệu phù hợp với người nhận |

Một file đã che dữ liệu không còn giống byte với bản gốc. Nó cần hash riêng và hồ sơ cho biết được tạo từ artifact nào, bằng quy trình nào.

Không ghi đè bản gốc bằng bản đã che. Ngược lại, không gửi bản gốc chứa credential chỉ vì người nhận cần hiểu một mã lỗi. Thường có thể trích xuất trường cần thiết hoặc tạo mẫu request với placeholder.

Các dữ liệu cần xem xét gồm token, cookie, authorization code, mật khẩu, bind secret, khóa riêng, thuộc tính người dùng và dữ liệu tenant. Base64, URL encoding hoặc file nén không làm dữ liệu bớt nhạy cảm.

## 9. Hash và manifest bảo toàn

Hash mật mã giúp phát hiện thay đổi nội dung sau khi đã tạo giá trị đối chiếu. Nó không tự chứng minh dữ liệu do ai tạo, dữ liệu nguồn có đúng hay đã bị sửa trước lúc thu thập.

Ví dụ tính SHA-256 cho một file bằng PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'X:\incident-042\originals\admin-events.json'
```

Đây là đường dẫn minh họa, không phải thao tác cần chạy trên môi trường đang điều tra. Chỉ tính hash khi file đã được thu và đóng ổn định theo quy trình.

Một manifest có thể mô tả:

```json
{
  "incident_ref": "incident-042",
  "artifact_ref": "artifact-007",
  "source_type": "keycloak-admin-events",
  "source_ref": "realm-test-01",
  "collected_at": "2026-11-30T08:30:00Z",
  "collection_method": "approved-read-only-export",
  "collector_ref": "responder-03",
  "time_range": {
    "from": "2026-11-30T06:00:00Z",
    "to": "2026-11-30T08:25:00Z"
  },
  "content_hash_algorithm": "SHA-256",
  "content_hash": "<giá-trị-thực-tế>",
  "classification": "restricted",
  "limitations": ["<khoảng-trống-đã-xác-định>"]
}
```

Không coi hash đặt cạnh file trên cùng một máy bị xâm phạm là bảo đảm đầy đủ. Người có thể sửa cả file lẫn hash có thể thay cả hai. Manifest và giá trị đối chiếu cần được bảo vệ bằng cơ chế lưu trữ, quyền truy cập hoặc xác nhận độc lập phù hợp.

Nếu dùng chữ ký cho manifest, quản lý khóa ký và trust của nó riêng. Chữ ký xác nhận theo mô hình khóa đã thiết lập, không biến một nguồn chưa đáng tin thành sự thật.

## 10. Ghi chuỗi tiếp nhận, truy cập và bàn giao

Để kiểm tra lại một artifact, cần biết ai thu, ai nhận, khi nào, bằng cách nào và artifact có bị biến đổi không.

Một bản ghi bàn giao tối thiểu gồm:

```text
Artifact reference
Người/nhóm giao và nhận
Thời điểm UTC
Mục đích truy cập hoặc bàn giao
Kênh/kho được sử dụng
Hash trước và sau khi nhận nếu áp dụng
Phép biến đổi đã thực hiện
Ghi chú về giới hạn hoặc lỗi
```

Tránh dùng tên file như thông tin duy nhất. File có thể đổi tên hoặc hai file có cùng tên nhưng khác nội dung; artifact reference và hash giúp phân biệt.

Ghi hoạt động đọc/trích xuất theo mức cần thiết, hạn chế khả năng sửa và kiểm soát export. Một thư mục “chỉ dành cho điều tra” nhưng ai cũng có quyền ghi chưa bảo đảm bản gốc được giữ nguyên.

Cơ chế lưu bất biến hoặc versioning có thể hữu ích, nhưng vẫn cần xác định quyền quản trị, retention và khả năng xóa/ghi đè thực tế.

## 11. Dựng timeline với thời gian và độ không chắc chắn

Một sự kiện có thể có nhiều thời điểm:

- Thời gian được ghi trong message/claim.
- Thời gian server xử lý và tạo event.
- Thời gian proxy nhận request.
- Thời gian collector tiếp nhận.
- Thời gian người điều tra thu artifact.

Không coi chúng giống nhau. Collector có thể nhận muộn do hàng đợi; đồng hồ giữa các nút có thể lệch; một claim trong token nghi ngờ có thể do người tấn công tự đặt.

Khi chuẩn hóa:

1. Giữ nguyên timestamp gốc và múi giờ/độ chính xác có sẵn.
2. Tạo trường UTC để đối chiếu.
3. Ghi sai lệch đồng hồ đã biết và cách xác định.
4. Giữ event time và ingestion time riêng.
5. Ghi khoảng không chắc chắn thay vì tạo độ chính xác giả.

Không tự sửa timestamp trong bản gốc. Nếu cần điều chỉnh cho phân tích, làm trên bản làm việc và lưu quy tắc chuyển đổi.

Ví dụ:

| Thời điểm chuẩn hóa | Quan sát | Nguồn | Giới hạn |
|---|---|---|---|
| 08:10:02Z | Client bị cập nhật | Admin event | Không có representation trước thay đổi |
| 08:10:04Z | Request quản trị thành công | Proxy | Chỉ xác định tài khoản/kết nối quan sát được |
| 08:12:00Z | Pipeline hợp lệ bắt đầu | CI/CD | Cần đối chiếu artifact và review |
| 08:15:30Z | Token được API chấp nhận | API | Claim không tự chứng minh người thật thực hiện |

## 12. Dấu vết thay đổi cần đối chiếu với baseline

Một snapshot hiện tại cho biết “đang là gì”. Để hiểu “đã thay đổi gì”, cần baseline tin cậy hoặc nhiều snapshot theo thời gian.

Nguồn baseline có thể là cấu hình đã review, artifact triển khai đã xác định, backup được xác nhận hoặc hồ sơ thay đổi được kiểm soát.

Những thay đổi đáng chú ý trong IAM gồm:

- Thêm tài khoản hoặc quyền quản trị.
- Thêm client, mở grant hoặc thay phương thức xác thực client.
- Mở rộng redirect URI/web origin.
- Đổi mapper làm xuất hiện role hoặc claim mới.
- Thay group/composite role hoặc membership có quyền cao.
- Thêm IdP, LDAP provider hoặc thay quy tắc account linking.
- Sửa luồng xác thực, MFA hoặc cơ chế phục hồi tài khoản.
- Thay key provider, metadata, hostname hoặc proxy trust.
- Tắt audit, giảm retention hoặc đổi nơi chuyển log.

Không phải mọi diff đều độc hại. Đối chiếu với thay đổi được phê duyệt, người thực hiện, thời gian triển khai và tác động thực tế.

Lịch sử Git cũng cần được hiểu đúng: commit author hoặc timestamp do client cung cấp không tự chứng minh danh tính người thao tác. Kết hợp dấu vết review, quyền truy cập, pipeline và artifact thực sự được triển khai.

## 13. Đối chiếu nhiều nguồn để đánh giá độ tin cậy

Một chuỗi đối chiếu có thể là:

```text
Admin event cho biết tài nguyên client bị cập nhật
        ↓
Snapshot cho thấy redirect URI hiện tại
        ↓
Baseline cho thấy URI trước đó
        ↓
Proxy cho thấy request quản trị ở cùng khoảng thời gian
        ↓
CI/CD xác nhận có hoặc không có triển khai tương ứng
        ↓
Ứng dụng/API cho thấy việc thay đổi có bị sử dụng hay không
```

Sự trùng khớp làm kết luận mạnh hơn, nhưng vẫn cần phân biệt:

- Tài khoản được dùng với người thật đang điều khiển tài khoản.
- Request thành công với toàn bộ thay đổi đã có hiệu lực ở downstream.
- Có token được cấp với token đã được sử dụng.
- Không tìm thấy log với không xảy ra hành vi.

Nếu log bị thiếu hoặc có dấu hiệu bị can thiệp, ghi rõ. Nguồn độc lập như remote collector, gateway hoặc kho triển khai có thể giúp đối chiếu, nhưng cũng cần đánh giá quyền kiểm soát và khả năng sửa của từng nguồn.

## 14. Bảo vệ dữ liệu và quyền truy cập bằng chứng

Kho bằng chứng có thể nhạy cảm hơn log thông thường vì tập trung cấu hình, định danh và dấu vết truy cập.

Cần xác định:

- Nhóm nào được đọc bản gốc, bản làm việc và bản chia sẻ.
- Dữ liệu được mã hóa và phân phối qua kênh nào.
- Cách truy cập được audit.
- Thời gian lưu và người quyết định kết thúc lưu.
- Cơ chế tạo, quản lý và thu hồi quyền tải/export.
- Cách xử lý bản sao ở máy trạm hoặc artifact hỗ trợ.

Không dùng hash hoặc tên đã rút gọn để mặc định dữ liệu không còn liên quan đến cá nhân. Một định danh ổn định vẫn có thể giúp liên kết hoạt động; mức chia sẻ phải dựa trên nội dung và mục đích.

Giữ retention phù hợp với nhu cầu xử lý và chính sách tổ chức. Nếu cần ngăn dữ liệu liên quan bị xóa tự động trong thời gian điều tra, phối hợp cơ chế lưu giữ được phép thay vì thay đổi retention toàn bộ hệ thống không có phạm vi.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả |
|---|---|
| Sửa cấu hình trước rồi mới chụp | Mất trạng thái cần so sánh |
| Chỉ chụp màn hình | Thiếu dữ liệu có cấu trúc, nguồn và tính đầy đủ |
| Coi bật audit bây giờ là có lịch sử | Bỏ qua khoảng trống trước thời điểm bật |
| Ghi đè bản gốc bằng bản đã che | Mất khả năng kiểm tra lại nguồn |
| Hash file nhưng không bảo vệ manifest | Người có quyền sửa có thể thay cả dữ liệu lẫn hash |
| Tin timestamp mọi nguồn như nhau | Dựng sai thứ tự sự kiện |
| Coi realm export là backup toàn hệ thống | Bỏ sót phiên, sự kiện, khóa hoặc hạ tầng ngoài phạm vi export |
| Gửi raw token/assertion để hỗ trợ | Tạo thêm sự cố lộ credential/dữ liệu |
| Chỉ tìm sự kiện thất bại | Bỏ sót thay đổi và truy cập trái phép thành công |
| Coi tài khoản trong audit là người thực hiện chắc chắn | Bỏ qua khả năng credential hoặc phiên quản trị bị chiếm |

## 16. Quy trình thực hành rút gọn

1. Chọn mã sự cố, câu hỏi và phạm vi ban đầu.
2. Xác định nguồn dễ mất và thời hạn lưu còn lại.
3. Ghi phiên bản, topo, clock và cấu hình audit hiện tại.
4. Thu cấu hình/sự kiện cần thiết bằng phương thức được kiểm soát.
5. Bảo vệ bản gốc, tạo hash và manifest.
6. Ghi mọi thao tác khoanh vùng làm thay đổi nguồn.
7. Tạo bản làm việc đã chuẩn hóa hoặc che dữ liệu khi cần.
8. Đối chiếu baseline, nhiều nguồn và timeline.
9. Ghi kết luận cùng mức chắc chắn, khoảng trống và phạm vi chưa kiểm chứng.
10. Kiểm tra artifact cuối, quyền truy cập và kế hoạch lưu giữ/bàn giao.

Không cần mở rộng thu thập vô hạn khi bằng chứng đã đủ trả lời câu hỏi. Khi phát hiện nhánh ảnh hưởng mới, bổ sung phạm vi có lý do và tiếp tục theo cùng nguyên tắc bảo toàn.

## 17. Bài tập áp dụng

Một cảnh báo cho biết client thanh toán có redirect URI lạ. Admin events đã bật nhưng không lưu representation. Keycloak chạy nhiều nút; một nút sắp bị thay bởi pipeline. Log proxy lưu theo ngày, còn cấu hình được quản lý một phần trong Git.

Hãy lập kế hoạch trả lời:

1. Cần giữ nguồn nào trước khi nút bị thay?
2. Chụp những cấu hình nào trước khi loại redirect URI?
3. Admin event không có representation cho phép kết luận gì và chưa cho phép kết luận gì?
4. Baseline nào đủ tin cậy để xác định thay đổi?
5. Làm sao phân biệt thao tác của đội ứng phó với thao tác nghi ngờ?
6. Manifest và chuỗi bàn giao cần những thông tin nào?
7. Gói bằng chứng chia sẻ có thể bỏ những dữ liệu nhạy cảm nào mà vẫn hữu ích?

Một phương án phù hợp là giữ log liên quan trước khi thay nút, chụp cấu hình hiện tại và trạng thái audit, khoanh vùng thay đổi có ghi thời điểm, rồi đối chiếu admin event với baseline và pipeline. Kết luận phải nêu rõ phần lịch sử nội dung không được admin event lưu, thay vì suy đoán đó là diff đầy đủ.

## 18. Nguyên tắc ghi nhớ

Bằng chứng hữu ích cần có nội dung, nguồn, thời điểm và lịch sử xử lý. Hash giúp kiểm tra toàn vẹn sau thu thập; đối chiếu nhiều nguồn giúp đánh giá những gì đã xảy ra.

Hãy giữ bản gốc được bảo vệ, phân tích trên bản làm việc, chia sẻ bản đã che và ghi rõ giới hạn. Bảo toàn tốt giúp nhóm sửa sự cố mà vẫn còn đủ dấu vết để kiểm tra nguyên nhân, phạm vi và hiệu quả của các hành động ứng phó.