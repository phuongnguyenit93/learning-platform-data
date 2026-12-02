# Giới hạn của IaC: khai báo được không đồng nghĩa vận hành đúng

Infrastructure as Code (IaC) cho phép mô tả hạ tầng bằng mã nguồn, đưa cấu hình vào quản lý phiên bản và tạo lại môi trường theo một quy trình có thể kiểm tra. Nhờ đó, nhóm vận hành giảm thao tác thủ công, phát hiện thay đổi sớm hơn và giữ các môi trường nhất quán hơn.

Tuy nhiên, một cấu hình hợp lệ chỉ cho biết công cụ IaC có thể hiểu và chuyển yêu cầu thành các thao tác với nền tảng hạ tầng. Nó chưa chứng minh rằng yêu cầu đó đúng với nhu cầu, các tài nguyên đã sẵn sàng, ứng dụng hoạt động tốt hay hệ thống đáp ứng yêu cầu bảo mật. Đây là giới hạn cốt lõi cần hiểu khi học nền tảng IaC trong module DEVOPS_IAC_FUNDAMENTALS: mô tả được trạng thái mong muốn là bước đầu của vận hành, không phải bằng chứng hoàn tất vận hành.

Bài thuộc chương **Tổng quan** và tập trung phân biệt điều IaC có thể kiểm soát với những điều vẫn cần thiết kế, kiểm thử, quan sát và xử lý trong quá trình vận hành.

## 1. IaC kiểm soát trạng thái khai báo, không kiểm soát toàn bộ hành vi hệ thống

Một quy trình IaC thường bắt đầu từ mã nguồn mô tả tài nguyên và thuộc tính mong muốn. Công cụ đọc cấu hình, xây dựng quan hệ phụ thuộc, đối chiếu trạng thái đã biết với nền tảng thông qua provider hoặc API, rồi đề xuất và thực hiện các thay đổi.

Có thể hình dung luồng cơ bản như sau:

~~~mermaid
flowchart LR
    A["Mã nguồn IaC"] --> B["Kiểm tra và lập kế hoạch"]
    B --> C["Provider gọi API"]
    C --> D["Hạ tầng thực tế"]
    D --> E["Kiểm thử và quan sát khi chạy"]
    D -. "Thay đổi ngoài IaC" .-> F["Sai lệch cấu hình"]
    F --> G["Đối chiếu và xử lý"]
    G --> A
~~~

Mã nguồn là nơi nhóm khai báo ý định. Provider chuyển ý định đó thành các yêu cầu cụ thể đối với dịch vụ đám mây, nền tảng ảo hóa hoặc hệ thống đích. Nền tảng tiếp nhận yêu cầu và tạo hoặc cập nhật tài nguyên. Sau đó, ứng dụng và các thành phần phụ thuộc mới thực sự chạy trên hạ tầng ấy.

Các bước này trả lời những câu hỏi khác nhau:

- **Cấu hình có hợp lệ không?** Cú pháp, kiểu dữ liệu và thuộc tính có phù hợp với ngôn ngữ và provider không?
- **Thay đổi dự kiến là gì?** Kế hoạch có tạo, sửa, thay thế hay xóa tài nguyên nào?
- **API có thực hiện được yêu cầu không?** Tài khoản có quyền, quota còn đủ và dịch vụ đích có chấp nhận thao tác không?
- **Hệ thống có vận hành đúng không?** Ứng dụng có kết nối được, xử lý đúng tải, bảo vệ dữ liệu và đáp ứng mục tiêu dịch vụ không?

Kiểm tra cấu hình và lập kế hoạch chủ yếu hỗ trợ hai câu hỏi đầu. Việc áp dụng cấu hình cung cấp bằng chứng về các thao tác mà nền tảng đã chấp nhận. Câu hỏi cuối cần thêm kiểm thử và quan sát ở cấp hệ thống.

## 2. Những điều IaC làm tốt và những điều IaC không tự bảo đảm

