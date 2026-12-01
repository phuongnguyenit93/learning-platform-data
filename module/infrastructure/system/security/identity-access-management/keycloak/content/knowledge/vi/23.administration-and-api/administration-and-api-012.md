# Tài khoản quản trị khẩn cấp và quy trình khôi phục

## 1. Mục đích của một đường quản trị khẩn cấp

Một thay đổi authentication flow, lỗi identity provider hoặc sự cố với thiết bị MFA có thể làm quản trị viên không đăng nhập được vào Keycloak. Nếu mọi danh tính quản trị cùng phụ thuộc một hệ thống đang lỗi, nhóm vận hành có thể mất cả khả năng sửa cấu hình.

Tài khoản quản trị khẩn cấp, thường gọi là break-glass account, là một phần của kế hoạch duy trì quyền kiểm soát khi đường quản trị thông thường không còn dùng được. Nó không phải tài khoản chia sẻ để làm công việc hằng ngày.

Một kế hoạch đầy đủ cần có:

- Danh tính hoặc phương thức khôi phục phù hợp với phạm vi sự cố.
- Thông tin xác thực được bảo vệ và có thể lấy khi các phụ thuộc chính bị lỗi.
- Quy trình kiểm tra, sử dụng, ghi nhận và kết thúc quyền khẩn cấp.
- Cơ chế khôi phục được hỗ trợ bởi phiên bản Keycloak thực tế.
- Diễn tập để chứng minh đường khôi phục còn hoạt động.

Có một mật khẩu trong két không đủ nếu tài khoản đó vẫn bị chuyển hướng bắt buộc tới chính IdP đang ngừng hoạt động.

## 2. Phân loại sự cố trước khi dùng quyền rộng

Không phải mọi lỗi đăng nhập đều là mất quyền quản trị toàn hệ thống.

| Tình huống | Phạm vi cần xem xét |
| --- | --- |
| Một quản trị viên mất yếu tố MFA | Khôi phục danh tính đó bằng một admin còn hoạt động theo chính sách |
| Một realm cấu hình flow sai | Quản trị realm hoặc danh tính có quyền trên realm đó |
| IdP doanh nghiệp lỗi | Đường quản trị không phụ thuộc IdP đó |
| Mọi admin mất role hoặc không thể đăng nhập | Quy trình break-glass hoặc khôi phục ngoài đường thông thường |
| Keycloak không kết nối được cơ sở dữ liệu | Khôi phục hạ tầng; một tài khoản khác chưa chắc giúp được |
| TLS, hostname hoặc proxy sai | Sửa đường truy cập và cấu hình liên quan |
| Nghi ngờ tài khoản quản trị bị chiếm | Quy trình ứng phó sự cố, thu hồi và bảo toàn bằng chứng |

Phải xác định đang có lỗi khả dụng, lỗi cấu hình hay dấu hiệu bị xâm nhập. Nếu admin bị chiếm, việc khôi phục đăng nhập chưa đủ; cần kiểm tra những thay đổi attacker có thể đã thực hiện.

Ưu tiên phạm vi quyền nhỏ nhất đủ giải quyết vấn đề. Một tài khoản khẩn cấp toàn hệ thống không nên được dùng để xử lý một yêu cầu hỗ trợ tài khoản thông thường.

## 3. Tài khoản khẩn cấp phải độc lập với phụ thuộc đang được bảo vệ

Ví dụ, admin vận hành thường đăng nhập qua IdP công ty. Đường dự phòng có thể dùng một danh tính cục bộ được quản lý riêng, với cơ chế xác thực độc lập phù hợp.

Cần xét cả chuỗi phụ thuộc:

```mermaid
flowchart TD
    OP[Người trực sự cố] --> VAULT[Truy cập thông tin khôi phục]
    OP --> NET[Đường mạng quản trị]
    VAULT --> AUTH[Danh tính khẩn cấp]
    NET --> KC[Keycloak]
    AUTH --> KC
    KC --> DB[Cơ sở dữ liệu và cấu hình khả dụng]
```

