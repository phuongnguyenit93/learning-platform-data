# Đánh đổi bảo mật với hiệu năng

> **Chương:** Security by design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Mục tiêu:** Vận dụng các nguyên tắc thiết kế an toàn như đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; đánh giá quyết định kiến trúc trước khi triển khai, đặc biệt khi biện pháp bảo mật ảnh hưởng đến độ trễ, thông lượng và tài nguyên.

## 1. Vì sao bảo mật và hiệu năng thường tạo ra đánh đổi?

Hầu hết kiểm soát bảo mật đều sử dụng một phần tài nguyên hệ thống: xác thực cần xử lý thông tin định danh; kiểm tra quyền cần đọc chính sách; mã hóa cần tính toán; kiểm tra tệp có thể cần CPU và I/O; ghi nhật ký kiểm toán cần lưu trữ. Nếu đặt kiểm soát sai vị trí hoặc triển khai một cách tốn kém, hệ thống có thể chậm, quá tải hoặc khó sử dụng. Ngược lại, loại bỏ kiểm soát để tăng tốc có thể tạo ra đường truy cập trái phép hoặc làm tăng thiệt hại khi một thành phần bị xâm nhập.

**Security by design** yêu cầu đưa cả mục tiêu bảo mật lẫn yêu cầu hiệu năng vào quyết định kiến trúc từ sớm. Câu hỏi phù hợp không phải “bật bảo mật thì có chậm không?”, mà là:

> Kiểm soát này chống lại rủi ro gì, chi phí đo được là bao nhiêu, và có cách nào đạt cùng mục tiêu bảo vệ với độ trễ hoặc mức sử dụng tài nguyên thấp hơn?

Đánh đổi cần xét cả **hiệu năng ở tải bình thường**, **hành vi khi chịu tải cao** và **khả năng hệ thống tự bảo vệ dưới lưu lượng bất thường hoặc độc hại**. Một API phản hồi rất nhanh ở trạng thái nhàn rỗi nhưng hết tài nguyên khi bị gửi nhiều yêu cầu xác thực thất bại không phải là thiết kế hiệu quả.

Sau bài học, người học có thể:

1. Xác định nơi phát sinh chi phí bảo mật trong luồng yêu cầu và phân biệt chi phí đó với nút thắt kiến trúc.
2. Định nghĩa các yêu cầu bảo mật phải được giữ vững cùng mục tiêu đo lường hiệu năng.
3. Đề xuất cách tối ưu như dùng lại kết nối, giảm truy vấn dư thừa, giới hạn tài nguyên và xử lý bất đồng bộ mà không làm mất kiểm tra quyền.
4. Phân tích đánh đổi giữa tốc độ, tính cập nhật của quyền, tính sẵn sàng và mức độ bảo vệ dữ liệu.
5. Ghi nhận quyết định thiết kế có căn cứ, rủi ro còn lại và tiêu chí kiểm chứng.

## 2. Đo điều gì trước khi ra quyết định?

Không thể đánh giá một đánh đổi nếu chỉ dùng những nhận xét như “mã hóa khá chậm” hoặc “bộ nhớ đệm nhanh hơn”. Trước tiên cần mô tả tải đại diện và xác định các số đo phù hợp.

| Khía cạnh | Chỉ số thường dùng | Câu hỏi cần trả lời |
|---|---|---|
| **Độ trễ (latency)** | p50, p95, p99 thời gian phản hồi đầu cuối | Bao nhiêu yêu cầu chậm vượt mức người dùng chấp nhận, kể cả khi qua nhiều bước bảo mật? |
| **Thông lượng (throughput)** | Số yêu cầu/tác vụ hoàn thành mỗi giây | Khi tăng lưu lượng, hệ thống có còn thực hiện đủ các kiểm soát không? |
| **Mức tiêu thụ tài nguyên** | CPU, bộ nhớ, số kết nối, I/O, băng thông | Kiểm soát nào tạo ra áp lực chính? Có giới hạn hoặc cách tái sử dụng tài nguyên không? |
| **Tải tăng đột biến** | Hàng đợi, timeout, yêu cầu bị từ chối, thời gian phục hồi | Hệ thống có suy giảm có kiểm soát hay mất khả năng bảo vệ? |
| **Tính đúng đắn bảo mật** | Số lần cho phép/từ chối sai, độ trễ thu hồi quyền, tính toàn vẹn nhật ký | Tối ưu hóa có làm yếu quy tắc truy cập hoặc khả năng điều tra không? |
| **Khả dụng** | Tỷ lệ thành công, thời gian gián đoạn, số yêu cầu bị giới hạn | Kiểm soát bảo mật ảnh hưởng thế nào đến người dùng hợp lệ? |

