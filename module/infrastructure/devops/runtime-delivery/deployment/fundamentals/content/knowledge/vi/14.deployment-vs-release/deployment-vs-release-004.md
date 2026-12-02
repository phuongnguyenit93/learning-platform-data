# Giữ hành vi mặc định an toàn khi hệ thống cờ gặp sự cố

Feature flag cho phép nhóm triển khai mã mới nhưng quyết định thời điểm và phạm vi bật hành vi đó một cách độc lập. Cách làm này hỗ trợ tách triển khai khỏi phát hành: mã có thể đã nằm trong production nhưng tính năng vẫn tắt cho tới khi nhóm chủ động bật. Tuy nhiên, nếu dịch vụ quản lý cờ không truy cập được, SDK chưa khởi tạo, cấu hình bị lỗi hoặc giá trị cờ đã quá cũ, ứng dụng vẫn phải biết cách hành xử.

**Hành vi mặc định an toàn (safe default)** là kết quả mà ứng dụng chọn khi không thể lấy hoặc đánh giá một feature flag đáng tin cậy. Giá trị mặc định phải được xác định theo mục đích và hậu quả của từng cờ. Một cờ điều khiển giao diện thử nghiệm có thể an toàn khi mặc định tắt; một cờ ngăn thao tác nguy hiểm cần giữ cơ chế bảo vệ ngay cả khi hệ thống cờ gặp sự cố.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, safe default là một phần của thiết kế phát hành có kiểm soát. Nhóm cần xác định trước hành vi khi provider lỗi, cách dùng giá trị gần nhất đã xác minh, giới hạn thời gian dùng cấu hình cũ, cách quan sát lỗi và cách kiểm thử các trạng thái suy giảm. Không nên để một dịch vụ điều khiển cờ trở thành điểm lỗi duy nhất làm ứng dụng mất khả năng phục vụ.

## 1. Feature flag là gì và vì sao cần safe default?

Feature flag là một điều kiện được đánh giá tại runtime để quyết định một đoạn hành vi có được thực hiện hay không. Cờ có thể bật hoặc tắt toàn bộ tính năng, điều khiển một nhóm người dùng, chọn thuật toán, thay đổi tỷ lệ traffic hoặc kích hoạt chế độ vận hành.

Ví dụ, ứng dụng có thể triển khai code xử lý thanh toán qua nhà cung cấp mới nhưng chỉ bật cho nhân viên nội bộ. Sau khi xác minh, nhóm mở rộng dần phạm vi người dùng. Nếu có lỗi, cờ có thể được tắt để quay về luồng cũ mà không cần build lại artifact.

Feature flag giúp:

- Phát hành mã và kích hoạt tính năng ở hai thời điểm khác nhau.
- Giới hạn phạm vi người dùng hoặc traffic.
- Thực hiện canary theo tenant, nhóm hoặc phần trăm.
- Tắt nhanh một chức năng khi phát hiện lỗi.
- Thử nghiệm nhiều biến thể.
- Điều khiển hành vi vận hành mà không phải triển khai artifact mới.

Tuy nhiên, mỗi lần đánh giá cờ đều có thể gặp lỗi. Nếu ứng dụng chờ một dịch vụ điều khiển từ xa cho mọi request, lỗi mạng hoặc provider có thể làm tăng latency và khiến tính năng chính không hoạt động. Nếu SDK trả một giá trị mặc định không phù hợp, ứng dụng có thể vô tình bật tính năng chưa được kiểm chứng hoặc bỏ qua một cơ chế bảo vệ.

Safe default làm rõ điều gì sẽ xảy ra khi quyết định từ hệ thống cờ không có sẵn hoặc không đáng tin cậy.

## 2. Phân biệt deployment, release và activation

Ba hoạt động này liên quan nhưng có thể diễn ra độc lập:

- **Deployment:** đưa artifact và cấu hình cần thiết vào môi trường đích.
- **Release:** cho phép một phiên bản hoặc khả năng mới được sử dụng theo chính sách phát hành.
- **Activation:** bật một feature flag hoặc mở rộng phạm vi sử dụng của tính năng.

Ví dụ, image phiên bản 3.4 đã được triển khai lên production. Code mới được đóng gói trong image nhưng cờ new-checkout-flow vẫn tắt. Nhóm có thể bật cờ cho nhân viên nội bộ, sau đó mở cho 5% người dùng rồi tăng dần nếu các chỉ số đạt ngưỡng.

Khi provider cờ gặp sự cố, ứng dụng cần biết hành vi nào được duy trì. Safe default giúp ứng dụng tiếp tục hoạt động theo chính sách đã định mà không phải phụ thuộc vào một quyết định từ xa cho từng request.