IaC tạo ra một nguồn mô tả có thể xem xét, so sánh và tái sử dụng. Khi phiên bản công cụ, provider, module và các đầu vào được kiểm soát, nhóm có thể tái tạo môi trường nhất quán hơn. Đồ thị phụ thuộc giúp sắp xếp thứ tự tạo và cập nhật tài nguyên. State giúp công cụ liên hệ các khai báo trong mã với tài nguyên thực tế mà nó quản lý. Kế hoạch thay đổi giúp người rà soát nhìn thấy tác động dự kiến trước khi áp dụng.

Những khả năng đó có phạm vi cụ thể:

| Khả năng | IaC hỗ trợ | Điều vẫn cần xác minh |
| --- | --- | --- |
| Mô tả cấu hình | Lưu trạng thái mong muốn trong mã nguồn | Trạng thái mong muốn có đúng yêu cầu nghiệp vụ và kiến trúc không |
| Kiểm tra và lập kế hoạch | Phát hiện lỗi cấu hình được công cụ hoặc provider nhận biết; trình bày thay đổi dự kiến | Mọi rủi ro, tác động dây chuyền và hành vi thực tế |
| Quản lý phụ thuộc | Sắp xếp thao tác theo quan hệ phụ thuộc đã khai báo hoặc suy ra được | Dịch vụ đã sẵn sàng, dữ liệu đã đồng bộ hay quyền đã có hiệu lực chưa |
| Quản lý state | Theo dõi ánh xạ giữa cấu hình và tài nguyên do công cụ quản lý | Mọi thay đổi ngoài luồng, mọi trạng thái runtime và mọi tài nguyên chưa được quản lý |
| Áp dụng cấu hình | Gửi thao tác tạo, cập nhật hoặc xóa đến nền tảng | Ứng dụng có hoạt động đúng và đáp ứng SLO hay không |
| Tái sử dụng mã | Chuẩn hóa cách tạo môi trường | Môi trường có giống nhau về dữ liệu, tải, quyền truy cập và các dịch vụ bên ngoài không |

Do đó, không nên đồng nhất các trạng thái sau:

1. **Mã hợp lệ:** công cụ có thể phân tích cấu hình.
2. **Kế hoạch hợp lý:** tập thay đổi dự kiến phù hợp với ý định của người viết và người rà soát.
3. **Áp dụng thành công:** các thao tác được thực hiện theo kết quả mà công cụ báo cáo.
4. **Vận hành đạt yêu cầu:** hệ thống đã vượt qua kiểm tra chức năng, bảo mật, hiệu năng và độ tin cậy trong điều kiện sử dụng thực tế.

Mỗi trạng thái là một mức bằng chứng riêng. Không thể suy ra trạng thái thứ tư chỉ từ trạng thái thứ nhất hoặc thứ ba.

## 3. Vì sao một cấu hình đúng cú pháp vẫn có thể tạo ra hạ tầng sai

### 3.1. Khai báo chính xác một ý định không chính xác

IaC không tự biết ý định kinh doanh có hợp lý hay không. Nếu người viết khai báo sai vùng triển khai, dải mạng, kích thước máy, chính sách lưu trữ hoặc quyền truy cập, công cụ có thể tạo đúng những gì đã được yêu cầu.

Ví dụ, một nhóm muốn tạo vùng lưu trữ riêng tư cho bản phát hành. Mã nguồn có thể hợp lệ và thao tác tạo tài nguyên có thể thành công, nhưng nếu chính sách truy cập cho phép công khai dữ liệu thì kết quả vẫn sai về bảo mật. Tương tự, một cấu hình mạng có thể triển khai thành công nhưng chọn dải địa chỉ trùng với mạng kết nối từ xa, khiến các hệ thống không liên lạc được.

Vì vậy, trước khi viết mã cần xác định tiêu chí chấp nhận: ai được truy cập, dữ liệu được lưu ở đâu, hệ thống cần kết nối với thành phần nào, mức sẵn sàng và hiệu năng mong muốn là bao nhiêu. Các tiêu chí này phải được chuyển thành kiểm tra có thể thực hiện, chẳng hạn kiểm tra chính sách, kiểm thử kết nối hoặc truy vấn cấu hình sau triển khai.