Nếu kho secret cũng yêu cầu đăng nhập qua cùng IdP đang lỗi, danh tính cục bộ chưa tạo được một đường độc lập thực sự. Tương tự, nếu mọi truy cập mạng quản trị phụ thuộc một dịch vụ vừa ngừng hoạt động, tài khoản vẫn có thể không sử dụng được.

Tuy nhiên, độc lập không có nghĩa bỏ mọi bảo vệ. Cần bảo vệ thông tin xác thực, quyền truy cập mạng và bằng chứng sử dụng theo mức rủi ro.

Một local user cũng không tự bỏ qua authentication flow. Phải kiểm tra đường đăng nhập thực tế có cho phép danh tính đó xác thực khi IdP hoặc một bước chung không hoạt động hay không.

## 4. Chọn mô hình danh tính khẩn cấp

### Danh tính dự phòng đã được chuẩn bị

Danh tính tồn tại trước sự cố với quyền được cấp theo thiết kế. Ưu điểm là có thể sử dụng nhanh; đánh đổi là tồn tại một quyền đặc biệt phải được bảo vệ liên tục.

Cần có thông tin về chủ sở hữu, phạm vi, cơ chế xác thực, nơi giữ credential, cảnh báo sử dụng và thời điểm kiểm thử gần nhất.

### Danh tính tạm thời tạo bằng cơ chế khôi phục được hỗ trợ

Một số tình huống cần tạo hoặc cấp lại danh tính quản trị qua đường vận hành ngoài luồng đăng nhập thông thường. Cách này giảm một số quyền thường trực nhưng phụ thuộc khả năng truy cập hạ tầng và quy trình của phiên bản.

Không mặc định mọi phiên bản hỗ trợ cùng lệnh, option hoặc điều kiện vận hành. Quy trình phải được chuẩn bị và diễn tập trước.

### Danh tính máy cho API khẩn cấp

Một service account có thể phục vụ một tập thao tác khôi phục qua Admin REST API, nếu được thiết kế như vậy. Nó có mô hình bảo vệ secret hoặc khóa riêng và không tự thay thế được tài khoản người dùng đăng nhập Admin Console.

Không tạo một service account toàn quyền rồi để secret trong mọi pipeline như một giải pháp dự phòng tiện lợi. Một secret máy bị lộ có thể bị sử dụng mà không có luồng tương tác của người quản trị.

Không nhất thiết cần triển khai cả ba mô hình. Chọn theo rủi ro, thời gian khôi phục mục tiêu và những phụ thuộc thật của môi trường.

## 5. Phạm vi master, realm và hạ tầng

Một tài khoản có quyền quản trị trong một realm thường không tự có quyền sửa realm khác hoặc khôi phục cấu hình toàn hệ thống.

Tài khoản tại master chỉ có quyền theo role và cơ chế được cấp. Nó không trở thành admin toàn hệ thống chỉ vì nằm trong master; ngược lại, role rộng tại đây có thể có tác động trên nhiều realm.

Cần phân biệt:

| Năng lực | Dùng để làm gì? |
| --- | --- |
| Quyền quản trị realm | Sửa tài nguyên IAM trong realm được giao |
| Quyền quản trị đa realm hoặc toàn hệ thống Keycloak | Thực hiện những thao tác được cấp trên tập realm tương ứng |
| Quyền hạ tầng | Dừng dịch vụ, xem cấu hình triển khai, xử lý cơ sở dữ liệu, chạy công cụ khôi phục phù hợp |

Một tài khoản Keycloak không sửa được mọi lỗi hạ tầng. Người có quyền hạ tầng cũng phải dùng quy trình được hỗ trợ, không tự ý thay dữ liệu nhạy cảm trong cơ sở dữ liệu để giả lập quyền quản trị.

Kế hoạch cần nói rõ ai có từng năng lực, không gom tất cả thành một dòng “liên hệ admin”.

## 6. Bảo vệ thông tin xác thực và khả năng truy cập