**Phân vị không phải số trung bình.** p95 = 250 ms nghĩa là khoảng 95% số yêu cầu đo được có độ trễ không vượt 250 ms trong tập mẫu đang xét. Không được lấy p95 của từng thành phần rồi cộng để khẳng định đó là p95 đầu cuối; phải đo cả luồng yêu cầu.

Ví dụ, một dịch vụ đọc tài liệu nội bộ có thể đặt mục tiêu thiết kế giả định:

- Với **800 yêu cầu/giây** và phân bố truy cập đại diện: p95 đầu cuối **không quá 250 ms**, p99 **không quá 450 ms**.
- Mỗi lần đọc tài liệu phải xác thực danh tính và kiểm tra quyền trên **đúng tài liệu được yêu cầu**.
- Không tiết lộ tài liệu khi dịch vụ kiểm tra quyền không phản hồi hoặc kết quả quyền không xác định.
- Quyền truy cập quản trị bị thu hồi phải có hiệu lực ở những thao tác nhạy cảm theo yêu cầu nghiệp vụ; cơ chế cache không được mặc nhiên cho phép truy cập bằng quyền đã hết hiệu lực.

Các con số là **giả định phục vụ bài học**, không phải chuẩn hiệu năng chung cho mọi hệ thống. Chọn SLO phải dựa trên nhu cầu nghiệp vụ, thực tế tải và mức độ rủi ro.

Ở đây, yêu cầu kiểm tra quyền và xử lý khi không xác định quyền là **bất biến bảo mật**: các phương án tối ưu vẫn phải giữ chúng. Nếu một phương án nhanh hơn vì bỏ kiểm tra quyền, nó không đáp ứng cùng bài toán thiết kế và không thể so sánh như một cải tiến tương đương.

## 3. Các nguồn chi phí bảo mật thường gặp

### 3.1. Xác thực, phân quyền và truy xuất chính sách

Một yêu cầu có thể phải xác minh phiên/token, xác định người gọi, tra cứu quyền với tài nguyên và áp dụng chính sách theo vai trò hoặc thuộc tính. Gọi đến dịch vụ chính sách từ xa ở từng lớp và lặp lại nhiều lần có thể làm tăng độ trễ, đặc biệt ở kiến trúc có nhiều dịch vụ.

**Hướng tối ưu hợp lý:**

- Xác minh danh tính tại nơi phù hợp và chuyển ngữ cảnh đã được bảo vệ giữa các thành phần; không tin các header danh tính do client tự đặt.
- Tránh truy vấn trùng lặp, tạo chỉ mục phù hợp cho đường truy cập chính sách, gom các phép kiểm tra liên quan khi vẫn giữ đúng ngữ nghĩa quyền.
- Dùng bộ nhớ đệm có khóa rõ ràng theo **chủ thể, tài nguyên, hành động và ngữ cảnh chính sách**; xác định thời gian sống, cách vô hiệu hóa và giới hạn thông tin lưu.
- Với thao tác đặc biệt nhạy cảm, cân nhắc kiểm tra trạng thái quyền hiện hành tại nguồn có thẩm quyền thay vì dùng quyết định cache có thể đã cũ.

**Không nên tối ưu bằng cách:** xem token hợp lệ là tương đương với có quyền đọc mọi tài nguyên; sử dụng kết quả `allow` của người A cho người B; hoặc bỏ kiểm tra quyền ở API vì giao diện đã ẩn nút thao tác.

### 3.2. Mã hóa và kênh truyền tin cậy

TLS và các cơ chế mã hóa có chi phí xử lý, bắt tay, quản lý khóa và bộ nhớ. Chi phí dễ tăng khi một yêu cầu đi qua quá nhiều dịch vụ, liên tục mở kết nối mới hoặc thực hiện các thao tác KMS không cần thiết ở đường xử lý nóng.

**Hướng tối ưu hợp lý:**

- Tái sử dụng kết nối an toàn qua connection pooling, HTTP/2 hoặc cơ chế multiplexing phù hợp; dùng cơ chế khôi phục phiên TLS khi được hỗ trợ và cấu hình an toàn.
- Giảm số lượt gọi giữa các dịch vụ, gom các tác vụ phù hợp hoặc bố trí lại luồng dữ liệu.
- Dùng triển khai mật mã đã được kiểm chứng và khả năng tăng tốc phần cứng được hỗ trợ; đo hiệu quả trong môi trường triển khai thật.
- Xem xét envelope encryption, vòng đời khóa và cách cache vật liệu khóa **theo chính sách bảo mật rõ ràng**; cân nhắc rủi ro lộ khóa, quyền giải mã và thu hồi.