### 3.2. Đồ thị phụ thuộc không đồng nghĩa với mức độ sẵn sàng

Khai báo tham chiếu giữa các tài nguyên thường giúp công cụ xác định thứ tự tạo. Chẳng hạn, một máy chủ cần ID của mạng con nên công cụ tạo mạng con trước máy chủ. Nhưng việc tài nguyên đã được tạo không chứng minh dịch vụ bên trong nó đã sẵn sàng.

Một cơ sở dữ liệu có thể đã được cấp phát nhưng vẫn đang khởi tạo. Bản ghi DNS có thể đã được tạo nhưng chưa phổ biến đến mọi nơi. Quyền truy cập có thể đã được cập nhật nhưng chưa có hiệu lực ở tất cả thành phần. Một ứng dụng khởi động ngay sau khi tài nguyên nền tảng được tạo có thể gặp lỗi tạm thời hoặc lỗi kéo dài.

Thuộc tính depends_on trong các công cụ hỗ trợ khai báo phụ thuộc có thể buộc thứ tự thao tác, nhưng không tự thay thế health check hay kiểm tra readiness. Để xử lý ranh giới này, quy trình triển khai cần có bước chờ dựa trên tín hiệu sẵn sàng, retry có giới hạn và kiểm thử kết nối hoặc chức năng sau khi áp dụng.

### 3.3. Provider và API có giới hạn riêng

IaC phụ thuộc vào provider để chuyển mô hình cấu hình thành thao tác của nền tảng. Provider có thể chưa hỗ trợ một thuộc tính, có cách biểu diễn khác với giao diện quản trị, hoặc không đọc được mọi thay đổi từ tài nguyên. Nền tảng đích cũng có thể áp dụng quota, giới hạn tốc độ, quy tắc vùng, thời gian xử lý hoặc hành vi nhất quán cuối cùng.

Vì vậy, cùng một cấu hình có thể cho kết quả khác nhau khi phiên bản provider thay đổi hoặc khi nền tảng cập nhật hành vi API. Việc khóa phiên bản công cụ và provider, rà soát thay đổi phiên bản, kiểm tra tài liệu tương thích và thử nghiệm nâng cấp trong môi trường riêng giúp giảm rủi ro này.

### 3.4. State không phải bản sao đầy đủ của thực tế

State lưu thông tin mà công cụ cần để quản lý các tài nguyên đã khai báo, bao gồm ánh xạ tài nguyên và những thuộc tính mà provider theo dõi. Nó hỗ trợ đối chiếu, nhưng không phải bản ghi toàn diện về mọi hoạt động hoặc mọi trạng thái runtime của hệ thống.

Một quản trị viên có thể thay đổi tài nguyên trực tiếp trên giao diện nền tảng. Một hệ thống tự động khác cũng có thể cập nhật cấu hình. Những thay đổi ngoài mã nguồn như vậy tạo ra **configuration drift** — trạng thái thực tế khác với trạng thái mà mã IaC mô tả.

Ở lần làm mới hoặc lập kế hoạch tiếp theo, công cụ có thể phát hiện một phần sai lệch nếu provider đọc được thuộc tính liên quan. Tuy nhiên, thay đổi không được provider quan sát, tài nguyên chưa được import vào state hoặc hành vi chỉ xuất hiện khi chạy có thể không hiện ra trong kế hoạch. Cần định kỳ kiểm tra drift, giới hạn quyền thay đổi thủ công và quy định rõ cách đưa tài nguyên hiện có vào quy trình quản lý.

