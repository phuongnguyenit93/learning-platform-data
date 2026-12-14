# Kiểm thử phi chức năng: các đặc tính chất lượng cần đánh giá

Một hệ thống đặt vé có thể thực hiện đúng các chức năng: tìm chuyến, chọn ghế, thanh toán và phát hành vé. Tuy nhiên, nếu trang tìm chuyến mất 20 giây vào giờ cao điểm, khách không thể hoàn tất thao tác bằng bàn phím, dữ liệu vé bị lộ giữa hai tài khoản hoặc hệ thống mất nhiều giờ mới phục hồi sau sự cố, sản phẩm vẫn chưa đạt chất lượng mà người dùng và doanh nghiệp cần.

Những vấn đề này liên quan đến **đặc tính chất lượng** của sản phẩm. **Kiểm thử phi chức năng (non-functional testing)** đánh giá cách hệ thống hoạt động và mức độ đáp ứng các thuộc tính chất lượng như hiệu năng, bảo mật, độ tin cậy, khả năng sử dụng, tương thích và khả năng phục hồi. Nó giúp trả lời các câu hỏi như: hệ thống nhanh đến đâu trong điều kiện tải xác định, dữ liệu được bảo vệ thế nào, người dùng có hoàn thành tác vụ dễ dàng không và hệ thống phản ứng ra sao khi một dịch vụ gặp lỗi.

Bài học thuộc chương **Các loại kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Người học sẽ biết cách phân biệt yêu cầu chức năng và phi chức năng, chuyển đặc tính chất lượng thành tiêu chí có thể đánh giá, chọn loại kiểm thử phù hợp, chuẩn bị môi trường và dữ liệu đại diện, đo lường kết quả và ưu tiên theo rủi ro.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích kiểm thử phi chức năng và phân biệt nó với kiểm thử chức năng.
2. Nhận diện các đặc tính chất lượng thường cần đánh giá và hiểu ý nghĩa của chúng trong bối cảnh sử dụng.
3. Chuyển yêu cầu định tính như “nhanh”, “an toàn”, “dễ dùng” thành tiêu chí có điều kiện, phép đo và ngưỡng được phê duyệt.
4. Phân biệt các loại kiểm thử hiệu năng như load, stress, spike, endurance và scalability testing.
5. Xác định mục tiêu và phạm vi kiểm thử bảo mật, usability/accessibility, compatibility, reliability và recovery.
6. Chuẩn bị môi trường, dữ liệu, workload và công cụ quan sát phù hợp với phép thử.
7. Phân tích kết quả theo ngưỡng, phân phối, rủi ro và giới hạn của môi trường.
8. Lập báo cáo và ma trận bao phủ đặc tính chất lượng để hỗ trợ quyết định phát hành.

## 2. Kiểm thử phi chức năng là gì?

**Kiểm thử phi chức năng** đánh giá các thuộc tính chất lượng và các ràng buộc vận hành của hệ thống. Tùy thuộc vào yêu cầu, nó có thể đo lường hoặc quan sát:

- Hệ thống phản hồi nhanh và ổn định đến mức nào.
- Hệ thống phục vụ được bao nhiêu người dùng hoặc giao dịch trong một khoảng thời gian.
- Hệ thống bảo vệ dữ liệu và ngăn truy cập trái quyền ra sao.
- Người dùng có thể học, hiểu và hoàn thành tác vụ dễ dàng không.
- Hệ thống hoạt động nhất quán trên các thiết bị, trình duyệt và môi trường được hỗ trợ không.
- Hệ thống có tiếp tục hoặc phục hồi được khi thành phần lỗi không.
- Hệ thống có thể cài đặt, cấu hình, bảo trì và mở rộng theo nhu cầu không.

Từ “phi chức năng” không có nghĩa là không quan trọng hoặc không thể kiểm thử. Các thuộc tính này thường ảnh hưởng trực tiếp đến khả năng sử dụng, chi phí vận hành, uy tín và rủi ro của sản phẩm.

### 2.1. Phân biệt kiểm thử chức năng và phi chức năng

| Góc nhìn | Kiểm thử chức năng (functional testing) | Kiểm thử phi chức năng (non-functional testing) |
|---|---|---|
| Câu hỏi chính | Hệ thống làm đúng việc cần làm không? | Hệ thống thực hiện và vận hành tốt đến mức nào? |
| Căn cứ | Quy tắc nghiệp vụ, yêu cầu hành vi, API contract | Yêu cầu chất lượng, SLO/SLA, tiêu chuẩn, bối cảnh sử dụng |
| Ví dụ đặt vé | Khách chọn ghế và thanh toán thành công | Tìm chuyến phản hồi trong ngưỡng, dữ liệu vé được bảo vệ |
| Kết quả | Đúng/sai theo hành vi và trạng thái mong đợi | Đạt/ngưỡng/chất lượng theo phép đo hoặc tiêu chí đánh giá |
| Kỹ thuật | Test case, decision table, state transition, E2E | Performance, security, usability, compatibility, resilience |

Hai nhóm thường giao nhau. Ví dụ, khi kiểm tra thanh toán retry, nhóm vừa xác minh chức năng idempotency vừa đánh giá độ tin cậy khi mạng gián đoạn. Phân loại phụ thuộc vào **mục tiêu và thuộc tính đang đánh giá**, không chỉ vào công cụ hoặc màn hình được dùng.

### 2.2. Ví dụ một chức năng có nhiều thuộc tính chất lượng

Với chức năng tìm chuyến:

- **Chức năng:** trả về các chuyến phù hợp với ga đi, ga đến và ngày đã nhập.
- **Hiệu năng:** trả kết quả trong thời gian yêu cầu ở mức tải đã xác định.
- **Khả dụng:** thông tin bộ lọc, trạng thái đang tải và lỗi dễ hiểu.
- **Tương thích:** hoạt động trên thiết bị/trình duyệt nằm trong ma trận hỗ trợ.
- **Bảo mật:** không tiết lộ dữ liệu tìm kiếm hoặc thông tin cá nhân ngoài quyền.
- **Độ tin cậy:** không trả dữ liệu sai hoặc mất kết nối không được xử lý khi một dịch vụ phụ thuộc gặp lỗi.

Một bộ test chỉ xác minh danh sách chuyến đúng chưa đủ để kết luận chức năng đạt mọi yêu cầu chất lượng.