**Không nên tối ưu bằng cách:** tắt TLS, bỏ xác thực chứng chỉ, dùng thuật toán lỗi thời, lưu khóa lâu vô hạn hoặc truyền bí mật qua kênh không được bảo vệ. Cần đo để biết chi phí nằm ở bắt tay/kết nối, số lần gọi hay bản thân phép mã hóa.

### 3.3. Xác thực dữ liệu, phân tích nội dung và kiểm tra tệp

Kiểm tra định dạng, kích thước, schema, chữ ký nội dung và mã độc có thể tiêu tốn CPU, bộ nhớ hoặc thời gian chờ. Dữ liệu người dùng gửi vào thường phải được xem là **không đáng tin** tại ranh giới tiếp nhận, kể cả khi đã kiểm tra trên giao diện.

**Hướng tối ưu hợp lý:**

- Kiểm tra sớm các điều kiện rẻ và có thể từ chối ngay: kích thước, số lượng, giới hạn thời gian, cấu trúc bắt buộc.
- Giới hạn đồng thời, bộ nhớ, CPU và thời gian xử lý cho tệp phức tạp; tách thành phần phân tích khỏi dịch vụ mang quyền cao.
- Với tác vụ tốn thời gian, nhận tệp vào **vùng cách ly**, kiểm tra bất đồng bộ và chỉ chuyển sang trạng thái phát hành khi đủ điều kiện.

**Không nên tối ưu bằng cách:** cho phép tải tệp chưa kiểm tra theo đường phát hành, bỏ qua giới hạn đầu vào hoặc cho rằng worker quét tệp sẽ phát hiện mọi nội dung độc hại.

### 3.4. Nhật ký kiểm toán và giám sát

Ghi sự kiện đồng bộ trên mọi bước có thể làm tăng độ trễ và I/O. Tuy nhiên, bỏ các sự kiện quan trọng có thể khiến sự cố không thể truy vết. Tác vụ ghi log còn có nguy cơ tự gây nghẽn tài nguyên hoặc vô tình lưu bí mật.

**Hướng tối ưu hợp lý:**

- Phân loại sự kiện bắt buộc phải lưu bền vững và sự kiện quan sát thông thường.
- Dùng hàng đợi giới hạn, batch, xử lý bất đồng bộ và đường ghi bền vững phù hợp với yêu cầu; bảo vệ tính toàn vẹn và quyền truy cập log.
- Xác định rõ khi hàng đợi đầy, kho log lỗi hoặc kết nối mất: yêu cầu nào phải bị chặn, yêu cầu nào vẫn có thể tiếp tục và cảnh báo nào phải phát ra.
- Chỉ ghi dữ liệu cần thiết, tránh token, mật khẩu và nội dung nhạy cảm không cần thiết.

Một thao tác yêu cầu **bằng chứng kiểm toán bắt buộc trước khi thành công** không thể đơn giản chuyển toàn bộ việc ghi sang hàng đợi có thể mất dữ liệu để lấy hiệu năng. Đó là thay đổi đặc tính bảo mật, không chỉ thay đổi cách triển khai.

### 3.5. Giới hạn lưu lượng, chống lạm dụng và cô lập tài nguyên

Rate limiting, quota, timeout, giới hạn đồng thời và phân tách tài nguyên có thể làm giảm lượng yêu cầu hoàn thành trong một khoảng thời gian. Nhưng khi chịu tấn công, các biện pháp này giúp tránh cạn kiệt toàn bộ CPU, kết nối, bộ nhớ hoặc hàng đợi.

Thiết kế phải chọn khóa giới hạn thích hợp (theo người dùng, khóa API, tenant, địa chỉ mạng hoặc kết hợp), tránh để một người dùng hợp lệ chịu phạt vì dùng chung IP với người khác. Cần xác định giới hạn riêng cho đăng nhập, API đắt tài nguyên, thao tác quản trị và các luồng thường; phản hồi có thể hướng dẫn thử lại nhưng không tiết lộ trạng thái nhạy cảm.

## 4. Bốn nguyên tắc bảo mật chi phối quyết định hiệu năng