Những kiểm soát cần xem xét gồm:

- Credential mạnh và không dùng lại cho tài khoản thường.
- MFA hoặc cơ chế xác thực độc lập đáp ứng chính sách.
- Cách giữ yếu tố dự phòng khi thiết bị chính mất hoặc không truy cập được.
- Kho lưu và quy trình truy xuất có thể hoạt động trong tình huống dự kiến.
- Quyền truy cập giới hạn cho những người có trách nhiệm.
- Cảnh báo khi lấy credential, đăng nhập hoặc thay đổi quyền của danh tính khẩn cấp.
- Rà soát định kỳ người được phép sử dụng.

Nếu dùng khóa phần cứng hoặc yếu tố cần hiện diện vật lý, kế hoạch phải tính tới vị trí, ca trực và khả năng tiếp cận. Nếu dùng kho bí mật, kiểm tra các phụ thuộc xác thực và đường khôi phục của chính kho đó.

Không cất mật khẩu, khóa, recovery code và mọi hướng dẫn truy cập ở một nơi mà một sự cố duy nhất có thể làm mất toàn bộ. Cách phân tách cần phù hợp yêu cầu vận hành, không tạo một quy trình phức tạp tới mức không thể sử dụng đúng thời gian mục tiêu.

Quy tắc sử dụng và cơ chế ghi nhận nên được thống nhất trước sự cố. Quyền khẩn cấp không phải một lý do để bỏ audit hoặc tự mở rộng phạm vi ngoài mục tiêu khôi phục.

## 7. Runbook phải đủ cụ thể nhưng không chứa secret

Một runbook có thể có cấu trúc:

```yaml
purpose: khôi phục đường quản trị Keycloak
environment: production
scope: các realm và thành phần được giao
owners:
  incidentLead: vai trò trực sự cố
  executor: vai trò vận hành được phép
references:
  deploymentVersion: nguồn thông tin phiên bản
  recoveryIdentity: định danh trong registry, không ghi mật khẩu
  credentialLocation: tham chiếu kho hoặc quy trình
  trustedAdminEndpoint: địa chỉ quản trị đã kiểm chứng
checks:
  - xác định lỗi và phạm vi
  - xác nhận đường truy cập cùng phụ thuộc
  - dùng cơ chế khôi phục phù hợp phiên bản
  - thay đổi tối thiểu
  - kiểm chứng và kết thúc quyền tạm
```

Đây là mẫu tài liệu quy trình, không phải cấu hình thực thi của Keycloak.

Runbook cần ghi thêm những điều kiện phải dừng: không xác định đúng môi trường, không có bản sao lưu cần thiết, phiên bản không khớp hướng dẫn hoặc nghi ngờ trạng thái hệ thống đã bị thay đổi ngoài dự kiến.

Địa chỉ đăng nhập, phạm vi realm và định danh khẩn cấp có thể được ghi rõ trong tài liệu được bảo vệ. Secret thật phải nằm trong kênh lưu phù hợp, không trong bản runbook được chia sẻ rộng.

## 8. Quy trình dùng tài khoản khẩn cấp đã chuẩn bị

### Bước 1: ghi nhận và xác định mục tiêu

Ghi nhận sự cố, người thực hiện, môi trường và những thay đổi tối thiểu cần làm. Thu thập bằng chứng lỗi phù hợp trước khi sửa để tránh mất khả năng điều tra.

### Bước 2: kiểm tra đường độc lập

Xác nhận Keycloak và cơ sở dữ liệu đủ khả dụng cho đăng nhập; kiểm tra endpoint tin cậy và đường mạng quản trị. Không nhập credential vào một hostname vừa được gửi từ nguồn chưa xác minh.

### Bước 3: lấy credential và đăng nhập

Sử dụng đúng cơ chế đã diễn tập. Nếu local account vẫn bị đưa vào IdP lỗi hoặc một bước không dùng được, không thử các hint tùy ý với kỳ vọng chúng chắc chắn bỏ qua policy. Chuyển sang đường khôi phục được chuẩn bị cho tình huống đó.