## 3. Đặc tính chất lượng và cách chuyển thành tiêu chí kiểm thử

Đặc tính chất lượng là thuộc tính của sản phẩm có ý nghĩa với người dùng, chủ sở hữu hoặc vận hành. Một yêu cầu chất lượng hữu ích cần mô tả **bối cảnh, điều kiện, phép đo/quan sát và mức chấp nhận**.

### 3.1. Công thức viết một tiêu chí có thể kiểm chứng

Một mẫu đơn giản:

> Trong **điều kiện/bối cảnh X**, khi **tác nhân hoặc workload Y** thực hiện **tác vụ Z**, hệ thống phải đạt **chỉ số/quan sát M** với **ngưỡng N**, được đo bằng **phương pháp P**.

Ví dụ:

> Trên môi trường performance đã chốt, khi tải tìm chuyến duy trì ở mức 100 request/giây trong 10 phút với dữ liệu đại diện, p95 thời gian phản hồi không vượt quá 2 giây và tỷ lệ lỗi không vượt ngưỡng được phê duyệt.

Ví dụ này tốt hơn câu “API tìm chuyến phải nhanh” vì nó xác định tải, thời gian, chỉ số và ngưỡng. Tuy nhiên, các con số chỉ có giá trị khi **chủ sở hữu sản phẩm/kiến trúc/vận hành phê duyệt**. Người kiểm thử không tự đặt ra SLO chỉ vì cần một con số để viết test.

### 3.2. Những yếu tố cần làm rõ

| Yếu tố | Câu hỏi |
|---|---|
| Người dùng/tác nhân | Ai chịu ảnh hưởng và vai trò nào được xét? |
| Tác vụ | Endpoint, hành trình hoặc hoạt động nào được đo? |
| Bối cảnh | Thiết bị, khu vực, mạng, giờ cao điểm hay môi trường nào? |
| Workload | Bao nhiêu người dùng đồng thời, request/giây, dữ liệu và thời gian? |
| Chỉ số | Đo latency, throughput, tỷ lệ lỗi, tỷ lệ hoàn thành, recovery time hay chỉ số nào? |
| Ngưỡng | Mức nào đạt, mức nào cảnh báo và mức nào không chấp nhận? |
| Phương pháp | Công cụ, mẫu, thời gian đo và cách loại trừ outlier ra sao? |
| Bằng chứng | Log, metric, trace, video, quan sát hoặc kết quả chuyên gia nào được lưu? |

### 3.3. Thuộc tính chất lượng thường gặp

| Đặc tính | Ý nghĩa | Ví dụ phép đánh giá |
|---|---|---|
| **Performance efficiency – Hiệu năng** | Thời gian phản hồi, thông lượng và tài nguyên sử dụng | p95 latency, throughput, CPU/memory ở workload xác định |
| **Security – Bảo mật** | Bảo vệ dữ liệu, chức năng và hệ thống trước truy cập/hành vi trái phép | Kiểm tra quyền, xác thực, session, dữ liệu nhạy cảm |
| **Reliability – Độ tin cậy** | Khả năng thực hiện đúng và duy trì dịch vụ trong thời gian/điều kiện xác định | Tỷ lệ lỗi, thời gian hoạt động, tính nhất quán và phục hồi |
| **Usability/interaction capability – Khả năng sử dụng và tương tác** | Mức dễ học, dễ hiểu, dễ thao tác và phù hợp người dùng | Tỷ lệ hoàn thành tác vụ, lỗi người dùng, thời gian và phản hồi |
| **Compatibility – Tương thích** | Khả năng hoạt động/chia sẻ môi trường với hệ thống, thiết bị và phần mềm khác | Ma trận trình duyệt, thiết bị, API và interoperability |
| **Maintainability – Khả năng bảo trì** | Mức dễ phân tích, sửa đổi, kiểm thử và phát triển tiếp | Review cấu trúc, static analysis, testability và thời gian thay đổi |
| **Flexibility/portability – Tính linh hoạt/khả chuyển** | Khả năng thích ứng với môi trường, cấu hình hoặc nhu cầu triển khai khác | Cài đặt trên môi trường hỗ trợ, thay đổi cấu hình, mở rộng |

Các mô hình chất lượng trong tiêu chuẩn có thể phân chia hoặc đặt tên đặc tính hơi khác nhau tùy phiên bản. Khi dự án tuyên bố tuân thủ một tiêu chuẩn cụ thể, cần dùng đúng phiên bản và định nghĩa trong test basis; bảng trên là khung học tập tổng quát, không thay thế tài liệu tiêu chuẩn.

## 4. Kiểm thử hiệu năng (performance testing)

Performance testing đánh giá thời gian phản hồi, thông lượng, khả năng xử lý tải và mức sử dụng tài nguyên của hệ thống. Mục tiêu không chỉ là làm cho một request nhanh mà còn hiểu hành vi của toàn hệ thống khi tải thay đổi.

### 4.1. Các chỉ số cơ bản

| Chỉ số | Ý nghĩa | Ví dụ |
|---|---|---|
| **Response time / latency** | Thời gian từ lúc gửi yêu cầu đến khi nhận phản hồi theo cách đo đã định | API tìm chuyến mất 1,4 giây |
| **Throughput** | Số request/giao dịch hoàn tất trong một đơn vị thời gian | 120 request/giây |
| **Concurrency** | Số tác vụ/request đang được xử lý đồng thời | 500 phiên đang hoạt động |
| **Error rate** | Tỷ lệ request hoặc giao dịch lỗi theo định nghĩa | 0,2% request lỗi |
| **Resource utilization** | Mức sử dụng CPU, RAM, I/O, network, connection pool | CPU trung bình và đỉnh |
| **Percentile** | Phân vị của phân phối thời gian phản hồi | p95 = 1,8 giây nghĩa là 95% mẫu không vượt quá 1,8 giây |

**Không chỉ nhìn giá trị trung bình.** Một hệ thống có average latency thấp vẫn có thể khiến một nhóm người dùng chờ rất lâu. p90, p95 hoặc p99 giúp quan sát phần đuôi phân phối. Cần ghi số mẫu, cách đo, warm-up, thời gian tải và các lỗi bị loại trừ.

### 4.2. Các loại kiểm thử hiệu năng