| Nguyên tắc | Cám dỗ khi tối ưu hiệu năng | Quyết định thiết kế đúng hướng |
|---|---|---|
| **Đặc quyền tối thiểu** | Cấp quyền đọc rộng cho một service để giảm số lần kiểm tra. | Giữ quyền hẹp; giảm số lần gọi dư thừa bằng tối ưu dữ liệu, batch hoặc cấu trúc dịch vụ. |
| **Mặc định an toàn** | Bật công khai tài nguyên mới để tránh kiểm tra chia sẻ. | Mặc định riêng tư; thiết kế cấp quyền rõ ràng, sử dụng cache đúng phạm vi và kiểm chứng thu hồi. |
| **Phòng vệ chiều sâu** | Bỏ kiểm tra quyền ở tầng dữ liệu vì gateway đã xác thực. | Phân biệt xác thực và ủy quyền theo đối tượng; giữ lớp kiểm soát độc lập có giá trị bảo vệ trước xâm nhập. |
| **Xử lý lỗi an toàn** | Khi policy service timeout thì cho truy cập để đạt SLO. | Từ chối thao tác cần xác định quyền, trả trạng thái lỗi có thể theo dõi; tăng độ sẵn sàng cho dịch vụ chính sách bằng cách phù hợp. |

Một nguyên tắc hỗ trợ trực tiếp hiệu năng là **giảm bề mặt tấn công**: bỏ endpoint không dùng, loại bỏ định dạng đầu vào không cần, đóng cổng quản trị ngoài phạm vi và giảm số dịch vụ phụ thuộc có thể đồng thời giảm tải hệ thống. Trường hợp này có thể cải thiện cả bảo mật lẫn hiệu năng.

Tuy nhiên, không phải mọi yêu cầu đều có một giải pháp “tốt hơn ở mọi mặt”. Chẳng hạn, TTL cache quyền dài giúp giảm truy vấn nhưng kéo dài khả năng dùng quyền đã bị thu hồi. Đây là rủi ro thực tế phải đo, phân loại theo thao tác và phê duyệt dựa trên yêu cầu nghiệp vụ.

## 5. Tình huống: API đọc tài liệu theo quyền từng người

Giả sử một ứng dụng doanh nghiệp cho phép người dùng xem tài liệu theo nhóm dự án. Người A không được đọc tài liệu của nhóm B. Mỗi tài liệu có thể đổi người sở hữu hoặc bị thu hồi quyền; hệ thống có một dịch vụ chính sách chuyên trách.

```mermaid
flowchart TD
    U["Người dùng / client"] --> G["API Gateway: xác thực, giới hạn lưu lượng"]
    G --> D["Document API"]
    D --> P{"Có quyền đọc tài liệu này?"}
    P -->|"Chưa biết / thiếu dữ liệu / lỗi"| X["Từ chối và ghi nhận lỗi"]
    P -->|"Không"| N["Từ chối truy cập"]
    P -->|"Có"| S["Đọc từ kho dữ liệu theo quyền dịch vụ"]
    S --> R["Trả tài liệu"]
    subgraph C["Dịch vụ/nguồn chính sách có thẩm quyền"]
        Q["Quy tắc, phiên bản và trạng thái thu hồi"]
    end
    Q --> P
```

Sơ đồ mô tả điều kiện bảo mật, không buộc mọi hệ thống phải gọi dịch vụ chính sách qua mạng ở **mọi** yêu cầu. Quyết định quyền có thể được tối ưu hoặc tính cục bộ nếu tính đúng đắn, tính cập nhật và ranh giới tin cậy vẫn được đáp ứng.

### 5.1. So sánh phương án bằng số đo giả định

Nhóm phát triển dựng ba phương án trong cùng một môi trường và chạy cùng phân bố người dùng, tài liệu, tải nền và **800 yêu cầu/giây**:

| Phương án | Cách hoạt động | p95 đầu cuối | p99 đầu cuối | Vấn đề bảo mật |
|---|---|---:|---:|---|
| **A — Kiểm tra chính sách từ xa ở nhiều bước** | Mỗi bước xử lý truy vấn quyền riêng, có trùng lặp. | 285 ms | 520 ms | Kiểm tra đầy đủ nhưng vượt mục tiêu độ trễ. |
| **B — Cache quyết định `allow` trong 60 giây** | Không kiểm tra lại cho đến khi TTL hết; không có cơ chế vô hiệu hóa. | 225 ms | 405 ms | Quyền đã thu hồi có thể còn hiệu lực tới khoảng 60 giây; có thể không đáp ứng chính sách truy cập nhạy cảm. |
| **C — Giảm lần truy vấn và dùng lại kết nối** | Một lần kiểm tra quyền theo đối tượng ở điểm có thẩm quyền; loại bỏ truy vấn lặp, dùng pool kết nối và chỉ mục phù hợp. | 238 ms | 428 ms | Giữ yêu cầu từ chối khi quyền không xác định, cần xác minh bằng kiểm thử quyền và lỗi phụ thuộc. |

