# Quản lý biến, tài khoản thử nghiệm và thông tin bí mật

Một bộ Synthetic tests dùng credential điền tay ở nhiều nơi sẽ khó xoay vòng và dễ tạo lỗi không phản ánh tình trạng ứng dụng. Khi nhiều lượt chạy dùng chung token hoặc tài nguyên thử, chúng còn có thể làm mất hiệu lực phiên của nhau, đọc nhầm dữ liệu hoặc để lại trạng thái sau thất bại.

Bài học thuộc chương **Kiểm thử tổng hợp**, tập trung vào cách tổ chức variables, danh tính thử nghiệm và secrets cho Datadog Synthetic API, Multistep API và Browser tests. Mục tiêu là thu được bằng chứng vận hành có ích, quản lý quyền và vòng đời dữ liệu, đồng thời hạn chế bí mật xuất hiện trong cấu hình hoặc kết quả. Ví dụ dùng tên, tài khoản, endpoint và giá trị giả; bài viết không đọc secret thật, không tạo tài khoản, không đổi quyền hoặc cấu hình test bên ngoài.

## 1. Phân biệt cấu hình, danh tính và bí mật

Không phải mọi variable đều là secret, và không phải mọi secret đều có cùng vòng đời. Bắt đầu bằng phân loại dữ liệu mà một test cần:

| Nhóm dữ liệu | Ví dụ tự dựng | Đặc điểm cần quản lý |
| --- | --- | --- |
| Cấu hình đích | Base URL, path API, tenant lab | Phải đúng môi trường và origin được tin cậy |
| Danh tính | Username thử, OAuth client ID | Cho biết ai đang gọi; có thể là thông tin nội bộ |
| Credential dài hạn | Password, client secret, private key | Cần quyền sử dụng và xoay vòng riêng |
| Credential ngắn hạn | Access token, session cookie, OTP | Có thời hạn và ngữ cảnh sử dụng |
| Dữ liệu runtime | Resource ID, CSRF token, nonce | Phải lấy đúng lượt chạy và đúng bước |
| Dữ liệu đối chiếu | SKU giả, trạng thái mong đợi | Ổn định theo hợp đồng kiểm thử |

Một ID tài nguyên có thể không phải credential nhưng vẫn nhạy cảm nếu nó chỉ ra khách hàng hoặc đối tượng thật. Tên biến và tag cũng có thể tiết lộ thông tin, dù giá trị biến đã được che.

Datadog khuyến nghị tài khoản riêng cho Synthetic tests và hỗ trợ lưu secret trong global variables có obfuscation. Xem [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/). Áp dụng cùng tư duy phân loại cho cả đầu vào và dữ liệu thu được từ response.

## 2. Chọn phạm vi biến theo nhu cầu sử dụng