Tách deployment và release chỉ an toàn khi code cũ và mới có thể cùng tồn tại trong giai đoạn chuyển tiếp, dữ liệu tương thích và trạng thái cờ được quản lý rõ ràng.

## 3. Không có một mặc định chung cho mọi loại cờ

Một lỗi thiết kế phổ biến là dùng false hoặc true làm mặc định cho tất cả cờ. Mặc định an toàn phụ thuộc vào mục đích của cờ, hậu quả nếu bật nhầm và hậu quả nếu tắt nhầm.

Các nhóm cờ thường gặp:

| Loại cờ | Mục đích | Hành vi mặc định thường phù hợp |
|---|---|---|
| Release toggle | Kiểm soát phát hành tính năng mới | Tắt tính năng mới cho tới khi được cho phép rõ ràng |
| Experiment toggle | Chọn biến thể thử nghiệm | Dùng biến thể ổn định hoặc nhóm đối chứng |
| Operational toggle | Bật/tắt chức năng vận hành | Giữ trạng thái an toàn đã xác định cho từng chức năng |
| Kill switch | Ngừng một hành vi đang gây lỗi | Có đường dừng độc lập và mặc định không kích hoạt hành vi nguy hiểm |
| Permission/security gate | Kiểm soát quyền hoặc thao tác nhạy cảm | Từ chối khi không thể xác minh quyền |
| Migration toggle | Chuyển giữa đường đọc/ghi cũ và mới | Chọn đường tương thích, tránh ghi kép ngoài kiểm soát |
| Performance toggle | Chọn thuật toán hoặc xử lý tốn tài nguyên | Dùng phương án ổn định đã đo kiểm |

Bảng trên là định hướng. Cần xem xét từng cờ cụ thể. Chẳng hạn, mặc định tắt một tính năng thanh toán mới có thể bảo vệ người dùng khỏi code chưa được xác minh; nhưng mặc định tắt một cờ bảo vệ chống giao dịch trùng có thể làm hệ thống kém an toàn. Cờ bảo vệ không nên là lớp kiểm soát duy nhất cho một yêu cầu bảo mật hoặc tính đúng đắn.

## 4. Fail-open và fail-closed

Hai cách tiếp cận thường dùng để mô tả hành vi khi hệ thống cờ không trả được kết quả:

- **Fail-open:** cho phép hành vi hoặc request tiếp tục khi không thể đánh giá cờ.
- **Fail-closed:** từ chối hoặc giữ hành vi bị hạn chế khi không thể đánh giá cờ.

Tên gọi này dễ gây nhầm vì “open” không luôn có nghĩa là bật tính năng, và “closed” không luôn có nghĩa là tắt ứng dụng. Cần mô tả chính xác quyết định nghiệp vụ.

Ví dụ:

- Với banner thử nghiệm, có thể dùng giao diện mặc định ổn định khi không lấy được cờ.
- Với thao tác xóa dữ liệu, không thể xác minh điều kiện an toàn thì phải từ chối thao tác.
- Với chức năng gợi ý sản phẩm, có thể bỏ qua chức năng tùy chọn và trả kết quả cơ bản.
- Với quyền truy cập tài khoản, không thể xác minh quyền thì không được cho phép truy cập.
- Với kill switch cho một luồng gây lỗi, cần có cách kích hoạt dừng không phụ thuộc hoàn toàn vào chính provider đang gặp sự cố.

Nên ghi chính sách theo kết quả cụ thể, ví dụ: “Nếu không xác minh được cờ cho phép xóa, không thực hiện xóa”, thay vì chỉ ghi “fail-closed”.

### Ma trận quyết định

| Câu hỏi | Nếu câu trả lời là có | Hướng mặc định |
|---|---|---|
| Bật tính năng có thể gây mất dữ liệu, giao dịch sai hoặc vi phạm quyền? | Hậu quả cao | Không bật khi không xác minh được |
| Tắt tính năng có thể loại bỏ một lớp bảo vệ quan trọng? | Tắt có thể nguy hiểm | Duy trì cơ chế bảo vệ độc lập |
| Tính năng chỉ cải thiện trải nghiệm và có fallback ổn định? | Có thể suy giảm có kiểm soát | Dùng fallback ổn định |
| Tính năng cần trạng thái cờ mới nhất để bảo đảm tính đúng đắn? | Dữ liệu cũ có thể gây sai | Từ chối thao tác phụ thuộc hoặc chuyển sang trạng thái an toàn |
| Cờ chỉ dùng cho thử nghiệm không quan trọng? | Tác động giới hạn | Dùng biến thể mặc định đã phê duyệt |

## 5. Chọn safe default theo hậu quả nghiệp vụ