### Bước 4: sửa đúng phần bị lỗi

Ví dụ, phục hồi một cấu hình flow hoặc IdP đã biết là an toàn, cấp lại role cho danh tính hợp lệ hoặc xử lý yếu tố xác thực của một tài khoản cụ thể theo chính sách.

Không tắt MFA toàn realm để xử lý việc một người mất thiết bị. Không mở đăng nhập hoặc đăng ký rộng hơn nhu cầu chỉ để tạm truy cập được.

### Bước 5: kiểm chứng đường quản trị thông thường

Dùng một danh tính vận hành bình thường để xác nhận đường chính đã hoạt động. Không coi việc tài khoản khẩn cấp đăng nhập được là bằng chứng sự cố đã giải quyết.

### Bước 6: kết thúc quyền khẩn cấp

Thoát phiên, xử lý credential và quyền tạm, xác nhận audit, rồi hoàn tất các bước sau sự cố.

## 9. Khi không còn danh tính quản trị sử dụng được

Nếu mọi danh tính quản trị đều không dùng được, cần cơ chế khôi phục chính thức của phiên bản và quyền vận hành ngoài đường đăng nhập đó.

Các phiên bản có thể cung cấp công cụ bootstrap hoặc tạo danh tính quản trị tạm với điều kiện riêng. Một tên lệnh như `bootstrap-admin` chỉ nên được dùng theo đúng tài liệu và trợ giúp của bản đang triển khai; không sao chép lệnh cùng biến môi trường từ một thế hệ khác.

Trước khi thực hiện, cần xác định:

1. Bản phân phối và phiên bản khớp với cơ sở dữ liệu.
2. Cấu hình kết nối tới đúng hệ thống và đúng database.
3. Điều kiện dừng các instance hoặc yêu cầu độc quyền theo cơ chế khôi phục.
4. Bản sao lưu và khả năng khôi phục phù hợp trước thao tác.
5. Cách cung cấp credential không lộ qua command line, log hoặc artifact ngoài chính sách.
6. Cách khởi động lại và kiểm chứng danh tính tạm.
7. Cách gỡ quyền hoặc xóa danh tính tạm sau khi hoàn tất.

Trong cluster, nếu quy trình yêu cầu các instance ngừng hoạt động, dừng một node chưa đủ khi những node khác vẫn truy cập cùng cơ sở dữ liệu. Phải thực hiện đúng phạm vi điều phối.

Không mặc định các biến bootstrap dùng lúc cài đặt đầu tiên sẽ reset một tài khoản hiện có khi chạy lại với database đã có master realm. Hành vi phụ thuộc cơ chế và phiên bản.

Không trực tiếp sửa hash mật khẩu, credential JSON hoặc bảng role trong database như một cách khôi phục tùy biến. Những thay đổi đó có thể bỏ qua các bất biến, cache và cơ chế bảo mật mà công cụ được hỗ trợ xử lý.

## 10. Khôi phục từ backup là lựa chọn có phạm vi khác

Khôi phục database hoặc cấu hình từ bản sao có thể cần thiết trong một số sự cố, nhưng không tương đương đặt lại mật khẩu admin.

Trước khi restore cần biết:

| Nội dung | Câu hỏi |
| --- | --- |
| Phạm vi | Chỉ một cấu hình, một realm hay toàn bộ dữ liệu dùng chung? |
| Tính tương thích | Bản Keycloak và schema database có khớp không? |
| Mất dữ liệu | Những thay đổi sau thời điểm backup nào bị mất? |
| Secret và khóa | Có cần khôi phục hoặc luân chuyển những gì? |
| Tích hợp | Client, issuer và liên kết danh tính còn nhất quán không? |
| Token và phiên | Những token đã cấp trước hoặc sau backup được xử lý thế nào? |