Local variables phục vụ phạm vi một test; global variables có thể dùng lại qua bộ test. Cả hai có tùy chọn che giá trị theo cấu hình hỗ trợ. Xem [Use Authentication in API and Multistep API Tests](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

| Tình huống | Thiết kế thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Nhiều test cùng dùng base URL của lab | Cấu hình dùng chung có owner | Đổi URL làm cả bộ test gọi nhầm môi trường |
| Một test có fixture riêng | Local variable | Tạo global chỉ vì mọi trường đều chấp nhận variable |
| Nhiều test dùng cùng client secret đã được phép | Global secret có giới hạn truy cập | Nhân bản giá trị vào từng request |
| Token do bước auth cấp cho một run | Extracted value của chuỗi | Chia sẻ một token thay đổi giữa các run |
| ID vừa tạo trong một giao dịch thử | Output của bước tạo | Dùng ID còn sót của run trước |
| Nhãn phân biệt lượt thực thi | Giá trị runtime có vòng đời rõ | Dùng cùng dữ liệu ghi cho mọi location |

Dùng chung cấu hình giúp thay đổi nhất quán, nhưng cũng mở rộng phạm vi ảnh hưởng của một lần sửa. Biến chỉ phục vụ một test không cần trở thành dependency của cả nhóm.

Không khai báo hai nguồn trùng tên rồi kỳ vọng runner tự chọn theo ý người viết. Đặt tên phân biệt input cấu hình với output runtime, và kiểm chứng giá trị được sử dụng theo contract mà không in secret ra.

## 3. Nhìn vòng đời thay vì chỉ nơi lưu

```mermaid
flowchart LR
    I[Cấp danh tính thử có owner] --> S[Lưu credential ở nơi được phép]
    S --> V[Tham chiếu qua variable và quyền phù hợp]
    V --> R[Thực thi test và lấy token hoặc ID runtime]
    R --> E[Đánh giá kết quả đã hạn chế dữ liệu nhạy cảm]
    E --> O[Theo dõi hết hạn và thay đổi]
    O --> C[Xoay vòng hoặc thu hồi]
    C --> S
```

Vòng đời này có nhiều hệ thống: ứng dụng cấp quyền cho account; Datadog quản lý test và variable; nơi chạy test thực thi request; kết quả cung cấp dữ liệu điều tra. Một control ở Datadog không tự thay đổi quyền của account trong ứng dụng.

Ví dụ, che password trên giao diện chưa làm account hết quyền ghi đơn hàng. Xóa variable chưa chắc đã thu hồi token còn hiệu lực ở backend. Pause một test dừng việc tạo lượt chạy mới theo trạng thái áp dụng nhưng không tự xóa dữ liệu nghiệp vụ nó đã tạo.

Vì vậy, ghi riêng chủ sở hữu account, secret, test, runtime data và quá trình thu hồi. Một nhóm có thể sở hữu nhiều vai trò, nhưng không để chúng trở thành trách nhiệm vô danh.

## 4. Đặt tên và mô tả để sửa được mà không xem secret

Ví dụ một bộ tên cho catalog lab:

```text
LAB_CATALOG_BASE_URL
LAB_CATALOG_CLIENT_ID
LAB_CATALOG_CLIENT_SECRET
LAB_CATALOG_ACCESS_TOKEN
LAB_CATALOG_RUN_KEY
LAB_CATALOG_RESOURCE_ID
```

Tên uppercase và dấu gạch dưới phù hợp quy tắc global variable được Datadog mô tả trong [Synthetic Settings](https://docs.datadoghq.com/synthetics/platform/settings/). Đó là quy ước ví dụ cho bài học, không phải tên biến Datadog tạo tự động.

Mô tả nên cho biết mục đích, owner, môi trường, account tham chiếu, tập test sử dụng và quy trình thay thế. Không đưa giá trị secret, OTP seed, URL có token hoặc câu trả lời khôi phục account vào mô tả.

Một inventory có ích có thể ghi:

```text
Tên biến: LAB_CATALOG_CLIENT_SECRET
Mục đích: Cấp token cho Synthetic API đọc catalog lab
Owner: Nhóm catalog
Credential reference: synthetic-catalog-lab / phiên bản quản lý nội bộ
Phạm vi: env lab; endpoint auth và API catalog được xác nhận
Consumers: Danh sách test hoặc nhóm test được phép
Rotation: Theo chính sách credential của tổ chức
Bằng chứng mới nhất: Thời điểm run kiểm chứng và version đã áp dụng
```

“Credential reference” là metadata để tìm đúng bản ghi quản lý, không phải một phần secret. Người trực ca nên biết phải liên hệ ai và kiểm tra điều gì mà không cần copy credential vào chat.

## 5. Ví dụ lab tách credential dùng chung và token runtime

Giả sử API catalog lab cho phép danh tính máy `synthetic-catalog-lab` đọc một mặt hàng giả. Bộ test gồm một chuỗi lấy token rồi gọi endpoint đọc.

Thiết kế dữ liệu:

- Base URL và client ID là cấu hình của lab, có owner xác nhận.
- Client secret được lưu bằng variable được bảo vệ, chỉ dùng ở endpoint auth tin cậy.
- Access token được extract từ response auth để dùng trong chuỗi hiện tại.
- ID hoặc SKU dữ liệu giả được quản lý riêng, không chứa khách hàng thật.
- Run key để nối bằng chứng giữa các bước; vòng đời được định nghĩa trước khi dùng với retries.

Không dùng cùng biến `LAB_CATALOG_ACCESS_TOKEN` làm cả token điền tay dài hạn lẫn output extraction. Nếu auth fail nhưng bước sau còn dùng token cũ, test có thể che một sự cố của đường xác thực.

Nếu nhiều test cần cùng credential dài hạn, cân nhắc global variable theo phạm vi đã được phép. Nếu token chỉ cần trong một chuỗi, giữ nó ở phạm vi chuỗi thay vì tạo một giá trị dùng chung đang đổi liên tục.

## 6. Tạo và tham chiếu global variable có chủ đích

Trong Synthetic Settings, global variable có tên, thông tin mô tả và giá trị hoặc nguồn theo loại được hỗ trợ. Có thể chọn **Hide and obfuscate variable value** để che giá trị theo tính năng. Khi dùng trong test, nhập `{{` và chọn biến phù hợp. Xem [Global Variables](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

Quy trình thiết kế cho secret lab:

1. Xác định credential của account nào và được dùng ở endpoint nào.
2. Chọn tên không chứa giá trị bí mật, mô tả owner và consumers.
3. Nhập credential qua nơi quản lý được phép và bật obfuscation trước khi dùng.
4. Giới hạn quyền truy cập biến và quyền chỉnh test liên quan.
5. Dùng tham chiếu trong trường auth/header phù hợp, không copy giá trị vào mỗi step.
6. Kiểm chứng trên ít lượt chạy lab, xem trạng thái auth và assertion đã định nghĩa.

Đây là hướng dẫn thao tác cho người học, không phải các thay đổi đã thực hiện. Khi vận hành, phối hợp với owner của credential và account để không đưa một giá trị chưa được cấp quyền vào luồng thật.

Nếu có nhiều biến tên gần giống nhau, kiểm tra môi trường và mô tả trước khi chọn. Một chuỗi ký tự đúng định dạng nhưng thuộc tenant khác có thể tạo lỗi khó hiểu, thậm chí gọi đúng API bằng danh tính ngoài phạm vi mong muốn.

## 7. Local và extracted values cũng cần được bảo vệ

Một biến chỉ tồn tại trong một test vẫn có thể chứa secret. Access token, session cookie hoặc CSRF token lấy từ response cần được phân loại theo tác dụng và phạm vi của nó.

Datadog hỗ trợ trích response của bước trước vào các bước sau trong multistep; xem [Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/). API model có trường `secure` để obfuscate extracted values; xem [Create an API test](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

Ví dụ logical mapping, không phải payload import vào Datadog:

```text
Nguồn: Response JSON của bước auth lab
Parser: $.access_token
Output: LAB_CATALOG_ACCESS_TOKEN
Mức dữ liệu: Credential ngắn hạn
Che giá trị: Bật theo cấu hình hỗ trợ
Consumers: Các step gọi API catalog trong chuỗi hiện tại
Khi extraction thất bại: Dừng step phụ thuộc, không fallback token cũ
```

Chỉ extract trường cần thiết thay vì toàn bộ auth response. Assertions nên xác nhận token có hình thức cần thiết và request có quyền thành công, không so sánh hoặc in toàn giá trị credential để chứng minh nó đã được trích.

Định danh tài nguyên runtime cần cùng sự chính xác về scope: resource ID của run này không được vô tình lấy từ biến tồn tại lâu hơn hoặc từ một danh sách dùng chung chưa lọc.

## 8. Chèn biến vào đúng trường và đúng đích

Ví dụ request minh họa sau lấy token từ biến, không chứa credential thực:

```http
GET /synthetic/catalog/items/synthetic-item-001 HTTP/1.1
Authorization: Bearer {{ LAB_CATALOG_ACCESS_TOKEN }}
Accept: application/json
```

URL đầy đủ được tạo từ base URL lab đã xác nhận. Client secret chỉ dùng cho cơ chế cấp token cần nó; access token dùng ở resource API theo contract. Không truyền mọi credential có sẵn vào mọi request để thử tìm cách làm test xanh.

Kiểm tra dạng giá trị mà từng trường cần: header Bearer nhận token chứ không nhận toàn JSON response; password là giá trị secret chứ không phải tên biến viết như văn bản; URL/path/form/JSON có cách encode khác nhau.

URL đích và redirect cũng là một phần kiểm soát. Nếu response trả một đường dẫn hoặc host mới, xác minh phạm vi tin cậy trước khi đưa token vào request tiếp. Không gửi auth header tới một endpoint do dữ liệu tùy ý quyết định.

Secret không nên xuất hiện trong query string, tên test, tag, mô tả step hoặc assertion message. Những trường phục vụ tìm kiếm và bàn giao không phải nơi quản lý credential.

Trong lúc điều tra, dùng credential giả và endpoint lab để kiểm tra phép render biến. Không dựng một endpoint bên ngoài để thu secret thật nhằm xem runner đã thay placeholder chưa.

## 9. Ba lớp quyền phải được xét riêng

| Lớp | Điều nó quyết định | Ví dụ câu hỏi |
| --- | --- | --- |
| Quyền trong ứng dụng được test | Account được đọc/ghi tài nguyên nào? | Có chỉ đọc catalog lab không? |
| Quyền quản trị Synthetic trong Datadog | Ai xem/chỉnh test, variable và kết quả? | Ai được đổi consumer của global secret? |
| Quyền của môi trường thực thi | Worker hoặc pipeline được chạy ở đâu, truy cập gì? | Nơi chạy có đường tới auth/API không? |

Credential cấp quyền cho pipeline quản trị Datadog khác với credential ứng dụng mà test dùng để đăng nhập. Không điền thông tin quản trị nền tảng vào header `Authorization` của resource API nếu đó không phải contract của ứng dụng.

Tương tự, credential cấu hình private location phục vụ worker không phải password của tài khoản thử. Giữ nơi lưu, owner và rotation của các nhóm credential này riêng trong inventory.

Tính năng che giá trị của variable không tự giới hạn endpoint mà một người chỉnh test có thể gọi. Người có khả năng thay cách sử dụng credential cần nằm trong phạm vi tin cậy đã được xác định; review thay đổi URL, auth và script theo quy trình của nhóm.

Không trao quyền quản trị ứng dụng cho test chỉ để tránh thiếu scope. Nếu tài khoản thử không làm được hành động cần đo, xác định đúng quyền tối thiểu và dữ liệu lab trước khi bổ sung.

## 10. Tài khoản thử cần đại diện đúng hành trình

Dùng account riêng giúp phân biệt Synthetic traffic, xử lý khóa/hết hạn và thu hồi mà không ảnh hưởng tài khoản cá nhân. Datadog cũng hướng dẫn dùng credential và biến riêng khi browser test cần đăng nhập; xem [Monitor an Application That Requires Authentication](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

Thiết kế account theo mục tiêu:

```text
Account minh họa: synthetic-catalog-lab
Mục đích: Đọc dữ liệu catalog giả từ lab
Quyền ứng dụng: Chỉ các endpoint và fixture cần thiết
Owner: Nhóm catalog
Không gian dữ liệu: Namespace lab dành riêng cho Synthetic
Credential: Có owner cấp, rotation và thu hồi
Trạng thái cần theo dõi: Hết hạn, khóa, thay đổi quyền, hạn mức
```

Đây là bản thiết kế tự dựng, không phải account tồn tại. Tránh dùng tài khoản nhân viên vì nghỉ việc, đổi password hay thay thiết bị xác thực có thể làm toàn bộ test ngừng hoạt động theo một vòng đời ngoài owner dịch vụ.

Một account có quyền cao hơn người dùng mục tiêu có thể bỏ sót lỗi phân quyền thực. Một token máy chỉ bảo vệ hành trình máy; không dùng kết quả đó để kết luận màn hình login và quyền của mọi người dùng đều đạt.

Ngược lại, account có quá ít quyền sẽ tạo failure đúng theo chính sách nhưng không phục vụ câu hỏi mà test được giao. Viết rõ hành động được phép và expected status để phân biệt lỗi cấp quyền test với hồi quy ứng dụng.

## 11. Nhiều location không nên tranh cùng trạng thái

Một account dùng chung có thể chịu quota, giới hạn phiên hoặc bị logout từ run khác tùy hệ thống. Một giỏ hàng fixture dùng chung có thể bị location thứ hai sửa hoặc xóa khi location thứ nhất đang đọc.

Cân nhắc tách theo những ranh giới cần thiết:

- Credential hoặc account theo môi trường và nhóm hành trình.
- Fixture theo tenant/namespace thử đã được phép.
- Resource động theo run key và ID phát sinh trong run.
- Cleanup theo đúng ID và nhãn sở hữu của lượt thử.

Không nhất thiết một account cho mọi test hoặc một account cho mọi location; chọn dựa vào trạng thái, hạn mức và mô hình phiên của ứng dụng. Ghi lý do chọn để có thể điều chỉnh khi số lượt chạy tăng.

Đối với dữ liệu ghi, có cơ chế thu hồi dự phòng khi test bị ngắt. Chỉ pause test không xóa resource còn lại. Chỉ đổi secret cũng không sửa fixture đang bị trộn giữa các run.

Khi kiểm tra va chạm trong lab, dùng ít lượt chạy và dữ liệu giả; đối chiếu resource ID và run key. Không phát tải lên account dùng chung để đoán giới hạn khóa tài khoản.

## 12. MFA và passkeys là loại dữ liệu xác thực riêng

OTP hiển thị ngắn hạn khác với secret seed dùng để sinh OTP. Không lưu một mã OTP tĩnh rồi mong nó dùng được cho các lượt chạy về sau.

Datadog hỗ trợ biến MFA cho TOTP trong browser tests; tài liệu hiện hành nêu thuật toán SHA-1 và cấu hình secret/QR phù hợp. Xem [TOTP for MFA in Browser Tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-totp/). Seed và QR của account thử phải được bảo vệ như credential dài hạn.

Passkeys được quản lý qua Virtual Authenticator global variable, với phạm vi browser được hỗ trợ. Tài liệu hiện hành nêu Chrome và Edge. Xem [Use Passkeys in Browser Tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-passkeys/).

Các khả năng này không có nghĩa mọi phương thức SSO, push MFA hoặc chính sách thiết bị đều được mô phỏng tự động. Chọn phương pháp test được chủ sở hữu danh tính chấp thuận và có hỗ trợ phù hợp.

Không vô hiệu hóa MFA của tài khoản người dùng thật để thuận tiện ghi test. Nếu mục tiêu chỉ là API machine-to-machine, dùng danh tính máy phù hợp và ghi giới hạn; nếu mục tiêu là login MFA, thiết kế browser journey tương ứng bằng account thử.

## 13. Kết quả và artifacts là một đường dữ liệu khác

Obfuscation bảo vệ bề mặt được tính năng hỗ trợ; không coi nó là quy tắc xóa mọi dữ liệu nhạy cảm trong ứng dụng. Một response có thể chứa PII, một màn hình có thể hiện thông tin khách hàng và một assertion có thể đưa cả object vào message lỗi.

HTTP test có tùy chọn **Do not save response body**, đồng thời ảnh hưởng nội dung lỗi assertion JavaScript theo tài liệu. Xem [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/). Chọn assertion đủ mạnh nhưng tránh lưu toàn response chỉ để biết một trường bắt buộc có đúng hay không.

Browser test có lựa chọn không chụp screenshots và tùy chọn capture HTTP payloads. Khi bật capture, tài liệu nêu chỉ các biến được đánh dấu secret được redacted; dữ liệu nhạy cảm khác có thể xuất hiện trong kết quả hoặc HAR export. Xem [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Tắt screenshot không đồng nghĩa đã tắt network payload, URL, assertion message hoặc mọi dữ liệu khác. Kiểm tra các nguồn dữ liệu độc lập theo loại test và khả năng hỗ trợ của bước.

Dùng dữ liệu giả ngay trong ứng dụng giúp giảm gánh nặng xử lý kết quả. Nếu lab cần màn hình đăng nhập, tránh dùng account có hộp thư, đơn hàng hoặc thông tin thanh toán của người thật.

Khi cần chia sẻ lỗi, ưu tiên link kết quả theo quyền truy cập và các trường đã giảm nhạy cảm. Không mặc định file HAR hay ảnh chụp kết quả có thể gửi ra kênh công khai chỉ vì secret variable được bật obfuscation.

## 14. Quyền variable và quyền test cần cùng phù hợp

Global variable có granular access control; tài liệu phân biệt quyền Viewer và Editor, trong đó Viewer không chỉ là quyền nhìn tên biến. Việc hạn chế variable cũng không xóa tên nó khỏi test đã tham chiếu. Xem [Global Variable access control](https://docs.datadoghq.com/synthetics/platform/settings/#restrict-access).

Đối chiếu quyền của người hoặc vai trò thực sự thực hiện các việc sau:

| Hoạt động | Câu hỏi cần trả lời |
| --- | --- |
| Tạo/sửa credential variable | Ai được thay giá trị và metadata? |
| Dùng variable trong test | Ai được thêm nó vào consumer mới? |
| Sửa request hoặc script | Ai có thể thay đích sử dụng credential? |
| Xem kết quả/artifacts | Ai thấy response, screenshot hoặc HAR? |
| Trigger run và chỉnh lịch | Ai có thể tăng số lần credential được dùng? |
| Quản trị account ứng dụng | Ai đổi scope, khóa hoặc thu hồi credential? |

Đây là các câu hỏi thiết kế quyền, không phải khẳng định Datadog có một vai trò tùy chỉnh tách riêng hoàn toàn từng hàng. Kiểm tra khả năng thực của RBAC và granular access control đang dùng trước khi hứa một mô hình “chỉ dùng secret, không có quyền khác”.

Obfuscation và access control giải quyết hai việc khác nhau. Không cấp quyền rộng chỉ vì giá trị nhìn có dấu che; cũng không bỏ obfuscation chỉ vì số người xem kết quả ít.

Kiểm chứng quyền bằng tài khoản/role lab được chuẩn bị, không bằng cách xem một secret thật từ tài khoản không được phép. Khi thiếu quyền, điều chỉnh qua owner và quy trình quản lý quyền hiện có.

## 15. Xoay vòng credential theo một thay đổi có thể kiểm chứng

Xoay vòng có hai phía: hệ thống cấp/kiểm tra credential và các consumer dùng nó. Chỉ sửa variable ở Datadog không tạo credential mới trong ứng dụng; chỉ đổi password ở ứng dụng sẽ làm consumer còn dùng giá trị cũ fail.

Một quy trình thiết kế cho lab:

1. **Lập dependency.** Xác định account, variable, test, location và pipeline còn dùng credential hiện tại.
2. **Cấp bản thay thế.** Owner ứng dụng tạo credential mới với cùng phạm vi cần thiết. Nếu hỗ trợ hai credential đồng thời, xác định rõ cửa sổ chuyển tiếp.
3. **Cập nhật nơi lưu và consumer có kiểm soát.** Giữ obfuscation cùng quyền phù hợp, ghi version quản lý thay vì ghi secret vào ticket.
4. **Kiểm chứng run mới.** Xác nhận auth và assertions nghiệp vụ đạt từ những location/consumer quan trọng, không chỉ thấy thao tác Save thành công.
5. **Thu hồi bản cũ.** Thực hiện ở hệ thống có thẩm quyền sau khi đáp ứng điều kiện chuyển tiếp; kiểm tra consumer bị bỏ sót.
6. **Đóng thay đổi.** Cập nhật inventory, thời điểm kiểm chứng, owner và lần rotation tiếp theo theo chính sách.

Đây là quy trình đề xuất, không phải cam kết chuyển đổi nguyên tử của Datadog. Worker, test đang chạy, token đã cấp và độ trễ cập nhật có thể tạo giai đoạn hai phiên bản cùng tồn tại. Dùng run bắt đầu sau thay đổi và bằng chứng của ứng dụng để xác nhận consumer đã dùng bản mới.

Nếu hệ thống chỉ cho một password hoạt động, owner cần chuẩn bị thứ tự cập nhật và ảnh hưởng ngắn hạn. Không giả định có dual-secret overlap khi nhà cung cấp không hỗ trợ.

Kế hoạch thu hồi không được bỏ qua credential cũ vì test đã xanh. Cũng không quay lại credential bị lộ chỉ để khôi phục trạng thái xanh; chọn phương án thay thế trong phạm vi được owner cho phép.

## 16. Token ngắn hạn và biến lấy từ test cần theo dõi độ mới

Datadog cho phép tạo global variable từ kết quả test; giá trị được cập nhật khi test nguồn chạy. Xem [Create From Test trong Synthetic Settings](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

Nếu dùng cách này cho access token, toàn bộ consumer phụ thuộc vào lịch, khả năng auth và kết quả cập nhật của test nguồn. Đây là dependency vận hành, không chỉ một phép tránh copy/paste.

Cần xác định:

- Token được cấp cho danh tính, audience và scope nào.
- Thời hạn token và khoảng thời gian consumer được phép sử dụng.
- Khi test nguồn fail hoặc chưa chạy, consumer sẽ thấy trạng thái gì theo hành vi đã kiểm chứng.
- Khi nhiều location/test nguồn cùng cập nhật, điều kiện nào giữ token nhất quán với session cần dùng.
- Owner phát hiện và xử lý việc dữ liệu nguồn cũ hoặc thiếu ra sao.

Không giả định một lần extraction fail luôn xóa giá trị cũ hoặc luôn giữ giá trị cũ; kiểm tra hành vi trong lab và thiết kế consumer không dựa vào token dự phòng thiếu kiểm chứng.

Với chuỗi cần token riêng cho một run, lấy và dùng ngay trong cùng chuỗi thường làm quan hệ rõ hơn. Việc đó vẫn tạo lưu lượng tới auth server; cân nhắc quota, lịch và nhu cầu độ phủ.

Đối với session cookie hoặc CSRF token gắn phiên, một token mới không tự đi cùng mọi trạng thái liên quan. Trộn token của lượt A với cookie của lượt B có thể thất bại dù từng giá trị riêng vẫn hợp lệ trong ngữ cảnh của nó.

## 17. Đồng bộ secret và quản lý cấu hình bằng code

Nếu tổ chức đã có secret manager và workflow đồng bộ, xác định đâu là nguồn chuẩn, ai được đồng bộ và bản nào đang được consumer dùng. Không mặc định mọi secret manager được Datadog Synthetic hỗ trợ trực tiếp hoặc dùng chung một cơ chế tích hợp.

Một workflow tùy tổ chức có thể cấp credential ngắn hạn hoặc cập nhật variable thông qua API được phép. Nó cần quyền quản trị riêng, handling lỗi, metadata version và khả năng kiểm chứng, đồng thời không in payload chứa secret vào log pipeline.

Tách cấu hình có thể review như URL, tên variable, assertions và lịch khỏi giá trị credential khi có thể. Trong PR, reviewer cần hiểu quyền và nơi sử dụng, không cần thấy secret thực.

Nếu quản lý bằng Terraform, đánh dấu `sensitive` chủ yếu che hiển thị và không tự loại giá trị khỏi state/plan. Khả năng ephemeral hoặc write-only còn tùy Terraform và provider/resource hỗ trợ. Xem [Manage Sensitive Data của HashiCorp](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Do đó, bảo vệ cả state, plan, artifact CI, log và credential của pipeline. Không coi một giá trị bị che trong output CLI là bằng chứng không có secret trong các artifact khác.

Bài học không cung cấp script đồng bộ để chạy vào tổ chức thật. Trước khi tự động hóa, owner cần xác định consumer, quyền cập nhật và cách thu hồi của đúng credential đã được giao.

## 18. Chẩn đoán lỗi mà không tiết lộ giá trị

| Triệu chứng | Kiểm tra trước | Bằng chứng không cần secret |
| --- | --- | --- |
| Variable không được chọn hoặc tham chiếu không resolve | Tên, phạm vi, quyền và nguồn cấu hình | Tên biến, loại, môi trường, lỗi của runner |
| Auth fail sau rotation | Consumer còn dùng version cũ hoặc sai phương thức auth | Thời gian run, version quản lý và event ứng dụng |
| 401/403 chỉ ở một nhóm test | Account, scope, audience và endpoint của nhóm đó | Contract quyền, status và error code đã giảm nhạy cảm |
| Test nguồn auth fail nhưng consumer còn xanh | Có token cũ/fallback hoặc consumer không đo auth mới | Dependency và thời điểm cập nhật theo thiết kế |
| Account bị khóa | Quota, retry, số location và policy ứng dụng | Lịch sử auth và số attempt theo account thử |
| Chỉ private location fail | DNS, route, trust, worker/config thay vì chỉ secret | Location, worker version và lỗi kết nối |
| Browser login fail còn API đạt | Hai hành trình có cơ chế auth khác nhau | Step đầu tiên fail và expected behavior của UI |
| Resource không thuộc run hiện tại | ID/fixture bị chia sẻ hoặc extraction sai | Run key và resource ID đã được phép lưu |

Với auth error, đọc status và contract của chính hệ thống. Không đổi expected thành chấp nhận 401, không cấp quyền admin và không tắt TLS validation chỉ để loại bỏ một failure đang cần hiểu.

Có thể xác nhận credential được sử dụng bằng kết quả auth, danh tính thử được backend ghi nhận, metadata version và một hành động hẹp. Không cần đưa password/token vào assertion để đối chiếu nguyên chuỗi.

Khi cần tái hiện lỗi format hoặc interpolation, thay bằng giá trị giả trong bản test lab riêng. Nếu dummy string chứa dấu nháy hoặc ký tự đặc biệt làm request hỏng, sửa cách serialize/encode trong phạm vi cấu hình hỗ trợ; không ghi secret thật vào log để tìm ký tự gây lỗi.

## 19. Khi nghi secret đã xuất hiện trong kết quả

Phân biệt một placeholder giả, tên biến và credential thật còn hiệu lực. Nếu có credential thật, xử lý theo quy trình sự cố credential của tổ chức và owner có thẩm quyền; không phát tán thêm giá trị trong quá trình báo cáo.

Các việc cần điều phối gồm:

1. Khoanh test, variable, account, thời điểm và bề mặt có thể chứa dữ liệu.
2. Giảm việc sinh thêm kết quả nhạy cảm bằng thay đổi hoặc pause đúng consumer liên quan theo quyền quản lý.
3. Thu hồi/xoay vòng credential ở hệ thống cấp quyền, xác định tác động lên các consumer.
4. Xử lý quyền truy cập và artifact đã lưu/chia sẻ theo khả năng sản phẩm và chính sách dữ liệu.
5. Sửa đường đưa dữ liệu vào URL, message, response hoặc capture trước khi chạy lại.
6. Kiểm chứng bằng dữ liệu lab và ghi bằng chứng đã giảm nhạy cảm.

Xóa một giá trị khỏi trường hiện tại không chứng minh nó đã biến mất khỏi lịch sử, export, artifact CI hoặc hệ thống nhận thông báo. Đối chiếu phạm vi lưu và chia sẻ thực tế; không hứa việc sửa cấu hình sẽ xóa toàn bộ bản sao cũ.

Đồng thời, credential bị nghi lộ không phải lý do cần xem lại thêm secret của những hệ thống không liên quan. Khoanh đúng account và consumers để xử lý có kiểm soát.

## 20. Theo dõi vận hành bằng metadata và chỉ số phù hợp

Inventory và tín hiệu vận hành nên giúp trả lời: credential nào sắp hết hạn, test nào phụ thuộc, ai chịu trách nhiệm, rotation gần nhất đã kiểm chứng ở đâu và account nào đang bị khóa hoặc chạm quota.

Ví dụ metadata không chứa giá trị credential:

```text
Account reference: synthetic-catalog-lab
Owner: catalog
Credential version quản lý: catalog-lab-v2
Consumers: Nhóm test API catalog lab
Last validated run: Liên kết nội bộ theo quyền truy cập
Rotation state: Đã kiểm chứng consumer mới / đang chuyển tiếp / cần xử lý
Expiry window: Theo lịch credential của ứng dụng
```

Không dùng một phần secret làm “version dễ nhớ”. Tránh đưa token, username nhạy cảm hoặc ID từng run vào tag metrics có vòng đời dài. Dùng dimension ổn định như env, service, nhóm test và loại auth khi chúng cần cho phân tích.

Một test đăng nhập định kỳ có thể tạo lưu lượng đáng kể khi nhân với nhiều location, browser, device và retry. Dùng chung variable không làm giảm số lần auth; token được lấy ở đâu và tần suất chạy mới quyết định số request.

Theo dõi số attempt, lỗi auth và quota cùng trạng thái ứng dụng để phân biệt sự cố từ thiết kế test với sự cố mà người dùng cũng chịu. Bổ sung owner cho fixture và credential thay vì chỉ owner của monitor.

Khi retire một test, kiểm tra nó có còn là nguồn cập nhật variable cho consumer khác không. Sau đó thu hồi account/credential không còn dùng và xử lý dữ liệu thử tồn dư theo dependency thực; không xóa mù một global variable đang phục vụ nhiều nhóm.

## 21. Thực hành lab bằng giá trị giả

Bài thực hành để học viên tự làm trên lab đã được phép, không phải các thay đổi đã thực hiện trong bài. Không dùng credential của tài khoản cá nhân hoặc khách hàng.

1. **Lập danh mục nhỏ.** Chọn một base URL lab, một fixture giả và một variable mô phỏng secret có giá trị `NOT_A_REAL_SECRET`. Ghi owner, phạm vi và consumers.
2. **Tách local/global.** Đặt cấu hình dùng chung vào phạm vi phù hợp, giữ dữ liệu chỉ dành cho một test ở local. Không tạo token global thay đổi cho mỗi run nếu chuỗi không cần chia sẻ nó.
3. **Bật obfuscation theo hỗ trợ.** Tham chiếu dummy variable vào trường của endpoint lab được chuẩn bị để kiểm tra hình thức. Xác nhận cách hiển thị mà không dùng secret thật.
4. **Kiểm chứng extraction.** Cho endpoint lab trả một token giả, extract đúng trường vào output được bảo vệ. Khi nguồn không có dữ liệu, xác nhận step phụ thuộc không fallback giá trị cũ.
5. **Kiểm tra dữ liệu kết quả.** Xem riêng URL, assertion message, response, screenshot và payload capture phù hợp với loại test. Dùng marker giả để nhận ra bề mặt có thể chứa dữ liệu; không bật capture trên ứng dụng thật chỉ để học.
6. **Mô phỏng rotation.** Đổi giữa hai version dummy trong consumer lab, chạy ít lượt và ghi run bắt đầu sau thay đổi. Xác định nơi có thẩm quyền thu hồi nếu đây là credential thật.
7. **Kiểm tra quyền bằng role lab.** Đối chiếu quyền variable, test và kết quả theo cấu hình được owner chuẩn bị. Ghi điều được phép và không được phép thay vì giả định tên role.
8. **Thu hồi phép thử.** Pause consumer không giữ lại, gỡ dummy data và cập nhật inventory. Không xóa variable dùng chung khi chưa kiểm tra dependency.

Nếu thực hành account đăng nhập thật trong lab, dùng account dành riêng với fixture giả và quyền hẹp được cấp trước. Phần TOTP/passkey chỉ thực hiện khi lab có phương thức được hỗ trợ và owner danh tính đã chuẩn bị; không nhập QR hoặc recovery code cá nhân.

Bằng chứng đạt gồm phân loại đúng dữ liệu, chọn phạm vi biến hợp lý, hiển thị được bảo vệ ở các bề mặt đã kiểm tra và diễn giải đúng vòng đời rotation/thu hồi. Ghi rõ phần mới thiết kế và phần đã được chạy thực tế.

## 22. Mẫu bàn giao variable và account thử

```text
Mục đích:
  Service/env và hành trình được bảo vệ:
  Test hoặc nhóm consumers:

Danh tính:
  Account reference và owner ứng dụng:
  Quyền, tenant/namespace và dữ liệu giả được phép:
  Giới hạn phiên, quota, MFA hoặc phương thức auth:

Variable:
  Tên, loại, local/global/extracted và nguồn:
  Mức dữ liệu, obfuscation và quyền truy cập:
  Origin/trường request được phép sử dụng:
  Output runtime, TTL và hành vi khi nguồn thiếu:

Vòng đời:
  Nguồn chuẩn và owner credential:
  Credential version quản lý, không có giá trị secret:
  Rotation, bằng chứng run mới và thu hồi bản cũ:
  Dependency khi pause, đổi hoặc retire test:

Dữ liệu kết quả:
  Response, screenshot, payload và artifact cần hạn chế:
  Bề mặt đã kiểm chứng bằng dummy marker:
  Quyền xem, export và chia sẻ kết quả:

Vận hành:
  Lỗi auth cần theo dõi và hướng điều tra:
  Owner xử lý khóa account, hết hạn và tồn dư fixture:
  Phần đã thực hành và phần còn cần xác minh:
```

Quản lý tốt biến và tài khoản giúp test giữ đúng danh tính, dữ liệu và mục tiêu quan sát qua các lần thay đổi. Người vận hành có thể sửa dependency hoặc xác minh rotation bằng metadata và kết quả có ý nghĩa, đồng thời giữ credential trong phạm vi sử dụng đã xác định. Khi mở rộng bộ test, xem lại vòng đời account, quyền và dữ liệu kết quả cùng với lịch chạy và độ phủ.