Để xác định mặc định, nhóm nên phân tích cả hai phía: điều gì xảy ra nếu cờ được coi là bật khi provider lỗi, và điều gì xảy ra nếu cờ được coi là tắt.

Với mỗi cờ, cần trả lời:

1. Cờ kiểm soát hành vi nào?
2. Hành vi bật và tắt khác nhau ra sao?
3. Ai hoặc hệ thống nào bị ảnh hưởng?
4. Bật nhầm có gây mất dữ liệu, giao dịch trùng, lộ thông tin hoặc vượt quyền không?
5. Tắt nhầm có làm bỏ qua một cơ chế bảo vệ hoặc gây gián đoạn không?
6. Có phương án fallback ổn định nào đã được kiểm thử không?
7. Có thể dùng giá trị cache gần nhất không, và trong bao lâu?
8. Khi không có giá trị đáng tin cậy, request nào cần bị từ chối?
9. Ai chịu trách nhiệm thay đổi mặc định và phê duyệt rủi ro?

Mặc định phải được xem xét trong ngữ cảnh luồng nghiệp vụ. Ví dụ, cờ bật phương thức thanh toán mới có thể mặc định tắt để giao dịch quay về nhà cung cấp cũ. Nhưng nếu nhà cung cấp cũ đã ngừng hoạt động, fallback này không còn an toàn. Nhóm cần quy định trạng thái rõ ràng như “không thể thanh toán tạm thời” thay vì cố gửi giao dịch tới một endpoint không còn hợp lệ.

## 6. Kiến trúc điều khiển cờ: control plane và data plane

Một hệ thống feature flag thường có hai phần:

- **Control plane:** nơi quản trị viên hoặc pipeline tạo, sửa, phê duyệt và phân phối cấu hình cờ.
- **Data plane:** nơi ứng dụng hoặc SDK đánh giá cờ khi xử lý request.

SDK thường giữ bản sao cấu hình cục bộ để đánh giá nhanh mà không phải gọi provider từ xa cho từng request. Provider phân phối thay đổi qua polling, streaming hoặc một cơ chế đồng bộ khác.

~~~mermaid
flowchart LR
    A["Quản trị cờ / CI pipeline"] --> B["Feature flag control plane"]
    B --> C["Phân phối cấu hình và revision"]
    C --> D["SDK cache trong ứng dụng"]
    D --> E["Đánh giá cờ tại runtime"]
    E --> F["Hành vi ứng dụng"]
    G["Metric, log và audit"] <-- E
~~~

Thiết kế local evaluation giúp giảm độ trễ và giảm phụ thuộc mạng trong đường xử lý request. Khi provider tạm thời không truy cập được, SDK có thể tiếp tục dùng cấu hình đã nhận trước đó, nếu chính sách cho phép.

Tuy vậy, local cache cũng có giới hạn: giá trị có thể cũ, quá trình khởi động mới có thể chưa có snapshot và một thay đổi khẩn cấp có thể chưa tới mọi instance. Do đó, cache phải có metadata về revision và thời điểm cập nhật để ứng dụng quyết định có còn được phép tin cậy hay không.

## 7. Thứ tự fallback khi provider gặp sự cố

Một thứ tự fallback thường có thể là:

1. Dùng cấu hình hiện tại đã được xác minh trong bộ nhớ.
2. Nếu chưa có, nạp snapshot cục bộ đã ký hoặc được bảo vệ và còn trong thời hạn cho phép.
3. Nếu không có snapshot hợp lệ, dùng giá trị mặc định được định nghĩa trong ứng dụng cho từng cờ.
4. Nếu hành vi mặc định không bảo đảm an toàn cho một thao tác, từ chối thao tác đó hoặc chuyển sang quy trình thủ công phù hợp.
5. Ghi nhận trạng thái suy giảm và phát cảnh báo.

Không phải hệ thống nào cũng cần đủ các tầng này. Ví dụ, một dịch vụ stateless có thể chỉ dùng snapshot trong bộ nhớ; một workload cần khởi động lại trong khi provider đang lỗi có thể cần snapshot trên đĩa hoặc một cấu hình bootstrap đã được quản lý.

Snapshot phải được kiểm tra nguồn gốc, cấu trúc, revision và thời hạn. Không nên nạp một file cấu hình bất kỳ chỉ vì nó tồn tại trên filesystem.

### Ví dụ snapshot

~~~yaml
flags:
  new-checkout-flow:
    value: false
    revision: 184
  product-recommendations:
    value: true
    revision: 184
metadata:
  generated_at: "2026-12-02T08:00:00Z"
  environment: production
  schema_version: 2
~~~