Các số liệu trên **hoàn toàn minh họa**, không phải kết quả benchmark của một sản phẩm. Mục tiêu thiết kế là p95 ≤ 250 ms và p99 ≤ 450 ms. Trong ví dụ, A vi phạm SLO; B đạt độ trễ nhưng cần giải quyết rủi ro thu hồi quyền; C đạt mục tiêu đo được mà vẫn duy trì các kiểm tra quyền đã nêu.

Từ A sang C, p95 giảm **47 ms** (khoảng **16,5%**) và p99 giảm **92 ms** (khoảng **17,7%**) trong bộ thử giả định. Không suy ra mức cải thiện tương tự ở tải khác, dữ liệu khác hoặc khi dịch vụ chính sách bị lỗi; cần đo lại trong các điều kiện đó.

**Bài học:** Không đánh đổi quyền truy cập lấy tốc độ khi vẫn còn cách tối ưu đường thực thi để giữ nguyên mục tiêu bảo vệ. Nếu vẫn phải sử dụng cache, cần thiết kế chính sách hết hạn, vô hiệu hóa, quyền của thao tác nhạy cảm và cách xử lý trạng thái cache lỗi.

### 5.2. Cache quyền: nhanh hơn nhưng kiểm soát tính cập nhật thế nào?

Một cache kiểm tra quyền dễ sai nếu khóa chỉ gồm `document_id`: người đầu tiên được phép đọc có thể làm người khác nhận lại kết quả `allow`. Ngay cả khi khóa đủ thành phần, cache vẫn có thể phục vụ quyền đã bị thu hồi.

Ví dụ một dạng khóa mang tính khái niệm:

```text
authorization_cache_key = (
    subject_id,       # danh tính thực sự đã xác thực
    resource_id,      # đúng đối tượng
    action,           # read / update / delete
    tenant_id,        # vùng phân tách dữ liệu
    policy_version    # phiên bản chính sách có liên quan
)
```

Khóa này chỉ minh họa **các chiều cần phân biệt**, không bảo đảm an toàn trong mọi mô hình. Nếu kết quả phụ thuộc vào trạng thái đối tượng, thời gian, quan hệ nhóm, địa điểm, thuộc tính phiên hoặc trạng thái thu hồi, cần đưa các yếu tố đó vào cách tính/kiểm chứng hoặc không cache quyết định ở nơi không thể đảm bảo tính đúng đắn.

Ba lựa chọn thường gặp:

1. **Không cache quyết định quyền:** Phù hợp khi cần dữ liệu quyền mới nhất và chi phí chấp nhận được; cần tránh lặp truy vấn vô ích.
2. **Cache có TTL và cơ chế vô hiệu hóa:** Có thể phù hợp với thao tác ít nhạy cảm nếu giới hạn quyền cũ được chấp nhận và sự kiện vô hiệu hóa có cơ chế theo dõi. Chỉ TTL không đủ nếu nghiệp vụ yêu cầu thu hồi ngay.
3. **Phân cấp theo độ nhạy cảm:** Có thể dùng cache phù hợp cho nội dung rủi ro thấp, nhưng thao tác thay đổi quyền, xuất dữ liệu nhạy cảm hoặc quản trị phải kiểm tra thêm tại nguồn có thẩm quyền.

Khi dịch vụ kiểm tra quyền hoặc trạng thái thu hồi không sẵn sàng, không được lấy một kết quả `allow` đã hết hiệu lực rồi coi như bằng chứng đủ điều kiện. Hành vi từ chối, thử lại, hiển thị lỗi hoặc hỗ trợ truy cập ngoại lệ phải được thiết kế, kiểm soát và ghi nhận riêng theo chính sách.

### 5.3. Giảm số chặng và tránh kiểm tra thừa

Một yêu cầu đi qua gateway, API, dịch vụ tài liệu, dịch vụ chính sách và cơ sở dữ liệu có thể phát sinh nhiều kết nối và nhiều vòng trao đổi. Việc gom các kiểm tra trong một lần truy vấn có kiểm soát, giảm số hop và tái sử dụng kết nối thường là hướng cần thử trước khi giảm số yêu cầu bảo mật.

Tuy nhiên, gateway xác thực chỉ chứng minh **ai đang gọi**, không tự động chứng minh **người đó có quyền với tài liệu X**. Nếu sau này dịch vụ tài liệu được gọi trực tiếp bởi một worker hoặc một API khác, thiết kế vẫn cần duy trì biên kiểm tra quyền thích hợp. Đây là lý do phải mô tả ranh giới tin cậy và các giả định khi đưa kết quả xác thực giữa các thành phần.