Khi phát hiện sai lệch, nhóm cần xác định nguồn nào là có thẩm quyền trước khi áp dụng lại cấu hình. Nếu thay đổi thủ công là chủ đích, hãy cập nhật mã nguồn và rà soát kế hoạch. Nếu thay đổi là ngoài ý muốn, hãy đánh giá tác động rồi mới khôi phục trạng thái. Áp dụng mù quáng có thể ghi đè một thay đổi cần thiết hoặc gây gián đoạn.

### 3.5. Một lần apply không phải giao dịch nguyên tử

Việc triển khai nhiều tài nguyên thường bao gồm nhiều lời gọi API riêng. Nếu một thao tác thất bại ở giữa quy trình, các thao tác trước đó có thể đã hoàn tất trong khi các thao tác sau chưa chạy. Không nên giả định toàn bộ thay đổi sẽ tự quay lại trạng thái ban đầu như một giao dịch cơ sở dữ liệu.

Sau lỗi, cần đọc kết quả và state hiện tại, lập kế hoạch lại để hiểu tài nguyên nào đã được tạo hoặc cập nhật, rồi quyết định tiếp tục, sửa cấu hình hay khôi phục. Việc chạy lại một cách có kiểm soát thường an toàn hơn tự xóa tài nguyên theo phỏng đoán. Với thay đổi có nguy cơ mất dữ liệu, cần có bản sao lưu, phương án khôi phục và kiểm tra trước các thao tác thay thế hoặc xóa.

### 3.6. Đầu vào thay đổi có thể làm mất tính tái lập

Mã nguồn giống nhau chưa chắc tạo ra kết quả giống nhau nếu đầu vào khác nhau. Ví dụ: lấy phiên bản mới nhất của image, truy vấn dữ liệu thay đổi theo thời gian, dùng tên tài nguyên không cố định, hoặc phụ thuộc vào một dịch vụ bên ngoài. Các giá trị này có thể đổi giữa hai lần chạy.

Để tăng khả năng tái lập, nên khóa phiên bản provider và module, ghim phiên bản image hoặc artifact, quản lý biến đầu vào theo môi trường, lưu lại nguồn và phiên bản của dữ liệu tham chiếu, đồng thời tránh phụ thuộc không cần thiết vào giá trị latest. Với đầu vào động không thể loại bỏ, cần ghi nhận chúng và kiểm thử tác động trước khi triển khai.

## 4. State, bí mật và quyền truy cập cũng có giới hạn vận hành

State có thể chứa tên tài nguyên, địa chỉ, cấu hình kết nối và cả giá trị nhạy cảm tùy công cụ và provider. Việc một thuộc tính được đánh dấu sensitive thường chỉ giúp hạn chế hiển thị trong đầu ra; không nên mặc định rằng giá trị đã được mã hóa hoặc loại bỏ khỏi state, file kế hoạch, log hay bản sao lưu.

Quản lý state vì thế là một phần của bảo mật hạ tầng:

- Dùng backend từ xa phù hợp, bật mã hóa khi lưu trữ và khi truyền nếu nền tảng hỗ trợ.
- Giới hạn quyền đọc và ghi state theo nguyên tắc đặc quyền tối thiểu.
- Bật cơ chế khóa state để tránh nhiều tiến trình đồng thời ghi đè trạng thái quản lý.
- Bảo vệ bản sao lưu và file kế hoạch; quy định thời hạn lưu giữ và quyền truy cập.
- Không đưa secret trực tiếp vào mã nguồn, log hoặc tham số dòng lệnh dễ bị ghi lại.
- Ưu tiên secret manager và danh tính ngắn hạn; luân chuyển thông tin xác thực khi cần.

Tách state theo môi trường hoặc phạm vi quản lý có thể giảm ảnh hưởng khi một thao tác sai, nhưng cách chia phải phản ánh ranh giới sở hữu và phụ thuộc thực tế. Chia quá nhỏ làm tăng độ phức tạp phối hợp; gộp quá lớn khiến một thay đổi có thể ảnh hưởng đến nhiều thành phần không liên quan.