Đây là dữ liệu minh họa. Snapshot thực tế cần có định dạng, chữ ký hoặc cơ chế integrity phù hợp và không nên chứa secret. Cần tránh gắn giá trị mặc định toàn cục vào mọi cờ mà không lưu chính sách riêng.

## 8. Last-known-good và giới hạn độ cũ

**Last-known-good (LKG)** là cấu hình gần nhất đã được nhận, xác minh và đánh giá là hợp lệ. Khi provider tạm thời lỗi, ứng dụng có thể tiếp tục dùng LKG thay vì lập tức chuyển tất cả cờ về mặc định.

LKG giúp tránh thay đổi hành vi đột ngột chỉ vì một lần mất kết nối ngắn. Tuy nhiên, dùng cấu hình cũ mãi mãi có thể nguy hiểm. Một cờ có thể đã bị tắt khẩn cấp sau khi phát hiện lỗi, nhưng instance mất kết nối vẫn giữ giá trị bật cũ.

Mỗi cờ hoặc nhóm cờ cần có chính sách freshness:

- Thời điểm snapshot được nhận.
- Revision hoặc phiên bản cấu hình.
- Thời gian tối đa được phép dùng dữ liệu cũ.
- Hành vi khi vượt thời gian tối đa.
- Cách xác định thay đổi khẩn cấp cần được ưu tiên.
- Cách quan sát instance đang dùng revision nào.

Không nhất thiết mọi cờ có cùng TTL. Cờ thử nghiệm có thể chấp nhận dữ liệu cũ lâu hơn cờ liên quan đến bảo mật hoặc kill switch. Với cờ có hậu quả lớn, nếu không thể xác nhận trạng thái mới nhất trong thời gian cho phép, ứng dụng có thể cần ngừng thao tác phụ thuộc vào cờ.

### LKG phải là cấu hình hợp lệ, không chỉ là lần nhận cuối

Một payload mới có thể sai schema, thiếu trường hoặc chứa giá trị không hợp lệ. Chỉ cập nhật LKG sau khi kiểm tra đầy đủ cấu trúc, kiểu dữ liệu, chữ ký, revision và quy tắc nghiệp vụ. Nếu xác minh thất bại, giữ LKG trước đó và phát cảnh báo.

## 9. Hành vi khi provider lỗi ở từng giai đoạn

Sự cố có thể xảy ra khi ứng dụng khởi động, khi đang phục vụ request hoặc khi nhận một bản cập nhật cấu hình.

| Thời điểm | Rủi ro | Hành vi cần thiết |
|---|---|---|
| Khởi động, chưa có snapshot | Không biết giá trị từ provider | Dùng bootstrap default đã định nghĩa hoặc chưa nhận traffic cho luồng cần cờ |
| Khởi động, có LKG hợp lệ | Có thể dùng revision cũ | Nạp LKG và áp dụng chính sách freshness |
| Đang chạy, provider mất kết nối | Không nhận được thay đổi mới | Tiếp tục LKG trong thời hạn cho phép, theo dõi trạng thái provider |
| SDK đánh giá cờ lỗi | Không có quyết định đáng tin cậy | Dùng fallback theo từng cờ, không để exception làm sập request ngoài ý muốn |
| Nhận payload không hợp lệ | Cấu hình mới có thể làm sai hành vi | Từ chối payload, giữ LKG và cảnh báo |
| Cache quá hạn | Trạng thái có thể đã lỗi thời | Chuyển sang default an toàn hoặc từ chối thao tác theo chính sách |
| Provider phục hồi | Các instance có thể có revision khác nhau | Đồng bộ, xác minh và hội tụ theo revision hợp lệ |

### Startup và readiness

Nếu một ứng dụng bắt buộc phải có cấu hình cờ trước khi phục vụ một luồng quan trọng, readiness có thể chưa đạt cho luồng đó cho tới khi có cấu hình hợp lệ. Nhưng không nên làm toàn bộ ứng dụng phụ thuộc vào provider nếu phần chức năng cốt lõi vẫn có thể phục vụ an toàn.

Cần phân biệt liveness và readiness. Provider cờ mất kết nối không nhất thiết là lý do để restart process liên tục. Liveness nên phản ánh tiến trình còn hoạt động; readiness hoặc trạng thái chức năng có thể phản ánh khả năng phục vụ theo policy. Restart storm không giúp khôi phục provider và có thể làm mất cả cache cờ trong bộ nhớ.

## 10. Đừng gọi remote provider trên mỗi request

Nếu mỗi request phải gọi dịch vụ cờ từ xa, provider trở thành dependency nằm trực tiếp trên đường xử lý. Khi provider chậm hoặc lỗi:

- Latency của mọi request tăng theo.
- Thread hoặc connection pool bị chiếm bởi các lời gọi chờ.
- Retry có thể tạo tải bổ sung.
- Một sự cố ở control plane lan sang data plane.
- Tính sẵn sàng của ứng dụng bị gắn với tính sẵn sàng của provider.

Thiết kế thường phù hợp hơn là SDK nhận cấu hình định kỳ hoặc theo luồng cập nhật, lưu local snapshot và đánh giá cờ trong bộ nhớ. Nếu buộc phải đánh giá qua remote service, cần timeout rất rõ, cache, circuit breaker và fallback theo từng cờ; không được chờ vô hạn.

Không nên dùng một timeout lớn rồi coi đó là cơ chế dự phòng. Timeout phải nằm trong ngân sách latency của request và phải ngăn các lời gọi đồng thời tích tụ không giới hạn.

## 11. Kill switch phải có đường hoạt động khi control plane lỗi

Kill switch là cờ cho phép dừng nhanh một hành vi có thể gây lỗi hoặc rủi ro. Tuy nhiên, nếu kill switch chỉ được điều khiển qua chính provider đang gặp sự cố, nhóm có thể không bật được nó đúng lúc.

Một thiết kế tốt nên có nhiều lớp bảo vệ:

- Giới hạn hoặc vô hiệu hóa hành vi nguy hiểm bằng cấu hình local đã được kiểm soát.
- Có thể rollback artifact hoặc chuyển traffic về phiên bản ổn định.
- Dùng circuit breaker hoặc cơ chế chặn ở tầng ứng dụng/proxy khi phù hợp.
- Có quy trình vận hành khẩn cấp độc lập với provider.
- Ghi nhận ai kích hoạt, thời điểm và phạm vi ảnh hưởng.
- Xác minh trạng thái kill switch trên từng instance hoặc revision.

Không nên tạo một cơ chế bypass không xác thực chỉ để có thể bật kill switch. Đường khẩn cấp vẫn cần quyền hạn, audit và cách xác minh trạng thái.

Nếu một cờ dùng để ngăn một thao tác nguy hiểm, lớp kiểm tra an toàn cốt lõi nên nằm trong logic nghiệp vụ hoặc policy engine đáng tin cậy. Feature flag có thể bổ sung khả năng điều khiển, nhưng không nên là biện pháp bảo vệ duy nhất.

## 12. An toàn khi dùng cờ cho quyền và bảo mật

Cờ dùng để điều khiển quyền truy cập, xác thực, phê duyệt hoặc dữ liệu nhạy cảm cần chính sách nghiêm ngặt hơn cờ giao diện.

Ví dụ:

- Bật truy cập một API quản trị.
- Cho phép tải xuống dữ liệu nhạy cảm.
- Bật luồng xác minh danh tính mới.
- Bỏ qua bước kiểm tra hoặc giới hạn giao dịch.
- Cho phép một nhóm tenant dùng chức năng đặc quyền.

Nếu provider lỗi hoặc dữ liệu cờ quá hạn, không được mặc định cho phép hành động nhạy cảm. Quyết định quyền cần dựa trên hệ thống xác thực và phân quyền có thẩm quyền, không dựa vào một cờ thử nghiệm không được bảo vệ.

Cũng cần phân biệt feature flag với authorization policy. Feature flag điều khiển việc một khả năng được cung cấp; authorization policy quyết định chủ thể có quyền thực hiện hành động hay không. Tắt một tính năng có thể ẩn giao diện, nhưng backend vẫn phải kiểm tra quyền trên mỗi thao tác cần bảo vệ.

## 13. Tính nhất quán giữa nhiều instance

Trong một cụm có nhiều replica, các instance có thể nhận cập nhật cờ ở thời điểm khác nhau. Khi provider mất kết nối, một số instance có thể dùng revision mới và một số khác tiếp tục dùng LKG cũ.

Điều này có thể chấp nhận với một thử nghiệm giao diện nhưng nguy hiểm với luồng đọc/ghi dữ liệu hoặc thay đổi hợp đồng.

Cần xác định:

- Cờ có cần nhất quán tức thời hay eventual consistency là đủ?
- Các instance có được phép dùng hai revision trong giai đoạn chuyển tiếp không?
- Có thể gắn revision vào metric và log để nhận diện instance cũ không?
- Cấu hình mới có tương thích với cả phiên bản ứng dụng cũ và mới không?
- Có cần áp dụng cờ theo phiên bản artifact hoặc nhóm workload không?
- Điều gì xảy ra nếu một instance không nhận được cập nhật trong thời hạn cho phép?

Với thay đổi có ảnh hưởng lớn, có thể dùng quy trình hai pha: trước tiên triển khai code tương thích và cấu hình hỗ trợ, sau đó mới kích hoạt cờ theo phạm vi nhỏ. Chỉ mở rộng khi các instance cần thiết đã nhận revision phù hợp.