## 6. Khi hệ thống chịu tải cao hoặc phụ thuộc bị lỗi

Hiệu năng phải được đánh giá cả khi kẻ tấn công cố tình tiêu thụ tài nguyên. Một cơ chế bảo mật làm tăng chi phí xác thực hoặc giải mã đầu vào có thể trở thành điểm nghẽn nếu mọi yêu cầu độc hại đều đi tới đường xử lý đắt nhất.

| Tình huống | Cách ứng xử cần thiết kế | Điều cần kiểm chứng |
|---|---|---|
| Lượng đăng nhập sai tăng mạnh | Giới hạn tốc độ theo nhiều tín hiệu phù hợp; giữ tài nguyên cho người dùng hợp lệ; phản hồi không làm lộ tài khoản tồn tại hay không. | Không để một IP dùng chung làm khóa nhầm quá nhiều người hợp lệ; hệ thống ổn định khi tải tăng. |
| Dịch vụ chính sách timeout | Từ chối thao tác cần quyền chưa xác định, trả lỗi phù hợp, giới hạn timeout/retry, có cảnh báo. | Không có đường đi cho phép truy cập khi kiểm tra quyền lỗi hoặc trả kết quả thiếu. |
| Hàng đợi kiểm tra tệp đầy | Giới hạn nhận mới hoặc đưa về trạng thái chờ an toàn; tệp chưa đạt điều kiện không được phát hành. | Không thể tải tệp chưa được duyệt qua endpoint khác hoặc URL trực tiếp. |
| Cơ sở dữ liệu chậm | Pool kết nối có giới hạn, timeout và cô lập mức tiêu thụ của các tenant/tác vụ; không bỏ điều kiện lọc quyền để tăng tốc. | Kết quả không lẫn dữ liệu giữa tenant; trạng thái quá tải được giám sát. |
| Dịch vụ nhật ký kiểm toán lỗi | Theo phân loại sự kiện, quyết định từ trước hành động nào phải dừng và hành động nào được dùng hàng đợi bền vững/giảm tính năng không quan trọng. | Không mất bằng chứng bắt buộc một cách âm thầm; không ghi lộ bí mật khi thử lại. |

Một cách tiếp cận hữu ích là **suy giảm có kiểm soát**: có thể giảm số gợi ý, trì hoãn tác vụ nền hoặc tạm ngừng thao tác nặng, trong khi vẫn giữ nguyên kiểm tra quyền và trạng thái riêng tư của dữ liệu. “Fail securely” không đồng nghĩa với không bao giờ có lỗi dịch vụ; nó đòi hỏi lỗi không biến thành quyền truy cập trái phép.

Giới hạn tài nguyên cũng phải được đặt ở đúng vị trí. Từ chối một yêu cầu quá lớn trước khi giải nén hoặc phân tích nội dung giúp giảm bề mặt tấn công và chi phí xử lý. Ngược lại, hàng đợi không giới hạn để “không mất yêu cầu” có thể làm tăng bộ nhớ đến lúc toàn bộ hệ thống dừng hoạt động.

## 7. Quy trình ra quyết định kiến trúc có căn cứ

Một quy trình review ngắn có thể dùng trước khi triển khai:

1. **Định nghĩa mục tiêu bảo vệ:** Ghi tài sản, tác nhân, luồng dữ liệu và ranh giới tin cậy. Nêu rõ điều gì không được phép xảy ra, ví dụ “người dùng không được đọc tài liệu của nhóm khác”.
2. **Định nghĩa tải và SLO:** Nêu loại yêu cầu, phân bố người dùng/tài nguyên, tải thường và tải đỉnh, p95/p99, thông lượng, giới hạn chi phí.
3. **Đo đường cơ sở:** Tạo số liệu cho luồng có đầy đủ kiểm soát cần thiết; thu thập trace, mức CPU/I/O và số lần gọi phụ thuộc. Không kết luận chỉ từ một phép đo trung bình.
4. **Tìm nguồn chi phí thật:** Phân biệt CPU mã hóa, số kết nối, hop mạng, truy vấn quyền, I/O kiểm toán, lock tranh chấp hoặc dữ liệu không tối ưu.
5. **Đề xuất phương án:** Ưu tiên bỏ công việc lặp lại, giảm bề mặt tấn công, giới hạn tài nguyên, tối ưu dữ liệu và tách công việc có thể xử lý bất đồng bộ.
6. **Đánh giá rủi ro mới:** Mỗi phương án thay đổi tính cập nhật của quyền, phạm vi bí mật, trạng thái lỗi, khả năng lạm dụng hoặc cách audit như thế nào?
7. **Thử nghiệm đại diện:** Đo đầu cuối với cùng tải và điều kiện dữ liệu; kiểm thử truy cập trái phép, thu hồi quyền, lỗi phụ thuộc, cache lỗi và quá tải.
8. **Ghi quyết định và rủi ro còn lại:** Chốt phương án, lý do, số đo, giới hạn hiệu lực, người chịu trách nhiệm, kế hoạch theo dõi sau khi vận hành.