Một realm export không tự là bản sao lưu đầy đủ của mọi trạng thái hệ thống. Cũng không được suy rằng restore database sẽ tự vô hiệu hóa tất cả access token đã phát hành: API tự xác minh JWT có thể vẫn chấp nhận token theo khóa và thời hạn nó tin cậy.

Nếu sự cố liên quan xâm nhập, phục hồi một snapshot không thay thế việc tìm persistence, đổi credential bị lộ và đánh giá những token hoặc quyền attacker đã tạo.

Không đổi phiên bản server hoặc quay lại schema một cách tùy ý. Kế hoạch khôi phục phải được kiểm chứng theo đường nâng cấp và backup thực tế.

## 11. Kiểm chứng sau khôi phục

Cần xác nhận cả quyền quản trị lẫn hành vi người dùng:

- Danh tính vận hành thông thường đăng nhập được.
- Realm đích và quyền được cấp đúng phạm vi.
- Những cấu hình vừa phục hồi khớp trạng thái mong muốn.
- Luồng đăng nhập người dùng, MFA hoặc IdP liên quan hoạt động theo chính sách.
- Client quan trọng nhận token với issuer, audience và thời hạn đúng.
- API vẫn từ chối token hoặc hành động ngoài quyền.
- Không có đường mở tạm như redirect URI rộng, role thừa hoặc flow yếu bị bỏ lại.
- Các node sử dụng cấu hình và dữ liệu nhất quán theo thiết kế.

Nếu đã đổi khóa, secret, role hoặc session policy, kiểm tra hành vi của cả dữ liệu mới lẫn những token hoặc cache đã tồn tại theo mục tiêu sự cố.

Không thử thao tác xóa realm hoặc xóa tài khoản thật để chứng minh quyền. Dùng kiểm tra không phá hủy và dữ liệu thử nghiệm phù hợp.

## 12. Thu hồi sau sử dụng và giữ sẵn sàng cho lần sau

Cách kết thúc phụ thuộc mô hình:

| Mô hình | Hành động sau sử dụng |
| --- | --- |
| Tài khoản dự phòng thường trực | Kết thúc phiên, xử lý hoặc luân chuyển credential theo chính sách, kiểm tra lại trạng thái sẵn sàng |
| Danh tính tạm thời | Thu hồi role, xóa hoặc vô hiệu hóa theo quy trình, xác nhận không còn đường truy cập ngoài dự kiến |
| Service account khẩn cấp | Xử lý secret/khóa, quyền và token theo vòng đời được thiết kế |

Không tự vô hiệu hóa tài khoản dự phòng duy nhất rồi cho rằng hệ thống vẫn có đường khẩn cấp hoạt động. Nếu chính sách chọn mô hình thường trực, phải giữ nó trong trạng thái được bảo vệ và có thể dùng; nếu chọn mô hình tạm, phải chứng minh đường tạo lại vẫn khả thi.

Luân chuyển mật khẩu hoặc secret không tự bảo đảm mọi token đã cấp lập tức mất hiệu lực ở mọi nơi. Cần dùng cơ chế thu hồi và kiểm thử phù hợp với các endpoint nhận token.

Kiểm tra các tài khoản, client hoặc role mới được tạo trong thời gian sự cố. Không để một danh tính tạm trở thành admin vĩnh viễn chỉ vì sau sự cố mọi người đã đăng nhập lại được.

## 13. Audit, cảnh báo và bảo toàn bằng chứng

Cần ghi nhận ít nhất:

```text
Mã sự cố và thời điểm
Người khởi tạo và người thực thi
Đường khôi phục được dùng
Danh tính cùng phạm vi quyền
Tài nguyên và cấu hình bị thay đổi
Kết quả kiểm chứng
Credential hoặc quyền tạm đã được xử lý như thế nào
Những việc còn phải hoàn tất
```

Không ghi mật khẩu, secret, recovery code hoặc token vào hồ sơ sự cố. Nếu cần lưu representation trước/sau, bảo vệ và loại dữ liệu nhạy cảm theo nhu cầu điều tra.