## 14. Cập nhật cấu hình cờ theo cách nguyên tử

Một payload cờ thường gồm nhiều trường có quan hệ. Nếu ứng dụng áp dụng từng trường riêng lẻ khi đang đọc, một request có thể thấy tổ hợp nửa cũ nửa mới.

Nên:

1. Nhận toàn bộ snapshot mới.
2. Kiểm tra schema, revision, chữ ký và freshness.
3. Xác minh các cờ bắt buộc và quy tắc phụ thuộc.
4. Tạo một đối tượng cấu hình mới trong bộ nhớ.
5. Chuyển tham chiếu hiện tại sang đối tượng mới bằng thao tác đồng bộ phù hợp.
6. Giải phóng cấu hình cũ khi không còn request sử dụng.
7. Ghi nhận revision đã áp dụng.

Nếu snapshot mới không hợp lệ, giữ nguyên cấu hình đang dùng. Không áp dụng một phần payload trừ khi hệ thống đã định nghĩa rõ tính độc lập của từng cờ.

Cấu hình cần có schema version để SDK cũ có thể từ chối payload chưa tương thích thay vì diễn giải sai trường mới.

## 15. Cách thiết kế API đánh giá cờ an toàn

Một API đánh giá cờ nên nhận giá trị mặc định tường minh và cho phép ứng dụng quan sát nguồn của quyết định. Ví dụ minh họa:

~~~text
evaluateBoolean(
  flagKey = "new-checkout-flow",
  context = requestContext,
  defaultValue = false
)
~~~

Giá trị false ở ví dụ chỉ phù hợp nếu tắt luồng mới là hành vi an toàn của cờ đó. Không nên dùng cùng một default cho mọi cờ.

Một API tốt có thể trả về cả:

- Giá trị đánh giá.
- Nguồn quyết định: provider, local cache, snapshot hoặc default.
- Revision được dùng.
- Trạng thái freshness.
- Lý do fallback hoặc lỗi.
- Metadata phục vụ audit nếu cần.

Ứng dụng không nhất thiết phải ghi tất cả chi tiết vào mỗi log request. Có thể dùng metric tổng hợp và log có giới hạn để tránh tăng chi phí hoặc làm lộ context người dùng.

### Không dùng null hoặc giá trị không xác định như một quyết định

Nếu SDK không trả được giá trị, ứng dụng cần xử lý rõ ràng. Không để null bị chuyển thành true/false ngầm, không dùng phép ép kiểu không kiểm soát và không để exception làm sập luồng nghiệp vụ nếu đã có fallback an toàn.

## 16. Kiểm thử khi hệ thống cờ gặp sự cố

Kiểm thử bình thường chỉ xác minh provider hoạt động. Cần kiểm thử cả các tình huống lỗi để chứng minh safe default thực sự có hiệu lực.

Các tình huống nên thử:

- Provider không truy cập được khi ứng dụng khởi động.
- Provider mất kết nối sau khi ứng dụng đã nhận cấu hình.
- SDK timeout hoặc trả lỗi đánh giá.
- Snapshot bị thiếu, sai schema hoặc không thể xác minh.
- LKG vượt quá thời hạn cho phép.
- Instance nhận revision mới chậm hơn các instance khác.
- Provider trả payload có một cờ thiếu hoặc sai kiểu.
- Kill switch không thể cập nhật qua control plane.
- Ứng dụng restart trong khi provider đang gián đoạn.
- Provider phục hồi sau thời gian dài và cần đồng bộ lại.

Với mỗi tình huống, xác nhận:

1. Ứng dụng có tiếp tục phục vụ phần chức năng an toàn không?
2. Cờ được đánh giá bằng nguồn nào?
3. Có thao tác nhạy cảm nào bị cho phép nhầm không?
4. Có log/metric/cảnh báo nhận diện được trạng thái fallback không?
5. Khi provider phục hồi, cấu hình có hội tụ về revision đúng không?
6. Có phát sinh restart loop, retry storm hoặc request chờ vô hạn không?

Có thể dùng fault injection hoặc mock provider trong kiểm thử tích hợp. Thử nghiệm mất mạng cần được thực hiện trong môi trường có kiểm soát và có kế hoạch khôi phục.

## 17. Quan sát và cảnh báo trạng thái fallback

Một hệ thống có thể đang dùng default hoặc LKG mà người vận hành không biết. Khi đó, rollout có thể tiếp tục dù cờ mới chưa được áp dụng.

Các tín hiệu nên theo dõi:

- Trạng thái kết nối và lỗi của flag provider.
- Thời gian từ lần đồng bộ thành công gần nhất.
- Revision hiện tại trên từng instance hoặc nhóm workload.
- Số lần đánh giá dùng provider, LKG, snapshot và default.
- Số cờ bị từ chối do sai schema hoặc không hợp lệ.
- Tuổi của cấu hình đang dùng.
- Số thao tác bị từ chối vì không thể xác minh cờ.
- Trạng thái kích hoạt kill switch.
- Tỷ lệ lỗi và latency của luồng chịu ảnh hưởng.

Metric nên dùng nhãn có tập giá trị hữu hạn như source, status, environment hoặc flag group. Không đưa user ID, request ID hay toàn bộ context đánh giá vào nhãn metric.

Cần cảnh báo khi:

- Provider mất kết nối vượt ngưỡng.
- Cấu hình LKG gần hết thời hạn.
- Một nhóm instance không hội tụ revision.
- Tỷ lệ đánh giá dùng default tăng bất thường.
- Một cờ bảo vệ quan trọng không thể xác minh.
- Kill switch không được áp dụng trên một số instance.

Không nên cảnh báo cho mọi lần dùng fallback ngắn nếu đó là trạng thái được thiết kế và tự phục hồi. Cảnh báo cần phản ánh mức rủi ro và thời gian suy giảm.

## 18. Rollback và phục hồi sau khi provider hoạt động lại

Khi provider phục hồi, không nên lập tức áp dụng mọi thay đổi mà không xác minh. Ứng dụng cần:

1. Thiết lập lại kết nối với provider.
2. Tải snapshot mới và xác minh nguồn gốc, schema, revision.
3. So sánh revision mới với LKG đang dùng.
4. Kiểm tra các thay đổi có ảnh hưởng lớn hoặc không tương thích.
5. Áp dụng cấu hình mới theo cách nguyên tử.
6. Theo dõi hành vi sau khi thay đổi cờ.
7. Xác nhận các instance đã hội tụ.
8. Ghi nhận thời gian suy giảm và thời gian phục hồi.

Nếu provider gửi một giá trị cờ khác với default trong lúc provider lỗi, việc chuyển trạng thái có thể tạo thay đổi hành vi tức thời. Với cờ quan trọng, nên có rollout hoặc phê duyệt riêng cho lần chuyển trạng thái này.

Rollback feature flag thường nhanh hơn rollback artifact, nhưng không phải lúc nào cũng đủ. Nếu cờ đã làm phát sinh dữ liệu mới, giao dịch hoặc side effect, tắt cờ không hoàn tác các thay đổi đã xảy ra. Cần kiểm tra dữ liệu và trạng thái nghiệp vụ riêng.

## 19. Ví dụ: provider cờ mất kết nối trong lúc mở checkout mới

Một nhóm đã triển khai phiên bản ứng dụng có luồng checkout mới. Cờ new-checkout-flow đang bật cho 10% người dùng. SDK đã nhận revision 184 và giữ snapshot trong bộ nhớ.

Provider gặp sự cố mạng:

- Các instance đang chạy tiếp tục dùng revision 184 trong thời hạn LKG cho phép.
- Instance mới khởi động nạp snapshot đã xác minh từ nguồn bootstrap cục bộ.
- Nếu snapshot không tồn tại hoặc quá hạn, cờ checkout mới mặc định tắt và luồng checkout ổn định được dùng.
- Nếu không thể xác minh luồng cũ còn khả dụng, ứng dụng trả trạng thái tạm thời không thể thanh toán thay vì thử một luồng không an toàn.
- Dashboard hiển thị provider disconnected, revision đang dùng và tỷ lệ đánh giá bằng LKG/default.

Sau khi provider phục hồi, SDK tải revision mới, xác minh rồi cập nhật cờ. Nhóm kiểm tra tỷ lệ giao dịch thành công trước khi mở rộng lại phạm vi.

~~~mermaid
flowchart TD
    A["Ứng dụng đánh giá feature flag"] --> B{"Provider có sẵn?"}
    B -->|Có| C["Nhận và xác minh revision mới"]
    C --> D["Áp dụng cấu hình đã xác minh"]
    B -->|Không| E{"LKG còn hợp lệ?"}
    E -->|Có| F["Dùng LKG trong thời hạn cho phép"]
    E -->|Không| G{"Có snapshot hợp lệ?"}
    G -->|Có| H["Nạp snapshot đã xác minh"]
    G -->|Không| I["Dùng default theo từng cờ"]
    F --> J["Quan sát trạng thái fallback"]
    H --> J
    I --> K["Từ chối thao tác không an toàn nếu cần"]
    K --> J
    D --> L["Theo dõi revision và hành vi"]
    J --> L
~~~