### Mẫu bản ghi quyết định (ADR rút gọn)

| Trường | Ví dụ áp dụng cho Document API |
|---|---|
| **Vấn đề** | p95 khi kiểm tra quyền và đọc tài liệu vượt mục tiêu 250 ms dưới tải đại diện. |
| **Bất biến bảo mật** | Mọi lượt đọc phải được cho phép với đúng người, hành động, tài liệu và tenant; kết quả không xác định phải bị từ chối. |
| **Phương án** | A: Truy vấn quyền lặp; B: cache `allow` 60 giây; C: bỏ truy vấn dư, tối ưu chỉ mục và kết nối. |
| **Quyết định** | Chọn C dựa trên số đo và yêu cầu thu hồi quyền. |
| **Đánh đổi** | Phải duy trì pool và chỉ mục; cần thử lỗi dịch vụ chính sách và trường hợp di chuyển tài liệu giữa tenant. |
| **Bằng chứng trước phát hành** | Benchmark tải thường/đỉnh, kiểm thử chéo tenant, thu hồi quyền, timeout, giả mạo header danh tính. |
| **Rủi ro còn lại** | Nếu nguồn chính sách lỗi, người dùng hợp lệ có thể tạm không truy cập được; cần cảnh báo và cải thiện tính sẵn sàng. |
| **Theo dõi** | p95/p99, lỗi kiểm tra quyền, tỷ lệ cache (nếu có), thời gian thu hồi, tỷ lệ từ chối, mức sử dụng tài nguyên. |

Không có “chi phí bảo mật cố định” áp dụng cho mọi dự án. Khi tải, cấu trúc dữ liệu, số lượng dịch vụ hoặc yêu cầu thu hồi quyền thay đổi, cần đo lại và cập nhật quyết định. Tăng hiệu năng bằng một thay đổi kiến trúc phải được xác nhận cả về **độ trễ/khả năng chịu tải** và **tính đúng đắn bảo mật**.

## 8. Những lỗi tư duy thường gặp

| Nhận định dễ gây sai lầm | Vì sao sai? | Cách đặt câu hỏi đúng hơn |
|---|---|---|
| “TLS chậm nên giao tiếp nội bộ không cần TLS.” | Mạng nội bộ vẫn có ranh giới tin cậy và nguy cơ bị nghe lén/giả mạo; nguyên nhân chậm có thể là mở kết nối lặp lại. | Đã đo chi phí bắt tay và tối ưu tái sử dụng kết nối chưa? |
| “Đã xác thực ở gateway thì không cần phân quyền ở dịch vụ.” | Xác thực không bảo đảm quyền với đối tượng; nhiều đường gọi có thể bỏ qua gateway. | Bước nào kiểm tra chủ thể, hành động và tài nguyên? |
| “Cache mọi quyết định quyền sẽ nhanh hơn.” | Quyết định có thể sai người, sai ngữ cảnh hoặc không kịp thu hồi. | Khóa cache, độ tươi và cơ chế vô hiệu hóa được bảo đảm ra sao? |
| “Khi hệ thống xác thực lỗi, cứ cho đi qua để giữ uptime.” | Biến sự cố phụ thuộc thành lỗ hổng truy cập. | Làm sao từ chối an toàn, giữ tính sẵn sàng của dịch vụ xác thực và thông báo lỗi đúng? |
| “Ghi log bất đồng bộ luôn an toàn.” | Hàng đợi có thể mất sự kiện bắt buộc hoặc tích tụ không giới hạn. | Có yêu cầu ghi bền vững nào trước khi hoàn tất giao dịch không? |
| “Chỉ cần đo thời gian phản hồi trung bình.” | Giá trị trung bình che khuất yêu cầu rất chậm và sự cố khi tải đỉnh. | p95, p99, tỷ lệ lỗi và tiêu thụ tài nguyên biến động thế nào? |
| “Bỏ kiểm tra đầu vào giúp tăng throughput.” | Dữ liệu bất thường có thể làm cạn tài nguyên hoặc gây lỗi an toàn; kiểm tra sớm thường tránh chi phí lớn hơn về sau. | Điều kiện nào có thể từ chối sớm và giới hạn tài nguyên trước khi xử lý sâu? |