| Loại | Mục tiêu | Câu hỏi |
|---|---|---|
| **Load testing** | Đánh giá ở tải dự kiến hoặc tải mục tiêu | Ở mức tải thông thường/cao điểm đã định, hệ thống có đáp ứng ngưỡng không? |
| **Stress testing** | Tăng tải vượt mức dự kiến để tìm giới hạn và cách suy giảm | Khi quá tải, hệ thống từ chối có kiểm soát hay sụp đổ và mất dữ liệu? |
| **Spike testing** | Tạo tải tăng/giảm đột ngột | Hệ thống phản ứng ra sao khi lượng truy cập tăng nhanh? |
| **Endurance/soak testing** | Duy trì tải trong thời gian dài | Có rò rỉ bộ nhớ, cạn connection hoặc suy giảm dần không? |
| **Scalability testing** | Đánh giá khả năng tăng năng lực khi bổ sung tài nguyên | Thêm instance có cải thiện throughput và latency không? |
| **Volume testing** | Đánh giá với khối lượng dữ liệu lớn | Truy vấn, báo cáo và lưu trữ hoạt động ra sao khi dữ liệu tăng? |

Các loại này có thể kết hợp trong một chiến lược. Ví dụ, nhóm có thể chạy load test trước, sau đó tăng tải để tìm điểm bão hòa; tiếp theo chạy soak test để tìm suy giảm theo thời gian.

### 4.3. Thiết kế workload

Workload cần đại diện cho cách hệ thống được sử dụng:

- Tỷ lệ tác vụ tìm kiếm, xem chi tiết, giữ ghế và thanh toán.
- Số phiên đồng thời và tốc độ tạo phiên mới.
- Phân bố dữ liệu: chuyến phổ biến, giờ cao điểm, tài khoản mới/cũ.
- Thời gian ramp-up, thời gian duy trì và ramp-down.
- Think time giữa các thao tác nếu mô phỏng người dùng.
- Tỷ lệ thành công, lỗi dự kiến và hành vi retry.

Một bài test chỉ gửi một endpoint liên tục có thể hữu ích để tìm giới hạn endpoint đó, nhưng không đại diện đầy đủ hành trình người dùng nếu workload thực tế có nhiều thao tác và phụ thuộc.

### 4.4. Ví dụ tiêu chí hiệu năng cho tìm chuyến

Giả sử chủ sở hữu đã duyệt yêu cầu minh họa:

- Tải mục tiêu: 100 request tìm chuyến/giây.
- Thời gian duy trì: 10 phút sau warm-up.
- p95 response time: không quá 2 giây.
- Error rate: dưới ngưỡng đã xác định trong test basis.
- Môi trường: performance environment có cấu hình được ghi lại.

Test report cần lưu:

1. Build, cấu hình, số instance và tài nguyên.
2. Công cụ tạo tải, số virtual users và mô hình arrival rate.
3. Dataset, cache state và trạng thái dịch vụ phụ thuộc.
4. Thời gian warm-up, thời gian đo và số request.
5. p50/p95/p99, throughput, error rate và tài nguyên.
6. Log/trace để giải thích điểm nghẽn nếu có.

Nếu p95 đạt 1,7 giây nhưng error rate vượt ngưỡng, tiêu chí tổng thể vẫn chưa đạt. Không chọn một chỉ số đẹp để bỏ qua chỉ số bắt buộc khác.

### 4.5. Ví dụ kịch bản tải bằng k6

Đoạn minh họa sau mô phỏng tải đến một endpoint tìm chuyến. URL và dữ liệu là placeholder; cần thay bằng endpoint, token thử nghiệm và dữ liệu được cấp phép trong môi trường test. Không chạy tải này lên production nếu chưa có kế hoạch và quyền phù hợp.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    search_trips: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<2000'],
    http_req_failed: ['rate<0.01'],
  },
};