Cảnh báo có thể theo dõi việc lấy credential, đăng nhập thành công hoặc thất bại của danh tính khẩn cấp, thay role và tạo admin tạm. Hệ thống cảnh báo cũng cần có đường nhận thông tin phù hợp khi dịch vụ chính lỗi.

Admin Events, log truy cập, log hạ tầng và audit kho secret bổ sung cho nhau. Không mặc định một nguồn duy nhất ghi đủ mọi bước khôi phục.

Nếu một service account thực thi thao tác thay người vận hành, giữ cả danh tính máy và actor yêu cầu trong dấu vết. Không chỉ thấy mọi thay đổi đến từ một client mà không biết bối cảnh sử dụng.

## 14. Diễn tập để phát hiện phụ thuộc ẩn

Một lần kiểm tra an toàn có thể xác nhận thông tin truy cập, khả năng lấy credential, đăng nhập, đọc một cấu hình được phép và thoát phiên, trong phạm vi đã định trước.

Các tình huống nên được diễn tập ở môi trường phù hợp:

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| IdP công ty không dùng được | Đường khẩn cấp thực sự độc lập |
| Thiết bị MFA của một admin bị mất | Có quy trình khôi phục đúng phạm vi |
| Flow realm bị cấu hình sai | Có thể khôi phục bằng quyền hoặc cơ chế phù hợp |
| Không còn admin đăng nhập được | Cơ chế khôi phục ngoài đường thường đã được kiểm chứng |
| Một node hoặc kho phiên lỗi | Không suy nhầm là mật khẩu sai hoặc làm hỏng trạng thái cluster |
| Kho secret chính không truy cập được | Có đường truy xuất phù hợp với thiết kế dự phòng |
| Danh tính tạm được tạo | Có thể gỡ sạch quyền và kiểm chứng sau dùng |
| Token còn tồn tại sau thu hồi | Hiểu thời gian và cơ chế có hiệu lực thực tế |

Đo thời gian tới khi có thể quản trị và tới khi đường bình thường hoạt động lại. So sánh với mục tiêu khôi phục của tổ chức, rồi sửa những bước không khả thi.

Sau nâng cấp Keycloak, đổi IdP, đổi authentication flow, thay kho secret hoặc đổi đường mạng, cập nhật và diễn tập lại những phần liên quan. Một runbook đã đúng năm trước có thể không còn phù hợp sau thay đổi kiến trúc.

## 15. Ví dụ: IdP quản trị bị cấu hình sai

Giả sử một thay đổi làm IdP upstream từ chối mọi lần đăng nhập của đội vận hành.

Một hướng xử lý có kiểm soát:

1. Xác nhận Keycloak và database còn hoạt động, lỗi tập trung ở đường IdP.
2. Ghi nhận thay đổi gần nhất và dữ liệu cần phục hồi.
3. Dùng đường quản trị khẩn cấp đã được kiểm thử là không phụ thuộc IdP đó.
4. Phục hồi đúng cấu hình IdP hoặc flow cần thiết.
5. Đăng nhập bằng một danh tính vận hành thông thường và kiểm tra quyền.
6. Kiểm tra luồng ứng dụng chịu ảnh hưởng.
7. Kết thúc phiên khẩn cấp, xử lý credential và quyền tạm.
8. Lưu bằng chứng, nguyên nhân và cải tiến ngăn tái diễn.

Nếu bước 3 không hoạt động vì local account cũng bị ép qua cùng IdP, đó là một lỗ hổng trong kế hoạch dự phòng. Chuyển sang cơ chế khôi phục được hỗ trợ thay vì nới policy ngẫu nhiên.

Một đường quản trị khẩn cấp đáng tin cậy cần độc lập vừa đủ, có quyền đúng phạm vi và có quy trình kết thúc rõ ràng. Khả năng khôi phục chỉ được chứng minh khi đội vận hành có thể sử dụng nó trong kịch bản lỗi thực tế rồi đưa hệ thống trở lại trạng thái quản trị bình thường, không để lại đặc quyền tạm hoặc kiểm soát bị nới lỏng.