Tương tự, quyền mà pipeline IaC sử dụng có thể rất rộng vì cần tạo và cập nhật nhiều loại tài nguyên. Nếu thông tin xác thực bị lộ hoặc pipeline chạy mã không đáng tin cậy, kẻ tấn công có thể dùng chính quyền đó để thay đổi hạ tầng. Nên tách danh tính theo môi trường và nhiệm vụ, hạn chế quyền ghi, bảo vệ nhánh và quy trình phê duyệt, đồng thời ghi log hoạt động để truy vết.

## 5. Biến giới hạn thành các lớp kiểm soát trong quy trình

Không có một lệnh kiểm tra duy nhất chứng minh hạ tầng vận hành đúng. Một quy trình IaC an toàn kết hợp nhiều lớp bằng chứng, từ mã nguồn đến hệ thống đang chạy.

| Giai đoạn | Kiểm soát nên có | Câu hỏi cần trả lời |
| --- | --- | --- |
| Trước khi lập kế hoạch | Format, validate, lint, kiểm tra phiên bản và dependency | Mã có hợp lệ, nhất quán và dùng đúng phiên bản đã khóa không? |
| Rà soát kế hoạch | Review thay đổi, policy as code, kiểm tra thao tác phá hủy hoặc thay thế | Có tài nguyên nào bị mở quyền, thay thế, xóa hoặc thay đổi ngoài dự kiến không? |
| Trước khi áp dụng | Kiểm tra đầu vào, secret, quyền pipeline và môi trường đích | Pipeline có đúng danh tính, đúng phạm vi và đủ quyền tối thiểu không? |
| Trong khi áp dụng | State locking, log, kiểm soát đồng thời và xử lý lỗi từng phần | Thao tác có được thực hiện có kiểm soát và có thể truy vết không? |
| Sau khi áp dụng | Smoke test, integration test, health check và kiểm tra chính sách thực tế | Tài nguyên có sẵn sàng, ứng dụng có hoạt động và cấu hình có đáp ứng yêu cầu không? |
| Khi vận hành | Monitoring, alerting, drift detection, backup và diễn tập khôi phục | Sai lệch hoặc sự cố có được phát hiện và xử lý kịp thời không? |

Trong CI/CD, một luồng triển khai có thể thực hiện theo trình tự:

1. Khi có pull request, pipeline kiểm tra định dạng, cú pháp, phiên bản và các quy tắc bảo mật cơ bản.
2. Pipeline tạo kế hoạch thay đổi và lưu kết quả để người có trách nhiệm rà soát.
3. Các thay đổi nhạy cảm hoặc có khả năng gây gián đoạn phải qua policy check và cơ chế phê duyệt phù hợp.
4. Khi được chấp thuận, pipeline áp dụng kế hoạch trong môi trường được bảo vệ, dùng danh tính có quyền tối thiểu và cơ chế khóa state.
5. Sau khi áp dụng, pipeline chạy kiểm tra sức khỏe và kiểm thử tích hợp. Nếu kiểm tra thất bại, quy trình phát cảnh báo và chuyển sang hướng dẫn khôi phục đã định nghĩa.

Kế hoạch có thể trở nên lỗi thời nếu trạng thái hạ tầng hoặc đầu vào thay đổi sau lúc review. Vì vậy, cần tuân thủ cơ chế của công cụ để phát hiện kế hoạch không còn phù hợp và tạo lại kế hoạch khi cần. Phê duyệt một bản kế hoạch không có nghĩa mọi kế hoạch được tạo trước đó đều còn an toàn để áp dụng.

## 6. Ví dụ: tạo máy chủ thành công nhưng dịch vụ vẫn không truy cập được

Giả sử nhóm dùng IaC để tạo máy chủ ứng dụng trong một mạng riêng. Kế hoạch cho thấy mạng con, quy tắc định tuyến và máy chủ sẽ được tạo. Lệnh apply kết thúc thành công, nhưng người dùng không truy cập được ứng dụng.

Kết quả này không nhất thiết cho thấy IaC đã thất bại. Công cụ có thể đã tạo đúng các tài nguyên được mô tả, trong khi một điều kiện vận hành khác chưa được đáp ứng:

- Tiến trình ứng dụng chưa khởi động hoặc bị lỗi khi đọc cấu hình.
- Cổng dịch vụ chưa được mở trong firewall của máy chủ.
- Quy tắc bảo mật ở lớp mạng chưa cho phép đúng nguồn truy cập.
- DNS trỏ đến địa chỉ cũ hoặc chưa được cập nhật.
- Máy chủ chưa có quyền truy cập secret hoặc dịch vụ dữ liệu.
- Health check của bộ cân bằng tải chưa đạt nên lưu lượng chưa được chuyển đến máy chủ.

Để tìm nguyên nhân, nhóm nên kiểm tra theo từng lớp: xác nhận tài nguyên và địa chỉ mạng; kiểm tra đường đi và quy tắc truy cập; xác nhận tiến trình và cổng đang lắng nghe; xem log ứng dụng; kiểm thử kết nối tới dependency; cuối cùng kiểm tra health check từ góc nhìn của thành phần nhận lưu lượng. Kết quả kiểm tra cần được dùng để bổ sung cấu hình, tự động hóa bước readiness hoặc thêm smoke test vào pipeline.

Ví dụ này cho thấy IaC cung cấp nền tảng có thể tái tạo và kiểm tra, còn tính đúng đắn của dịch vụ cần được chứng minh ở lớp ứng dụng và khi hệ thống hoạt động.

## 7. Câu hỏi cần đặt ra trước khi coi một thay đổi IaC là hoàn tất

Trước khi kết thúc một lần triển khai, nhóm có thể dùng các câu hỏi sau để kiểm tra mức độ đầy đủ của bằng chứng:

- Mã nguồn đã thể hiện đúng yêu cầu về mạng, quyền, dữ liệu, khả năng sẵn sàng và chi phí chưa?
- Phiên bản công cụ, provider, module và artifact có được kiểm soát không?
- Kế hoạch có giải thích được mọi thao tác tạo, sửa, thay thế và xóa không?
- Quan hệ phụ thuộc có bao gồm các điều kiện readiness cần thiết không?
- State được lưu, khóa, sao lưu và phân quyền như thế nào?
- Secret có thể xuất hiện trong state, plan, log hoặc bản sao lưu không?
- Thay đổi ngoài IaC được phát hiện và xử lý theo quy trình nào?
- Nếu apply thất bại giữa chừng, nhóm biết cách xác định trạng thái và tiếp tục an toàn không?
- Kiểm thử sau triển khai chứng minh được kết nối, chức năng, bảo mật và sức khỏe dịch vụ chưa?
- Có tín hiệu giám sát và phương án khôi phục khi hệ thống gặp sự cố không?

Nếu chưa trả lời được những câu hỏi phù hợp với phạm vi thay đổi, trạng thái “apply thành công” chỉ là một mốc kỹ thuật. Nhóm cần bổ sung kiểm soát hoặc ghi rõ phần chưa được xác minh trước khi tuyên bố dịch vụ sẵn sàng.

## Kết luận

IaC giúp mô tả, rà soát và tái tạo trạng thái hạ tầng một cách nhất quán hơn. Nhưng công cụ chỉ làm việc với mô hình tài nguyên, provider, state và các API mà nó được tích hợp. Ý định sai vẫn có thể được triển khai chính xác; thứ tự tạo tài nguyên không bảo đảm dịch vụ đã sẵn sàng; state không bao quát mọi hoạt động; và một lần apply không chứng minh ứng dụng vận hành đúng.

Vì vậy, cần kết hợp IaC với quản lý phụ thuộc, kiểm soát state và bí mật, rà soát kế hoạch, policy as code, kiểm thử sau triển khai, giám sát và quy trình khôi phục. Khi các lớp kiểm soát này cùng tồn tại, mã IaC mới trở thành một phần đáng tin cậy của quy trình vận hành hạ tầng.