## 9. Bài tập áp dụng

**Tình huống:** Một API xuất báo cáo chứa dữ liệu khách hàng cần đạt p95 dưới 500 ms ở tải thường. Báo cáo hiện có p95 là 640 ms. Đội phát triển đề xuất một trong ba cách:

- **Phương án 1:** Bỏ kiểm tra quyền truy cập theo khách hàng, chỉ xác thực người gọi một lần tại gateway.
- **Phương án 2:** Tạo file báo cáo bất đồng bộ, giữ file ở kho riêng và chỉ phát hành đường tải sau khi kiểm tra quyền theo người dùng, khách hàng và phạm vi dữ liệu.
- **Phương án 3:** Cache sẵn liên kết tải công khai trong 24 giờ để tránh kiểm tra quyền ở mọi lượt tải.

Hãy trả lời:

1. Với mỗi phương án, rủi ro truy cập trái phép và các ranh giới tin cậy quan trọng là gì?
2. Nếu chọn phương án 2, cần bảo vệ file đang chờ xử lý, kết quả xuất và URL tải theo những điều kiện nào?
3. Khi worker tạo báo cáo lỗi hoặc người dùng bị thu hồi quyền trong thời gian chờ, hệ thống cần xử lý ra sao?
4. Cần đo những chỉ số nào để biết phương án mới vừa an toàn vừa đáp ứng SLO?

**Gợi ý phân tích:**

- Phương án 1 đánh đồng xác thực với ủy quyền theo đối tượng; nếu người gọi đã đăng nhập nhưng không được xem khách hàng đó, lỗ hổng vẫn tồn tại.
- Phương án 3 làm tăng nguy cơ phát tán dữ liệu qua URL và khó xử lý thu hồi; liên kết công khai 24 giờ không đương nhiên an toàn vì API xuất báo cáo đã từng kiểm tra quyền.
- Phương án 2 có thể giảm độ trễ **phản hồi nhận yêu cầu**, nhưng thời gian báo cáo sẵn sàng phải được đo riêng. Cần kiểm tra quyền lúc tạo và khi tải, ràng buộc đường tải theo chủ thể/đối tượng/thời hạn phù hợp, cách ly kết quả và không phát hành file lỗi. Khi quyền bị thu hồi, không được tiếp tục cấp quyền tải dựa trên quyết định cũ.
- Số đo cần có: độ trễ trả lời nhận tác vụ, thời gian hoàn tất, p95/p99 từng hành trình, throughput, CPU/I/O, độ sâu hàng đợi, tỷ lệ lỗi, hiệu lực thu hồi và các ca kiểm thử truy cập chéo.

## 10. Checklist trước khi chấp nhận một tối ưu hóa

- [ ] Đã nêu rủi ro, tài sản, chủ thể và ranh giới tin cậy mà biện pháp bảo mật đang bảo vệ?
- [ ] Đã phân biệt xác thực với kiểm tra quyền theo tài nguyên, hành động và ngữ cảnh?
- [ ] Có SLO, tải đại diện, số liệu đo đường cơ sở và số liệu sau thay đổi?
- [ ] Tối ưu hóa có giữ mặc định từ chối, quyền tối thiểu và kiểm soát độc lập cần thiết?
- [ ] Cache, hàng đợi, tác vụ bất đồng bộ và cơ chế retry có chính sách hết hạn, thu hồi và lỗi rõ ràng?
- [ ] Dịch vụ có giới hạn kết nối, bộ nhớ, đồng thời, timeout và tốc độ phù hợp với tải bất thường?
- [ ] Đã kiểm thử khi phụ thuộc không sẵn sàng, dữ liệu đầu vào bất thường, người dùng bị thu hồi quyền và lưu lượng tăng mạnh?
- [ ] Đã kiểm chứng các sự kiện kiểm toán bắt buộc còn được lưu đầy đủ và không rò rỉ thông tin?
- [ ] Đã ghi nhận quyết định, đánh đổi, rủi ro còn lại và chỉ số theo dõi sau triển khai?

**Điểm cần nhớ:** Đánh đổi bảo mật với hiệu năng là hoạt động ra quyết định kiến trúc dựa trên **rủi ro và bằng chứng đo lường**. Cần cố gắng giảm chi phí không cần thiết của cách triển khai, đồng thời chứng minh rằng hệ thống vẫn đáp ứng các bất biến bảo mật và xử lý lỗi an toàn. Đây là nền tảng để tiếp tục đánh giá kiến trúc, giảm bề mặt tấn công và xác minh quyết định trước khi đưa hệ thống vào vận hành.