Ví dụ cho thấy ứng dụng không cần dừng toàn bộ chỉ vì control plane lỗi. Nó có thể tiếp tục với cấu hình đáng tin cậy trong giới hạn đã định, đồng thời từ chối những thao tác không thể thực hiện an toàn.

## 20. Những nhầm lẫn thường gặp

**“Provider lỗi thì mọi cờ nên mặc định false.”** Một số cờ tắt là an toàn, nhưng có cờ tắt sẽ loại bỏ cơ chế bảo vệ. Mặc định phải được xác định theo hậu quả của từng cờ.

**“Provider lỗi thì cứ dùng LKG vô thời hạn.”** Giá trị cũ có thể không còn an toàn, đặc biệt với kill switch hoặc quyền truy cập. LKG cần revision, timestamp và thời hạn tối đa.

**“Feature flag có thể thay thế authorization.”** Cờ điều khiển phát hành tính năng; backend vẫn phải xác minh quyền thực hiện hành động nhạy cảm.

**“Kill switch luôn hoạt động dù provider lỗi.”** Nếu chỉ có thể bật qua provider đang mất kết nối, kill switch có thể không dùng được. Cần đường khẩn cấp độc lập và được kiểm soát.

**“SDK lỗi thì có thể gọi provider trực tiếp trong request.”** Cách này có thể đưa dependency lỗi trở lại đường xử lý chính. Cần timeout, cache và fallback có giới hạn.

**“Mọi instance nhận cờ mới cùng lúc.”** Đồng bộ thường có độ trễ. Cần theo dõi revision trên từng instance và thiết kế tương thích trong giai đoạn chuyển tiếp.

**“Tắt cờ là rollback toàn bộ thay đổi.”** Tắt cờ không hoàn tác dữ liệu, giao dịch hoặc side effect đã xảy ra. Cần đánh giá trạng thái dữ liệu riêng.

**“Fallback không cần quan sát vì chỉ dùng khi hiếm khi lỗi.”** Khi fallback xảy ra, nhóm cần biết ứng dụng đang dùng giá trị nào, từ nguồn nào và trong bao lâu.

## 21. Checklist thiết kế safe default

Trước khi đưa feature flag vào production, nhóm nên xác nhận:

- Mục đích và loại cờ đã được ghi rõ chưa?
- Hành vi khi bật và tắt có được mô tả cụ thể không?
- Hậu quả nếu bật nhầm và tắt nhầm đã được đánh giá chưa?
- Default có được khai báo tường minh tại nơi đánh giá không?
- Cờ liên quan quyền hoặc bảo mật có cơ chế kiểm tra độc lập không?
- Provider có nằm trên đường xử lý đồng bộ của mỗi request không?
- SDK có local evaluation và cache phù hợp không?
- LKG có revision, timestamp và thời hạn tối đa không?
- Snapshot bootstrap có được xác minh nguồn gốc và schema không?
- Hành vi khi khởi động mà không có provider đã được xác định chưa?
- Hành vi khi provider lỗi trong lúc đang chạy đã được kiểm thử chưa?
- Kill switch có đường kích hoạt và xác minh độc lập không?
- Các instance có thể theo dõi revision và freshness không?
- Có metric/cảnh báo cho provider error, fallback source và stale config không?
- Provider phục hồi có quy trình đồng bộ và áp dụng cấu hình an toàn không?
- Việc tắt cờ có cần xử lý dữ liệu hoặc side effect đã phát sinh không?
- Có người chịu trách nhiệm cho vòng đời, xóa cờ cũ và audit không?

## 22. Kết nối safe default với vòng đời phát hành

Feature flag giúp triển khai artifact trước rồi mới mở hành vi mới theo từng bước. Lợi ích này chỉ có ý nghĩa khi ứng dụng có thể xử lý an toàn lúc hệ thống cờ chậm, mất kết nối hoặc trả cấu hình không hợp lệ.

Nhóm cần phân loại cờ, định nghĩa default theo rủi ro, giữ last-known-good có thời hạn, kiểm tra snapshot, theo dõi revision và thiết kế đường xử lý khẩn cấp. Trong lúc rollout, các instance phải thể hiện rõ chúng đang dùng giá trị từ provider, cache hay default. Khi provider phục hồi, cấu hình mới cần được xác minh và áp dụng có kiểm soát.

Safe default không chỉ là một giá trị boolean trong code. Đó là quyết định nghiệp vụ có thể kiểm chứng về cách hệ thống tiếp tục phục vụ, suy giảm hoặc từ chối thao tác khi control plane không sẵn sàng. Khi quyết định này được thiết kế và kiểm thử trước, nhóm có thể tách deployment khỏi release mà vẫn giữ hành vi production an toàn.