export default function () {
  const payload = JSON.stringify({
    origin: 'HCM',
    destination: 'DN',
    departureDate: '2027-06-01',
  });

  const response = http.post(
    'https://test.example.invalid/api/trips/search',
    payload,
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(response, {
    'status is successful': (r) => r.status === 200,
  });
}
~~~

Trong ví dụ, threshold 1% là giá trị minh họa để giải thích cách đặt ngưỡng; phải thay bằng tiêu chí được phê duyệt. Kịch bản constant-arrival-rate tạo tốc độ request mục tiêu, không đồng nghĩa có đúng 100 người dùng đang thao tác như con người. Khi mô phỏng phiên người dùng, cần chọn executor và think time phù hợp.

### 4.6. Diễn giải kết quả và tìm điểm nghẽn

Khi hiệu năng không đạt, đừng chỉ ghi “API chậm”. Hãy đối chiếu:

- Latency ở client, gateway và từng dịch vụ.
- CPU, memory, garbage collection, I/O và network.
- Connection pool, lock, queue depth và database query.
- Cache hit/miss và độ trễ dịch vụ ngoài.
- Tỷ lệ lỗi, timeout, retry và request bị loại.

Kết quả đo cho biết **điều gì xảy ra trong điều kiện test**; trace và metric giúp tìm nguyên nhân. Không suy ra nguyên nhân chỉ từ một biểu đồ p95.

## 5. Kiểm thử bảo mật (security testing)

Security testing đánh giá khả năng hệ thống bảo vệ thông tin, tài nguyên và chức năng trước truy cập hoặc hành vi không được phép. Mục tiêu là xác minh các kiểm soát bảo mật theo yêu cầu và phát hiện điểm yếu trong phạm vi được phép.

### 5.1. Những khía cạnh thường kiểm tra

- **Authentication – xác thực:** người dùng có chứng minh được danh tính theo chính sách không?
- **Authorization – phân quyền:** người dùng chỉ truy cập tài nguyên và thao tác được cấp không?
- **Session management – quản lý phiên:** phiên hết hạn, đăng xuất, thu hồi và đổi quyền được xử lý đúng không?
- **Data protection – bảo vệ dữ liệu:** dữ liệu nhạy cảm có được bảo vệ khi truyền, lưu và hiển thị không?
- **Input handling – xử lý đầu vào:** dữ liệu không tin cậy được kiểm tra, truy vấn và hiển thị an toàn không?
- **Audit/logging – ghi nhận:** sự kiện quan trọng có thể truy vết mà không lộ bí mật không?
- **Configuration – cấu hình:** chế độ debug, quyền mặc định, secret và dịch vụ không cần thiết có được kiểm soát không?
- **Abuse resistance – chống lạm dụng:** giới hạn request và quy tắc chống lạm dụng có hoạt động theo yêu cầu không?

### 5.2. Ví dụ test condition

| Test condition | Tiền điều kiện | Expected |
|---|---|---|
| Khách A truy cập vé của khách B | Hai tài khoản độc lập, mỗi tài khoản có vé thử | Request bị từ chối theo contract; không tiết lộ thông tin vé B |
| Token đã hết hạn | Có token thử hết hạn | Request truy cập dữ liệu bảo vệ bị từ chối |
| Người dùng thường gọi API quản trị | Tài khoản role user | Không thực hiện thao tác quản trị |
| Đăng xuất rồi dùng lại phiên | Phiên hợp lệ trước logout | Phiên bị vô hiệu theo chính sách |
| Dữ liệu bí mật trong log | Tạo giao dịch thử có dữ liệu nhạy cảm giả lập | Log không ghi secret/credential thô trái chính sách |

Chỉ ẩn nút trên giao diện không đủ chứng minh backend có phân quyền đúng. Test nên gọi trực tiếp API trong môi trường được phép và kiểm tra cả response lẫn dữ liệu không bị lộ.

### 5.3. Phạm vi và an toàn khi kiểm thử bảo mật

Security testing cần xác định rõ tài sản, môi trường, quyền, thời gian và phương pháp. Kiểm thử xâm nhập, fuzzing hoặc kiểm tra có thể gây tải/ghi dữ liệu phải nằm trong phạm vi được phê duyệt. Không thử trên hệ thống hoặc tài khoản không thuộc quyền kiểm tra.

Báo cáo nên mô tả điều kiện tái hiện, tài sản ảnh hưởng, bằng chứng đã che dữ liệu nhạy cảm, mức tác động và khuyến nghị xử lý. Không đưa mật khẩu, token, private key hoặc dữ liệu cá nhân thật vào report.

## 6. Kiểm thử khả năng sử dụng và tương tác (usability)

Usability testing đánh giá người dùng mục tiêu có thể học, hiểu và hoàn thành tác vụ hiệu quả, chính xác và với mức hài lòng phù hợp hay không. Phép thử thường kết hợp quan sát người dùng, phỏng vấn ngắn, đo thời gian/lỗi và phân tích điểm gây nhầm lẫn.

### 6.1. Những câu hỏi cần trả lời

- Người dùng có hiểu mục đích của từng bước không?
- Họ có tìm được chức năng cần dùng không?
- Nhãn, thông báo và trạng thái có dễ hiểu không?
- Khi mắc lỗi, họ có biết cách sửa và tiếp tục không?
- Họ có hoàn tất tác vụ mà không cần trợ giúp không?
- Tác vụ có hiệu quả với nhóm người dùng và bối cảnh đã xác định không?

### 6.2. Ví dụ với hành trình mua vé

Cho người dùng đại diện một nhiệm vụ: “Tìm chuyến vào ngày đã chọn, chọn ghế, thanh toán thử và tìm vé vừa mua”.

Có thể quan sát:

- Tỷ lệ hoàn thành tác vụ.
- Thời gian hoàn thành.
- Số lần chọn sai hoặc quay lại.
- Điểm người dùng dừng lâu hoặc cần trợ giúp.
- Khả năng hiểu giá, giờ khởi hành và trạng thái thanh toán.
- Nhận xét sau khi hoàn tất.

Không nên chỉ hỏi “bạn có thích giao diện không?”. Quan sát hành vi thực tế thường cho thấy vấn đề mà người tham gia không tự nêu.

### 6.3. Phân biệt usability test với UI automation

UI automation có thể kiểm tra một nút hoạt động, một trường hiển thị hoặc luồng thao tác theo script. Nó không tự đánh giá người dùng có hiểu nhãn, cảm thấy tin cậy hay biết phục hồi khi gặp lỗi hay không.

Usability testing thường cần người tham gia đại diện, nhiệm vụ, bối cảnh và phương pháp ghi nhận. Automation có thể bổ sung kiểm tra khả năng thao tác và hồi quy giao diện.

## 7. Kiểm thử khả năng tiếp cận (accessibility testing)

Accessibility testing đánh giá liệu người dùng với các khả năng và phương thức tương tác khác nhau có thể tiếp cận, hiểu và sử dụng sản phẩm hay không. Nó có liên quan đến usability nhưng có tiêu chí riêng về hỗ trợ công nghệ và rào cản truy cập.

Các khía cạnh thường xem xét:

- Điều hướng bằng bàn phím và thứ tự focus.
- Tên accessible, role và state của thành phần giao diện.
- Nhãn cho trường nhập liệu và thông báo lỗi.
- Độ tương phản và khả năng phóng to nội dung.
- Văn bản thay thế cho hình ảnh có ý nghĩa.
- Phụ đề/transcript cho nội dung âm thanh/video khi áp dụng.
- Hỗ trợ trình đọc màn hình và công nghệ hỗ trợ.
- Không chỉ dùng màu sắc để truyền đạt trạng thái.

### 7.1. Ví dụ test condition

| Điều kiện | Cách kiểm tra | Expected |
|---|---|---|
| Người dùng chỉ dùng bàn phím đặt vé | Tab, Shift+Tab, Enter, Space qua luồng | Focus nhìn thấy, thứ tự hợp lý và thao tác chính thực hiện được |
| Trường nhập ga bị lỗi | Để trống hoặc nhập giá trị không hợp lệ | Lỗi được liên kết với trường và có thông báo dễ hiểu |
| Thành phần chọn ghế | Dùng trình đọc màn hình | Tên, trạng thái trống/đã chọn/không khả dụng được công bố |
| Văn bản giờ khởi hành | Phóng to giao diện | Nội dung không bị cắt hoặc mất thông tin quan trọng |

Accessibility không nên chỉ được kiểm tra ở cuối dự án. Review thiết kế và component sớm giúp tránh tạo ra các rào cản khó sửa về sau.

## 8. Kiểm thử tương thích và khả năng tương tác (compatibility/interoperability)

Compatibility testing đánh giá sản phẩm hoạt động đúng trong các môi trường được hỗ trợ và không gây xung đột ngoài mong muốn. Interoperability tập trung vào khả năng trao đổi và phối hợp với hệ thống khác.

### 8.1. Ma trận tương thích

Các chiều có thể gồm:

- Hệ điều hành và phiên bản.
- Trình duyệt và phiên bản.
- Thiết bị, kích thước màn hình và độ phân giải.
- Ngôn ngữ, locale, định dạng ngày/giờ và tiền tệ.
- Cấu hình mạng và loại kết nối.
- Phiên bản API hoặc client.
- Hệ thống ngoài và contract tích hợp.

Không nhất thiết thử mọi tổ hợp. Chọn ma trận dựa trên nhóm người dùng, dữ liệu sử dụng, mức hỗ trợ chính thức và rủi ro. Ghi rõ tổ hợp đã thử và chưa thử.

### 8.2. Interoperability test

Ví dụ hệ thống đặt vé gửi yêu cầu sang cổng thanh toán:

- Kiểu dữ liệu, đơn vị tiền và mã tham chiếu đúng contract.
- Phản hồi thành công/thất bại được ánh xạ đúng.
- Timeout và callback được xử lý theo quy tắc.
- Phiên bản contract tương thích.
- Thông điệp lặp hoặc đến trễ không làm trạng thái sai.

Một hệ thống có thể chạy tốt độc lập nhưng không tương thích với phiên bản API của đối tác. Vì vậy, contract test và integration test là bằng chứng quan trọng cho interoperability.

## 9. Kiểm thử độ tin cậy, khả năng phục hồi và khôi phục

Reliability testing đánh giá khả năng hệ thống thực hiện đúng chức năng trong một khoảng thời gian và điều kiện xác định. Resilience testing tập trung vào cách hệ thống chịu đựng và phục hồi khi có lỗi hoặc gián đoạn. Recovery testing đánh giá khả năng đưa hệ thống/dữ liệu trở lại trạng thái hoạt động phù hợp.

### 9.1. Các khái niệm liên quan

| Khái niệm | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Reliability | Khả năng hoạt động đúng và ổn định theo thời gian | Tỷ lệ lỗi và hành vi có suy giảm không? |
| Availability | Khả năng dịch vụ sẵn sàng khi cần | Người dùng có thể sử dụng dịch vụ trong khoảng thời gian yêu cầu không? |
| Fault tolerance | Khả năng tiếp tục cung cấp dịch vụ khi một lỗi xảy ra | Một instance hoặc dependency lỗi có làm toàn hệ thống dừng không? |
| Resilience | Khả năng chống chịu, suy giảm có kiểm soát và phục hồi | Hệ thống phản ứng thế nào khi lỗi lan truyền hoặc tải tăng? |
| Recoverability | Khả năng phục hồi dịch vụ và dữ liệu | Bao lâu để khôi phục, mất bao nhiêu dữ liệu? |

### 9.2. Một số phép kiểm tra

- Dịch vụ notification ngừng hoạt động: booking vẫn được lưu đúng và thông báo được xử lý lại theo chính sách.
- Payment timeout: trạng thái đơn không bị đánh dấu PAID khi chưa có xác nhận có thẩm quyền.
- Message được gửi lặp: không phát hành hai vé cho một booking.
- Instance bị restart: các giao dịch đã xác nhận không bị mất.
- Khôi phục backup: dữ liệu phục hồi đáp ứng tiêu chí toàn vẹn và thời điểm khôi phục.
- Kết nối database gián đoạn: hệ thống báo lỗi có kiểm soát và không ghi trạng thái nửa vời ngoài quy tắc.

Các thử nghiệm gây lỗi cần được thực hiện trong môi trường và phạm vi cho phép, có kế hoạch phục hồi. Không gây gián đoạn production ngoài kế hoạch được phê duyệt.

### 9.3. RTO và RPO

- **RTO (Recovery Time Objective):** mục tiêu thời gian tối đa để khôi phục dịch vụ sau gián đoạn theo định nghĩa của tổ chức.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Ví dụ minh họa: dịch vụ cần phục hồi trong 30 phút (RTO) và chấp nhận mất tối đa 5 phút dữ liệu (RPO). Đây là ngưỡng giả định; chủ sở hữu nghiệp vụ và vận hành phải xác định dựa trên tác động và yêu cầu thực tế.

Test phục hồi không chỉ kiểm tra lệnh backup chạy thành công. Cần khôi phục vào môi trường thử, xác minh dữ liệu, tính nhất quán, khả năng đăng nhập và hoàn tất tác vụ cần thiết.

## 10. Kiểm thử khả năng bảo trì, linh hoạt và khả chuyển

Các đặc tính này thường cần phối hợp review, static analysis, kiểm tra cấu hình và một số phép thử triển khai.

### 10.1. Maintainability – khả năng bảo trì

Đánh giá mức dễ phân tích, sửa đổi, kiểm thử và mở rộng sản phẩm:

- Cấu trúc module và phụ thuộc có rõ không?
- Thay đổi một quy tắc có gây ảnh hưởng ngoài dự kiến không?
- Log và tài liệu có hỗ trợ điều tra không?
- Test suite có thể chạy lại và định vị lỗi không?
- Mã có độ phức tạp hoặc trùng lặp vượt tiêu chí nội bộ không?

Review và static analysis thường cung cấp bằng chứng quan trọng. Dynamic test xác nhận thay đổi không làm sai hành vi, nhưng không tự đánh giá toàn bộ khả năng bảo trì.

### 10.2. Flexibility/scalability – tính linh hoạt và mở rộng

Đánh giá khả năng thích ứng khi tải, cấu hình hoặc quy mô thay đổi. Ví dụ:

- Tăng số instance có cải thiện năng lực theo dự kiến không?
- Có thể thay đổi giới hạn tải hoặc cấu hình mà không sửa mã không?
- Hệ thống có hoạt động đúng khi thêm khu vực/nhà cung cấp theo kiến trúc hỗ trợ không?

Scalability testing có thể dùng workload và phép đo hiệu năng để đánh giá khả năng mở rộng ngang/dọc. Không suy ra khả năng mở rộng chỉ từ việc ứng dụng có thể chạy trên nhiều máy.

### 10.3. Portability/installability – khả chuyển và khả năng cài đặt

Kiểm tra:

- Cài đặt/nâng cấp/gỡ cài đặt theo hướng dẫn.
- Cấu hình môi trường mới và secret được cung cấp đúng cách.
- Migration dữ liệu và rollback.
- Tương thích với nền tảng được hỗ trợ.
- Sự khác biệt cấu hình giữa staging và production được kiểm soát.

Một deployment test có thể xác minh gói phát hành triển khai được, nhưng cần thêm kiểm tra chức năng/smoke sau triển khai để xác nhận hệ thống thực sự hoạt động.

## 11. Lựa chọn loại kiểm thử phi chức năng theo rủi ro

Không phải dự án nào cũng cần mọi loại kiểm thử ở cùng độ sâu. Chọn theo tác động nếu thuộc tính không đạt, khả năng xảy ra, nhóm người dùng, yêu cầu hợp đồng và mức độ phơi nhiễm.

### 11.1. Ma trận rủi ro – đặc tính – bằng chứng

| Rủi ro | Đặc tính chất lượng | Loại kiểm thử/bằng chứng |
|---|---|---|
| Khách chờ quá lâu khi tìm chuyến | Performance efficiency | Load/stress/soak, p95/p99, throughput và error rate |
| Người dùng xem vé của người khác | Security | Authorization test, role matrix, kiểm tra dữ liệu trả về |
| Khách không hiểu trạng thái thanh toán | Usability/interaction | Usability session, tỷ lệ hoàn thành, lỗi và quan sát |
| Ứng dụng lỗi trên trình duyệt được hỗ trợ | Compatibility | Ma trận browser/device và test luồng chính |
| Payment timeout làm đơn ở trạng thái sai | Reliability/resilience | Fault injection có kiểm soát, retry và kiểm tra trạng thái cuối |
| Khôi phục backup nhưng mất dữ liệu giao dịch | Recoverability | Backup/restore test, đối soát dữ liệu, RTO/RPO |
| Nâng cấp làm cấu hình sai | Installability/portability | Install/upgrade/rollback test |

### 11.2. Ưu tiên kiểm thử

Có thể dùng thang tác động và khả năng xảy ra để xếp hạng tương đối. Tuy nhiên:

- Yêu cầu pháp lý, hợp đồng hoặc chính sách bắt buộc không được bỏ qua chỉ vì điểm rủi ro thấp.
- Rủi ro hiếm nhưng hậu quả nghiêm trọng có thể cần bằng chứng riêng.
- Một thuộc tính có thể cần nhiều kỹ thuật và cấp độ kiểm thử.
- Môi trường không đại diện làm giảm sức mạnh kết luận, dù phép thử có chạy pass.

### 11.3. Ví dụ chọn phạm vi cho một bản phát hành

Giả sử bản phát hành chỉ thay đổi cách hiển thị giờ khởi hành:

- Ưu tiên compatibility/localization test trên múi giờ và locale được hỗ trợ.
- Chạy regression cho vé, email và trang chi tiết chuyến vì chúng dùng chung dữ liệu thời gian.
- Đánh giá usability nếu thay đổi cách trình bày giờ ảnh hưởng cách khách hiểu.
- Không nhất thiết chạy full stress test nếu thay đổi không ảnh hưởng tải hoặc hiệu năng, nhưng quyết định này cần dựa trên impact analysis.

Ngược lại, thay đổi ở API tìm chuyến hoặc truy vấn database có thể cần performance test rộng hơn. Phạm vi kiểm thử phải theo thay đổi và rủi ro, không chỉ theo lịch cố định.

## 12. Chuẩn bị môi trường, dữ liệu và công cụ

### 12.1. Môi trường đại diện

Ghi nhận:

1. Build, commit, phiên bản và feature flag.
2. Cấu hình ứng dụng, số instance, CPU, memory và database.
3. Network, latency giữa dịch vụ và giới hạn tài nguyên.
4. Thiết bị, trình duyệt, hệ điều hành, locale và múi giờ.
5. Phiên bản hệ thống phụ thuộc và cách kết nối (mock, sandbox hay thật).
6. Cơ chế log, metric, trace và đồng bộ thời gian.
7. Chính sách bảo vệ dữ liệu và quyền truy cập.

Môi trường performance cần được kiểm soát đặc biệt. Nếu hạ tầng load generator trở thành điểm nghẽn, số liệu có thể phản ánh giới hạn của công cụ chứ không phải hệ thống mục tiêu.

### 12.2. Dữ liệu phù hợp với mục tiêu

- Performance: số lượng và phân bố bản ghi đại diện, không chỉ vài dòng dữ liệu.
- Security: tài khoản/role riêng, dữ liệu nhạy cảm giả lập và tài nguyên phân biệt.
- Usability: người tham gia phù hợp với nhóm người dùng mục tiêu và nhiệm vụ thực tế.
- Compatibility: nội dung và cấu hình đại diện cho locale, thiết bị và trình duyệt.
- Recovery: backup và dataset có thể xác minh tính toàn vẹn sau khôi phục.

Không dùng dữ liệu thật chứa thông tin cá nhân hoặc thanh toán nếu chưa có cơ sở và kiểm soát phù hợp. Ưu tiên dữ liệu tổng hợp/ẩn danh.

### 12.3. Công cụ và quan sát

Tùy loại kiểm thử, công cụ có thể gồm:

- Load generator và dashboard performance.
- Log, metrics, distributed tracing và profiler.
- Scanner/phân tích bảo mật trong phạm vi được phép.
- Browser/device farm và accessibility checker.
- Công cụ ghi phiên usability và tổng hợp quan sát.
- Công cụ backup/restore và kiểm tra tính toàn vẹn.

Công cụ không tự xác định tiêu chí chất lượng. Trước khi chạy, cần biết **đang đo gì, cách đo có đáng tin không và ngưỡng nào đã được phê duyệt**.

## 13. Đánh giá kết quả và báo cáo

### 13.1. Không chỉ báo một con số

Một kết quả phi chức năng cần kèm bối cảnh:

- Test basis và tiêu chí áp dụng.
- Build, môi trường, cấu hình và dữ liệu.
- Workload hoặc nhóm người tham gia.
- Phương pháp, công cụ và thời gian đo.
- Chỉ số, phân phối, ngưỡng và kết quả.
- Lỗi/ngoại lệ và giới hạn của phép đo.
- Rủi ro còn lại và đề xuất xử lý.

Ví dụ, báo cáo “p95 = 1,8 giây” không đủ nếu thiếu endpoint, tải, số mẫu, cấu hình và tỷ lệ lỗi.

### 13.2. Kết quả đạt và không đạt

- **PASS:** tiêu chí được đáp ứng trong điều kiện thử đã ghi.
- **FAIL:** phép đo/quan sát không đáp ứng ngưỡng hoặc hành vi yêu cầu.
- **BLOCKED:** không thể thực hiện hoặc kết luận vì môi trường, quyền, dữ liệu hoặc phụ thuộc.
- **NOT RUN:** chưa thực thi.
- **INCONCLUSIVE:** dữ liệu không đủ tin cậy để kết luận, ví dụ load generator quá tải hoặc số mẫu quá ít.

Không biến BLOCKED hoặc INCONCLUSIVE thành PASS. Khi một phép thử không hợp lệ, cần sửa điều kiện và chạy lại.

### 13.3. Mẫu báo cáo performance

| Trường | Ví dụ minh họa |
|---|---|
| Requirement | PERF-SEARCH-01 |
| Build | 2.8.0-rc1 |
| Environment | Performance staging, 4 application instances |
| Workload | 100 request/giây trong 10 phút sau warm-up |
| Dataset | Bộ dữ liệu chuyến thử đã ghi version |
| Expected | p95 ≤ 2 giây, error rate dưới ngưỡng được duyệt |
| Actual | p95 = 2,4 giây; error rate = 0,3% |
| Result | FAIL nếu bất kỳ ngưỡng bắt buộc nào bị vượt |
| Evidence | Dashboard, raw result, trace và cấu hình workload |
| Limitation | Không bao gồm tải từ đối tác ngoài production |

Các số actual trong bảng chỉ là ví dụ minh họa. Trong báo cáo thực tế, cần đính kèm nguồn dữ liệu và không suy ra nguyên nhân từ số đo đơn lẻ.

## 14. Bao phủ đặc tính chất lượng và quyết định phát hành

### 14.1. Ma trận truy vết

| Requirement ID | Đặc tính | Test ID/hoạt động | Trạng thái ví dụ |
|---|---|---|---|
| PERF-SEARCH-01 | Hiệu năng | PERF-01: load tìm chuyến | Chưa chạy |
| SEC-TICKET-01 | Bảo mật | SEC-01: khách A truy cập vé B | Chưa chạy |
| USE-CHECKOUT-01 | Usability | USE-01: khách mới hoàn tất mua vé | Chưa thực hiện |
| COMP-WEB-01 | Tương thích | COMP-01: ma trận trình duyệt/thiết bị | Chưa chạy |
| REL-PAY-01 | Độ tin cậy | REL-01: payment timeout/retry | Chưa chạy |
| RECOVERY-01 | Khả năng phục hồi | REC-01: restore backup | Chưa chạy |

Trạng thái là ví dụ cho kế hoạch, không phải kết quả đã thực thi. Mỗi test cần gắn với build, môi trường, bằng chứng và người đánh giá.

### 14.2. Đánh giá bao phủ

Có thể báo cáo:

- Bao nhiêu yêu cầu chất lượng đã có test condition.
- Bao nhiêu test đã thực thi và đạt/không đạt/bị chặn.
- Nhóm người dùng, thiết bị và môi trường nào đã được đại diện.
- Workload và khoảng tải nào đã được đo.
- Kịch bản bảo mật/phục hồi quan trọng nào đã kiểm tra.
- Những thuộc tính hoặc rủi ro nào chưa có bằng chứng.

Không dùng một tỷ lệ bao phủ chung để kết luận mọi đặc tính chất lượng đã đạt. 90% số test pass không có ý nghĩa đầy đủ nếu 10% còn lại là kiểm tra bảo mật hoặc phục hồi quan trọng.

### 14.3. Quyết định phát hành

Quyết định nên xét:

- Các ngưỡng bắt buộc và nghĩa vụ đã được đáp ứng chưa?
- Có defect nghiêm trọng về bảo mật, dữ liệu, tiền hoặc khả dụng chưa xử lý không?
- Kết quả đo có đáng tin và môi trường có đủ đại diện không?
- Có test bị blocked/not run hoặc kết quả inconclusive không?
- Rủi ro còn lại có người có thẩm quyền chấp nhận không?
- Có monitoring, cảnh báo, rollback và hỗ trợ sau phát hành không?

Kiểm thử phi chức năng cung cấp bằng chứng cho quyết định; nó không tự quyết định chấp nhận rủi ro thay cho chủ sở hữu sản phẩm/nghiệp vụ.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi “nhanh”, “an toàn”, “dễ dùng” là tiêu chí đủ rõ | Không biết phép thử và ngưỡng nào cần dùng | Làm rõ bối cảnh, chỉ số, phương pháp và ngưỡng |
| Chỉ đo average latency | Che giấu nhóm request rất chậm | Xem percentile, phân phối, throughput và error rate |
| Load test chỉ gọi một endpoint nhưng kết luận toàn hệ thống | Workload không đại diện hành trình | Thiết kế workload theo tác vụ và phụ thuộc thực tế |
| Dùng staging nhỏ để suy ra production | Kết luận vượt quá bằng chứng | Ghi giới hạn cấu hình/tải và bổ sung kiểm tra vận hành |
| Chỉ ẩn nút UI để kết luận bảo mật | Backend có thể vẫn cho phép request trái quyền | Kiểm tra authorization ở API và dữ liệu trả về |
| Dùng script click để kết luận usability | Không đánh giá được hiểu biết và khó khăn của người dùng | Thử tác vụ với người dùng mục tiêu và quan sát |
| Kiểm tra tương thích mọi tổ hợp một cách máy móc | Chi phí lớn nhưng không tập trung rủi ro | Chọn ma trận đại diện và tổ hợp rủi ro cao |
| Fault injection không có kế hoạch phục hồi | Có thể gây gián đoạn hoặc mất dữ liệu | Giới hạn môi trường, quyền, thời gian và rollback |
| Báo cáo số đo mà thiếu phương pháp | Không thể tái lập hoặc diễn giải | Lưu workload, dataset, cấu hình và công cụ |
| Gộp BLOCKED thành PASS | Che giấu rủi ro chưa có bằng chứng | Báo đúng trạng thái và người quyết định |

## 16. Bài tập thực hành

### Bài 1 – Phân biệt chức năng và phi chức năng

Phân loại các yêu cầu:

1. Khách có thể hủy vé trước giờ khởi hành theo chính sách.
2. 95% request tìm chuyến phản hồi trong tối đa 2 giây ở tải đã định.
3. Khách A không xem được vé của khách B.
4. Trang thanh toán có thể thao tác bằng bàn phím.
5. Khi payment timeout, hệ thống không ghi nhận giao dịch thành công nếu chưa có xác nhận.

**Gợi ý:** (1) chức năng/nghiệp vụ; (2) hiệu năng; (3) bảo mật; (4) accessibility/usability; (5) chức năng và độ tin cậy/phục hồi. Một yêu cầu có thể liên quan nhiều góc nhìn.

### Bài 2 – Viết tiêu chí hiệu năng

Yêu cầu: “API tìm chuyến phải nhanh vào giờ cao điểm.” Hãy liệt kê ít nhất sáu thông tin cần chốt trước khi viết test.

**Gợi ý:** endpoint/tác vụ, số request/giây hoặc người dùng đồng thời, thời gian duy trì, ramp-up, dataset, p95/p99, error rate, môi trường, cấu hình và ngưỡng được chủ sở hữu duyệt.

### Bài 3 – Chọn loại performance test

Ghép mục tiêu với loại kiểm thử:

- Tải tăng đột ngột sau khi mở bán vé.
- Tải cao hơn năng lực dự kiến để tìm điểm bão hòa.
- Duy trì tải 6 giờ để tìm rò rỉ bộ nhớ.
- Đánh giá ở tải dự kiến ngày thường.

**Đáp án:** spike, stress, endurance/soak và load testing tương ứng.

### Bài 4 – Thiết kế security test

Hai tài khoản A và B đều có vé. Hãy viết test condition để xác minh A không đọc được vé của B.

**Gợi ý:** đăng nhập A, gửi request lấy vé bằng ID của B; expected là từ chối theo contract, không trả thông tin nhạy cảm và không thay đổi dữ liệu. Lặp lại với vai trò khác nếu ma trận quyền quy định.

### Bài 5 – Phân biệt usability và automation

Một script tự động đi qua 8 bước checkout không gặp lỗi. Có thể kết luận người dùng mới thấy checkout dễ dùng không?

**Đáp án:** Không. Script chứng minh luồng thao tác trong điều kiện đã lập trình; usability cần người dùng mục tiêu thực hiện tác vụ, quan sát mức hoàn thành, lỗi, thời gian, điểm nhầm lẫn và phản hồi.

### Bài 6 – Đánh giá kết quả recovery

Nhóm chạy backup thành công nhưng chưa từng khôi phục backup. Có đủ bằng chứng cho khả năng phục hồi không?

**Đáp án:** Chưa. Cần restore vào môi trường thử, xác minh dữ liệu và tính nhất quán, kiểm tra khả năng sử dụng lại dịch vụ, đo thời gian và lượng dữ liệu mất so với RTO/RPO đã duyệt.

### Bài 7 – Đọc báo cáo performance

Báo cáo chỉ ghi “p95 = 1,8 giây, PASS”. Hãy nêu ít nhất năm thông tin thiếu.

**Gợi ý:** build, môi trường/cấu hình, endpoint, workload/tốc độ tải, thời gian đo/số mẫu, dataset, error rate, công cụ và phương pháp, ngưỡng đã duyệt, giới hạn và bằng chứng raw.

## 17. Checklist kiểm thử phi chức năng

- [ ] Đã xác định đặc tính chất lượng và nhu cầu/rủi ro liên quan.
- [ ] Yêu cầu định tính được chuyển thành tiêu chí có bối cảnh, phép đo/quan sát và ngưỡng.
- [ ] Ngưỡng được chủ sở hữu có thẩm quyền xác nhận.
- [ ] Phạm vi, test basis, môi trường và phụ thuộc được ghi rõ.
- [ ] Workload/dữ liệu đại diện cho mục tiêu kiểm thử.
- [ ] Performance test có latency percentile, throughput, error rate và tài nguyên phù hợp.
- [ ] Security test bao gồm xác thực, phân quyền, session và bảo vệ dữ liệu theo phạm vi.
- [ ] Usability/accessibility có nhóm người dùng, tác vụ và cách quan sát phù hợp.
- [ ] Compatibility/interoperability có ma trận môi trường và contract được xác định.
- [ ] Reliability/resilience/recovery có trạng thái lỗi, phương án phục hồi và tiêu chí RTO/RPO khi áp dụng.
- [ ] Công cụ và load generator không trở thành điểm nghẽn không được nhận diện.
- [ ] Kết quả có build, cấu hình, dữ liệu, phương pháp và bằng chứng.
- [ ] PASS/FAIL/BLOCKED/NOT RUN/INCONCLUSIVE được phân biệt.
- [ ] Bao phủ được đánh giá theo yêu cầu và rủi ro, không chỉ theo số lượng test.
- [ ] Rủi ro còn lại, giới hạn và quyết định phát hành được ghi nhận.

## 18. Ghi nhớ

**Kiểm thử phi chức năng đánh giá chất lượng vận hành và trải nghiệm của sản phẩm**, bao gồm hiệu năng, bảo mật, độ tin cậy, khả năng sử dụng, khả năng tiếp cận, tương thích, khả năng phục hồi, bảo trì và khả chuyển. Các đặc tính này cần được gắn với người dùng, tác vụ, môi trường, workload, phép đo và ngưỡng rõ ràng.

Không có một loại kiểm thử phi chức năng duy nhất phù hợp cho mọi hệ thống. Hãy chọn performance, security, usability/accessibility, compatibility, reliability/resilience hoặc recovery testing theo yêu cầu và rủi ro. Chuẩn bị dữ liệu/môi trường đại diện, ghi phương pháp và bằng chứng, phân biệt kết quả đạt với kết quả chưa thể kết luận.

Một báo cáo tốt trả lời được: **đặc tính nào được đánh giá, trong bối cảnh nào, bằng phương pháp và ngưỡng nào, kết quả ra sao, giới hạn gì và rủi ro nào còn lại**. Đó là cơ sở để nhóm cải thiện chất lượng và đưa ra quyết định phát hành có trách nhiệm.
