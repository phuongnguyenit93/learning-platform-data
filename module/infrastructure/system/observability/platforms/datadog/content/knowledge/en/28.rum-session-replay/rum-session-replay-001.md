# Phân biệt trải nghiệm người dùng thực và kiểm thử tổng hợp

Một trang web có thể trả HTTP 200 nhưng nút thanh toán không hoạt động. Một kịch bản kiểm thử có thể chạy thành công từ một location, trong khi khách hàng dùng điện thoại cũ trên mạng chậm vẫn gặp lỗi. Ngược lại, khi chưa có ai truy cập, dữ liệu người dùng thực có thể im lặng dù trang đăng nhập đã hỏng.

Real User Monitoring (RUM) và Synthetic Monitoring giúp quan sát hai nguồn bằng chứng khác nhau. RUM mô tả những phiên sử dụng được thu thập từ ứng dụng; Synthetics chủ động chạy các yêu cầu hoặc hành trình đã định nghĩa. Sử dụng cùng nhau giúp xác định cả tác động thực tế và khả năng hoạt động của những luồng quan trọng.

Bài thuộc chương RUM và Session Replay của module Datadog. Nội dung tập trung vào ứng dụng web để giải thích khái niệm, cách chọn tín hiệu, đọc kết quả, liên kết với APM và tổ chức một bài thực hành. Datadog cũng có các SDK và khả năng theo dõi ứng dụng di động; không nên áp nguyên cấu hình Browser SDK cho nền tảng khác.

## 1. Khác biệt nằm ở cách tạo bằng chứng

### 1.1. RUM: quan sát phiên sử dụng của ứng dụng

Datadog RUM thu dữ liệu về hiệu năng, lỗi và hoạt động của người dùng trong ứng dụng đã được instrument. Các sự kiện như session, view, action, resource và error tạo nên bối cảnh của một hành trình được quan sát. [Tổng quan RUM](https://docs.datadoghq.com/real_user_monitoring/), [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

Ví dụ một khách hàng:

```text
Mở trang sản phẩm trên điện thoại
→ chọn một mặt hàng
→ mở giỏ hàng
→ bấm thanh toán
→ gặp lỗi JavaScript
→ rời trang
```

RUM giúp tìm những câu hỏi như:

- Lỗi tập trung ở phiên bản frontend nào?
- Một nhóm trình duyệt hoặc thiết bị có chậm hơn nhóm khác không?
- View nào có nhiều phiên gặp vấn đề?
- Resource hoặc thao tác nào xuất hiện trước lỗi?
- Có bao nhiêu phiên được quan sát bị ảnh hưởng?

Từ “thực” không có nghĩa tự động thu được mọi người dùng, mọi thao tác hoặc mọi lỗi. SDK phải chạy, cấu hình cho phép thu thập, phiên phải nằm trong phạm vi lấy mẫu và dữ liệu phải tới hệ thống quan sát.

### 1.2. Synthetics: chủ động thực hiện một phép kiểm tra

Datadog Synthetic Monitoring chạy các phép kiểm tra tự động cho ứng dụng và endpoint. Browser test mô phỏng một chuỗi thao tác, còn HTTP/API test kiểm tra yêu cầu và phản hồi theo các điều kiện đã đặt. [Synthetic Monitoring](https://docs.datadoghq.com/synthetics/), [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Ví dụ một browser test:

```text
Mở trang đăng nhập
→ dùng tài khoản kiểm thử
→ mở sản phẩm mẫu
→ thêm vào giỏ
→ xác nhận giỏ hiển thị đúng mặt hàng
```

Kịch bản được chạy theo cấu hình: location, trình duyệt, kích thước thiết bị, lịch chạy và assertions. Kết quả trả lời: “Trong lần chạy này, với điều kiện đã cấu hình, các bước có đạt điều kiện không?”

Nó không tự trả lời: “Mọi khách hàng đều thao tác thành công”. Một hành trình kiểm thử chỉ bao phủ các trạng thái, dữ liệu và điều kiện đã chọn.

### 1.3. Sơ đồ nguồn dữ liệu

```mermaid
flowchart LR
    U[Người dùng sử dụng ứng dụng] --> A[Ứng dụng đã instrument]
    A --> R[RUM: phiên, view, resource, lỗi]
    T[Kịch bản và lịch kiểm thử] --> W[Runner tại location đã chọn]
    W --> A
    W --> S[Synthetics: kết quả từng lần chạy]
    R --> D[Đối chiếu tác động và nguyên nhân]
    S --> D
    A --> B[Backend đã instrument]
    B --> P[APM, logs, metrics]
    P --> D
```

Sơ đồ mô tả các đường quan sát. Việc nối dữ liệu frontend tới trace backend cần cấu hình correlation phù hợp; không phải mọi request trong RUM tự có một trace được lưu.

## 2. So sánh theo câu hỏi vận hành

| Tiêu chí | RUM từ phiên người dùng | Kiểm thử tổng hợp |
| --- | --- | --- |
| Nguồn hoạt động | Những phiên sử dụng được SDK quan sát | Runner chủ động chạy yêu cầu hoặc kịch bản |
| Mức kiểm soát điều kiện | Đa dạng theo người dùng, thiết bị, mạng và trạng thái | Chọn trước location, dữ liệu và các bước kiểm tra |
| Cần có lưu lượng người dùng | Có, đối với tín hiệu từ phiên thật | Không cần khách hàng đang sử dụng |
| Phát hiện ngoài giờ | Phụ thuộc có phiên được quan sát | Có thể chạy theo lịch đã cấu hình |
| Phạm vi hành trình | Những gì người dùng thực sự làm và SDK thu được | Những gì kịch bản thực hiện |
| Đánh giá tác động | Phân tích nhóm phiên/đối tượng được quan sát | Đánh giá các lần chạy và điều kiện kiểm thử |
| Mục đích điều tra | Ai gặp vấn đề, ở đâu, sau hành động gì | Có tái hiện theo điều kiện đã chọn hay không |
| Giới hạn chính | Lấy mẫu, độ phủ SDK, consent, thiếu hoặc thiên lệch dữ liệu | Phạm vi kịch bản, location, dữ liệu và assertion |
| Kết quả “tốt” nghĩa là | Tập dữ liệu đang xem đáp ứng chỉ số đã chọn | Kịch bản đạt các điều kiện trong các lần chạy đó |
| Vai trò bổ sung | Cho biết trải nghiệm thực tế đang xảy ra | Kiểm tra chủ động các luồng quan trọng |

Một cách áp dụng là dùng Synthetics để kiểm tra “cửa có mở không” theo một đường đi cụ thể, rồi dùng RUM để biết những người đã bước vào đang trải nghiệm ra sao. Đây chỉ là cách diễn giải; cần giữ các ranh giới kỹ thuật bên dưới để không kết luận quá mức.

## 3. RUM quan sát những gì trong một phiên web?

### 3.1. Phân biệt các loại sự kiện

| Loại | Ví dụ trong trang thương mại | Điều có thể giúp điều tra |
| --- | --- | --- |
| Session | Một hành trình truy cập được theo dõi | Nhóm thiết bị, trình duyệt, môi trường và chuỗi view |
| View | Trang chi tiết sản phẩm hoặc màn hình giỏ hàng | Hiệu năng và lỗi trong bối cảnh trang |
| Action | Bấm nút thêm vào giỏ | Thao tác và chuỗi hoạt động |
| Resource | Tải JavaScript, ảnh hoặc gọi Fetch/XHR | Tài nguyên chậm, lỗi mạng và request liên quan |
| Error | Ngoại lệ frontend được thu thập | Kiểu lỗi và bối cảnh phiên |
| Long task | Công việc làm nghẽn main thread | Khả năng UI chậm phản hồi |

Đây là các nhóm sự kiện Browser RUM được Datadog mô tả; tập dữ liệu thực còn phụ thuộc cấu hình và khả năng hỗ trợ của trình duyệt/SDK. [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

Một session không đồng nghĩa một con người duy nhất. Một người có thể tạo nhiều session trên nhiều thiết bị hoặc sau các mốc kết thúc phiên. Số session vì vậy không nên được báo thành số khách hàng duy nhất nếu chưa có cách định danh và định nghĩa phù hợp.

### 3.2. Đo trải nghiệm khác với chỉ đo server

Giả sử request lấy sản phẩm mất 150 ms trên backend nhưng ảnh và JavaScript cần thêm nhiều giây để tải và hiển thị. Backend có thể nhanh trong phạm vi xử lý của nó, còn người dùng vẫn thấy trang chậm.

Ngược lại, giao diện có thể hiển thị khung nhanh nhưng hành động thanh toán chờ API rất lâu. Để hiểu tác động, cần đo đúng phần trải nghiệm đang quan tâm:

```text
Server xử lý request
≠ toàn bộ thời gian mạng
≠ thời điểm nội dung chính hiển thị
≠ thời gian UI phản hồi thao tác
≠ thời gian nghiệp vụ hoàn tất
```

Các phép đo này có quan hệ nhưng không thay thế nhau. Đừng dùng một giá trị “latency” chung cho tất cả mà không ghi điểm bắt đầu và kết thúc.

### 3.3. Core Web Vitals là một phần của bức tranh

Với ứng dụng web, có thể xem:

- LCP: thời gian liên quan tới việc nội dung lớn nhất được hiển thị.
- INP: mức đáp ứng của trang với tương tác.
- CLS: mức dịch chuyển bố cục không mong đợi.

Datadog có dữ liệu và công cụ phân tích các chỉ số này; giá trị từ người dùng thực có thể khác môi trường kiểm thử cố định. Một số vital chỉ xuất hiện khi đáp ứng điều kiện trình duyệt và hành vi tương ứng. [Theo dõi hiệu năng trang](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

Ví dụ một view không có INP chưa chắc là lỗi thu thập; người dùng có thể chưa tương tác. Không thay giá trị thiếu thành 0 để đưa view đó vào nhóm “phản hồi hoàn hảo”.

Một chỉ số hiển thị tốt cũng chưa chứng minh bước nghiệp vụ thành công. Trang có thể vẽ nhanh nhưng hiển thị giá sai hoặc nút gửi không tạo yêu cầu. Cần liên hệ hiệu năng với lỗi và hành động quan trọng của ứng dụng.

## 4. Synthetic API test và browser test kiểm tra hai phạm vi khác nhau

### 4.1. HTTP/API test kiểm tra điều kiện phản hồi

Một HTTP test có thể gửi request và kiểm tra status, thời gian phản hồi, header hoặc nội dung body. Nó có thể chạy theo lịch, theo yêu cầu hoặc trong luồng CI/CD được cấu hình. [Datadog HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Ví dụ:

```text
GET https://shop.lab.example.com/api/catalog/health

Assertions:
- HTTP status là 200
- Body có trường status bằng "ok"
- Thời gian phản hồi dưới ngưỡng lab đã chọn
```

Nếu chỉ kiểm tra status 200, trang lỗi được bọc trong response 200 có thể vẫn “đạt”. Assertion cần phản ánh điều đang muốn xác nhận.

API test không thực thi toàn bộ hành vi DOM, CSS và JavaScript của trang như browser test. Vì vậy:

```text
API trả đúng
  nhưng JavaScript frontend lỗi
  → HTTP test có thể đạt
  → người dùng vẫn không hoàn tất thao tác
```

Một API test nhỏ phù hợp để phân biệt lỗi endpoint và lỗi các lớp phía trên, nhưng không đại diện cho một hành trình UI hoàn chỉnh.

### 4.2. Browser test kiểm tra một chuỗi thao tác

Browser test chạy kịch bản trên web với location, trình duyệt, kích thước màn hình và lịch đã chọn. Nó xác minh các điều kiện của hành trình, không chỉ phản hồi mạng. [Datadog Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Một kịch bản giỏ hàng có thể gồm:

1. Mở trang danh mục.
2. Xác nhận sản phẩm mẫu tồn tại.
3. Mở sản phẩm và bấm thêm vào giỏ.
4. Mở giỏ.
5. Xác nhận có đúng mã sản phẩm, số lượng và tổng tiền kỳ vọng.

Assertion cuối quan trọng: nếu chỉ bấm các nút mà không kiểm tra trạng thái đích, test có thể hoàn thành các thao tác nhưng chưa chứng minh kết quả mong muốn.

Nếu kiểm tra trên kích thước màn hình “mobile”, phải hiểu cấu hình đó. Kích thước viewport không tự đại diện cho toàn bộ CPU, bộ nhớ, hệ điều hành và mạng của một điện thoại vật lý cụ thể.

### 4.3. Điều kiện kiểm thử cần được ghi lại

Một kết quả tổng hợp có ý nghĩa khi đi kèm:

| Thuộc tính | Ví dụ lab |
| --- | --- |
| Môi trường | Staging/lab |
| Location | Một managed location hoặc private location đã chọn |
| Trình duyệt | Một cấu hình được hỗ trợ |
| Kích thước màn hình | Desktop hoặc mobile viewport cụ thể |
| Tài khoản | Tài khoản kiểm thử |
| Dữ liệu | Sản phẩm mẫu và giỏ có trạng thái được chuẩn bị |
| Assertions | Sản phẩm và kết quả phải khớp |
| Cấu hình test | Phiên bản kịch bản dùng cho lần chạy |
| Thời gian | Khoảng chạy và múi giờ |

Thay đổi một yếu tố có thể làm kết quả khác. Nếu test trước dùng tài khoản thường và test sau dùng tài khoản quản trị có đường xử lý khác, không nên coi đó là phép so sánh trực tiếp.

## 5. Session Replay giúp giải thích bối cảnh, không thay thế hai nguồn đo

### 5.1. Replay của phiên người dùng

Session Replay hỗ trợ xem lại trải nghiệm đã được thu. Với Browser Replay, Datadog dựng lại nội dung từ snapshot/thay đổi DOM; đó không phải video toàn bộ màn hình người dùng. Khả năng hiển thị còn phụ thuộc dữ liệu đã ghi và tài nguyên liên quan. [Session Replay troubleshooting](https://docs.datadoghq.com/session_replay/troubleshooting/).

Ví dụ RUM cho thấy lỗi ở bước thanh toán. Replay có thể giúp người điều tra nhận ra:

```text
Người dùng mở menu
→ popup che nút
→ người dùng bấm nhiều lần
→ giao diện không đổi
```

Bối cảnh này giúp đặt giả thuyết tái hiện. Nó không tự chứng minh đoạn code nào là nguyên nhân, cũng không thay thế logs, errors hoặc trace của request liên quan.

Không có replay không có nghĩa không có session RUM. Hai loại dữ liệu có cấu hình thu và sampling riêng. Cũng không thể bật ghi lại hôm nay để khôi phục đầy đủ những thao tác chưa được thu từ hôm qua.

### 5.2. Kết quả test cũng có thể có RUM và replay

Datadog có thể thu RUM từ Synthetic browser test khi bật cấu hình tương ứng. Người điều tra có thể đi từ kết quả test sang session và replay để xem thêm timing, resource và lỗi. [Synthetic RUM](https://docs.datadoghq.com/synthetics/platform/rum/).

Đây là điểm dễ nhầm:

```text
Có dữ liệu trong RUM Explorer
không tự có nghĩa
hoạt động đó do khách hàng thực hiện
```

Nguồn vẫn là runner nếu session được sinh từ test. Datadog hiển thị bối cảnh Synthetic test run và liên kết quay lại kết quả kiểm thử cho loại session này. [Khám phá RUM từ Synthetics](https://docs.datadoghq.com/synthetics/guide/explore-rum-through-synthetics/).

Khi phân tích tác động khách hàng, kiểm tra loại session và bộ lọc nguồn. Không gộp các lần test có chủ đích với phiên khách hàng rồi diễn giải thành tỷ lệ khách hàng lỗi.

### 5.3. Quyền riêng tư là một phần của thiết kế dữ liệu

Browser Replay có các mức privacy như `mask`, `mask-user-input` và `allow`; dữ liệu bị mask ở SDK không được thu nguyên dạng để có thể mở lại sau. Cần chọn cấu hình theo nội dung ứng dụng và kiểm tra trên dữ liệu thử. [Session Replay privacy options](https://docs.datadoghq.com/session_replay/browser/privacy_options/).

Mask replay không đồng nghĩa mọi URL, custom attribute, tên action hoặc dữ liệu telemetry khác đều đã được xử lý đúng. Thiết kế từng nguồn dữ liệu theo chính sách của ứng dụng, tránh đưa nội dung nhạy cảm vào thuộc tính không cần thiết.

Với Synthetics, dùng tài khoản và dữ liệu kiểm thử phù hợp. Kịch bản chạy tự động có thể tạo đơn hàng, gửi email hoặc làm thay đổi trạng thái nếu được viết để thực hiện các hành động đó. Trong bài thực hành này, dùng môi trường lab và kết thúc ở giỏ hàng để dễ kiểm soát kết quả.

## 6. Vì sao RUM và Synthetics có thể cho kết quả khác nhau?

### 6.1. RUM xấu, Synthetics tốt

Một số khả năng:

| Khác biệt | Ví dụ | Kiểm tra tiếp |
| --- | --- | --- |
| Trình duyệt | Lỗi chỉ có trên một phiên bản browser | Phân đoạn RUM và thêm test phù hợp |
| Thiết bị | Main thread chậm trên thiết bị yếu | Resource, long task và thiết bị bị ảnh hưởng |
| Mạng/đường truy cập | Một nhóm ISP hoặc khu vực gặp vấn đề | Scope địa lý, request và location kiểm thử |
| Dữ liệu | Tài khoản có giỏ hàng lớn mới gặp lỗi | Tập dữ liệu và điều kiện tái hiện |
| Trạng thái phiên | Người dùng giữ trang lâu, token gần hết hạn | Hành trình, lỗi auth và tuổi trạng thái |
| Nhánh sản phẩm | Feature flag hoặc vai trò khác | Version, nhóm rollout và cấu hình |
| Assertion | Test không kiểm tra bước thực sự hỏng | Xem lại trạng thái đích được xác nhận |

Kết quả tốt của một test là bằng chứng tích cực cho kịch bản đó. Nó không phủ định bằng chứng từ một nhóm người dùng khác điều kiện.

Ví dụ: test luôn dùng giỏ chỉ có một sản phẩm, còn lỗi tính tổng chỉ xuất hiện với mã giảm giá và nhiều dòng hàng. Cần biến tình huống RUM đã tìm ra thành test có dữ liệu và assertion thích hợp.

### 6.2. Synthetics xấu, RUM có vẻ tốt

Có thể do:

- Sự cố xảy ra ngoài giờ, chưa có người dùng được quan sát.
- Test chạm đường ít khách dùng nhưng vẫn quan trọng.
- Tài khoản test hết hạn hoặc dữ liệu mẫu đã thay đổi.
- Locator hoặc assertion không còn phù hợp sau thay đổi UI.
- Runner/location gặp vấn đề kết nối.
- Có lỗi thật nhưng mẫu RUM quá nhỏ hoặc không thu được.
- Người dùng không tải được ứng dụng đến mức SDK chưa khởi tạo.

Cần kiểm tra kết quả từng bước và điều kiện test trước khi phân loại thành lỗi sản phẩm hay lỗi của phép kiểm tra. Test thất bại là tín hiệu cần điều tra, không phải lúc nào cũng đủ để tuyên bố mọi khách hàng bị gián đoạn.

Đồng thời, không bỏ qua sự cố chỉ vì dashboard RUM chưa tăng lỗi. Nếu DNS hoặc tài nguyên khởi động hỏng trước SDK, chính dữ liệu RUM cũng có thể giảm.

### 6.3. Cả hai đều tốt nhưng nghiệp vụ vẫn có vấn đề

Ví dụ UI hiển thị “đã tiếp nhận đơn” và API trả thành công, nhưng pipeline phía sau chưa tạo hóa đơn. Nếu ranh giới đo kết thúc ở việc tiếp nhận, cả RUM và test có thể đang phản ánh đúng phạm vi của chúng.

Cần bổ sung xác nhận kết quả nghiệp vụ phù hợp, metrics tiến triển hoặc kiểm thử bước cuối trong môi trường được thiết kế cho việc đó. Đừng đổi tên một phép đo “yêu cầu đã gửi” thành “nghiệp vụ đã hoàn tất”.

## 7. Đọc số liệu bằng đúng tập mẫu và mẫu số

### 7.1. Tỷ lệ lỗi có nhiều định nghĩa

Giả sử có 1.000 session được quan sát:

```text
10 session có ít nhất một lỗi frontend
Một session trong số đó phát lỗi lặp lại 500 lần
```

Hai phép đếm khác nhau:

```text
Tỷ lệ session có lỗi = 10 / 1.000 = 1%

Số error events có thể lớn hơn nhiều so với 10
```

Một lỗi lặp lại không đồng nghĩa hàng trăm người bị ảnh hưởng. Ngược lại, một lỗi nhỏ không làm hành trình thất bại có thể vẫn xuất hiện trong error count. Hãy ghi rõ đang đếm event, view, session hay người dùng được định danh.

Với Synthetics:

```text
Tỷ lệ lần chạy đạt
  = số lần chạy đạt / số lần chạy trong phạm vi
```

Tỷ lệ này không có cùng mẫu số với tỷ lệ session khách hàng thành công. Không trộn chúng thành một tỷ lệ “availability” duy nhất nếu chưa định nghĩa mục tiêu và cách tính.

### 7.2. Tổng hợp toàn bộ có thể che nhóm nhỏ bị lỗi nặng

Ví dụ dữ liệu giả định:

| Nhóm | Session | Session lỗi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Desktop | 9.000 | 9 | 0,1% |
| Mobile | 1.000 | 200 | 20% |
| Tổng | 10.000 | 209 | 2,09% |

Chỉ xem tổng 2,09% sẽ làm nhẹ đi tác động 20% trên mobile. Cần phân đoạn theo đặc điểm có ý nghĩa như version, view, browser, device hoặc vùng, đồng thời nhìn số mẫu của mỗi nhóm.

Nhóm có một session và một lỗi cho tỷ lệ 100%, nhưng lượng bằng chứng ít hơn nhóm có hàng nghìn session. Hãy đặt cả số lượng và tỷ lệ cạnh nhau khi quyết định ưu tiên.

### 7.3. Đừng so các đại lượng khác định nghĩa

Không so trực tiếp:

```text
RUM p75 LCP
với
tổng thời gian browser test
```

Tổng hành trình test có nhiều bước và cơ chế chờ của runner. LCP mô tả một khía cạnh hiển thị trang. Datadog cũng có định nghĩa riêng cho step duration và fully loaded trong browser test. [Cách xác định step duration](https://docs.datadoghq.com/synthetics/guide/step-duration/).

Nếu muốn so hiệu năng lab và thực tế, chọn cùng view, cùng chỉ số, cùng khoảng phiên bản và ghi rõ môi trường. Giá trị có thể vẫn khác vì phần cứng, mạng, cache và hành vi người dùng không giống runner.

Không lấy trung bình p95 của từng nhóm để gọi đó là p95 toàn bộ. Cần tính percentile từ tập dữ liệu phù hợp thay vì tổng hợp tùy ý các percentile đã tính.

## 8. Sampling và retention làm thay đổi dữ liệu có thể thấy

### 8.1. Sampling tại SDK giới hạn số phiên được gửi

Browser RUM có `sessionSampleRate` cho tỷ lệ session và `sessionReplaySampleRate` cho phần session được chọn ghi replay. Tỷ lệ replay được áp dụng trong tập session RUM đã được lấy mẫu. [Hướng dẫn Browser RUM và Replay sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Ví dụ:

```text
Session ứng dụng phát sinh:             10.000
sessionSampleRate:                        20%
Session RUM kỳ vọng được chọn:           2.000

sessionReplaySampleRate:                  10%
Replay kỳ vọng trong tập đã chọn:          200

Replay tương ứng khoảng 2% session ban đầu
```

Đó là giá trị kỳ vọng trong mô hình lấy mẫu, không phải cam kết đúng từng số ở mọi khoảng thời gian. Nếu chỉ có 10 session thuộc nhóm lỗi hiếm, lấy 20% có thể cho rất ít hoặc không có mẫu để điều tra.

Nếu một session bị loại ngay tại SDK, việc thay retention phía server về sau không khôi phục các sự kiện chưa gửi.

### 8.2. RUM without Limits tách ingestion và giữ session chi tiết

Ở chế độ RUM without Limits, Datadog tách dữ liệu được ingest với session được giữ để truy vấn chi tiết. Các performance metrics của dữ liệu đã ingest được tính trước retention filters. Phạm vi hỗ trợ và cấu hình cần được xác nhận trên ứng dụng/tài khoản đang dùng. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/), [Best practices for RUM sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

Điều này dẫn đến hai góc nhìn:

```text
Metrics trên dữ liệu đã ingest
≠ chỉ những session chi tiết đang được giữ trong Explorer
```

Ví dụ giả định:

```text
10.000 session đã ingest:
- 100 session lỗi
- 9.900 session không lỗi

Giữ lại:
- toàn bộ 100 session lỗi
- khoảng 1% session không lỗi, tương đương 99 session
```

Trong tập session giữ lại, tỷ lệ có lỗi xấp xỉ `100 / 199 = 50,25%`. Trong tập ingest ban đầu, tỷ lệ là `100 / 10.000 = 1%`.

Đây là ví dụ minh họa thiên lệch do chọn mẫu điều tra. Không dùng tỷ lệ thô trên tập đã ưu tiên giữ lỗi để báo rằng một nửa khách hàng gặp sự cố.

### 8.3. Replay, RUM và backend trace không có cùng quyết định lấy mẫu

Một session có thể có RUM nhưng không có replay; một request có thể có resource event mà không có backend trace còn khả dụng. Mỗi đường có cấu hình và điều kiện riêng.

Vì vậy, khi một liên kết thiếu, kiểm tra:

1. Dữ liệu có được thu ở nguồn không?
2. Có bị loại theo sampling không?
3. Có tới intake không?
4. Có được giữ trong phạm vi cần truy vấn không?
5. Quyền và time range có cho phép xem không?

Các bước này giúp phân biệt thiếu bằng chứng với bằng chứng rằng hoạt động không xảy ra.

## 9. Mẫu cấu hình Browser RUM cho bài thực hành

Mục đích phần này là tạo dữ liệu để so sánh nguồn quan sát, chưa phải cấu hình production hoàn chỉnh.

Giả sử ứng dụng lab đã có gói `@datadog/browser-rum` với phiên bản được quản lý. Ví dụ khởi tạo:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'storefront-web',
  env: 'lab',
  version: 'lab-01',

  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,

  defaultPrivacyLevel: 'mask',
  trackingConsent: 'not-granted',
});

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

`applicationId`, client token và site lấy từ RUM application đúng môi trường. SDK phải được khởi tạo trong frontend theo cách tích hợp phù hợp; sự kiện trước thời điểm khởi tạo có thể không được quan sát. [Browser Monitoring client-side setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Dùng client token dành cho browser; không nhúng Datadog API key hoặc application key của hệ thống quản trị vào bundle frontend. Datadog phân biệt client token và các khóa dùng cho Agent/API. [API keys, application keys và client tokens](https://docs.datadoghq.com/account_management/api-app-keys/).

Hàm `applyObservabilityPreference` cần được nối với lựa chọn thực tế do ứng dụng quản lý. Với trạng thái ban đầu `not-granted`, SDK không bắt đầu thu RUM; chỉ thay đổi theo luồng preference/consent đã được thiết kế. [Browser RUM advanced configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Trong bài lab, replay đang để 0 để người học thấy RUM hoạt động độc lập với bản ghi hình ảnh. Nếu cần quan sát replay bằng dữ liệu thử, thay tỷ lệ theo kế hoạch lab và xác minh privacy trước khi tạo phiên mới.

Không đặt `sessionSampleRate: 100` cho mọi production chỉ vì ví dụ dùng 100. Giá trị lab giúp dễ thấy dữ liệu; production cần cân bằng độ phủ, sampling, retention và khối lượng thực tế.

## 10. Thiết kế một phép kiểm tra tổng hợp có ý nghĩa

### 10.1. Chọn hành trình bằng giá trị nghiệp vụ

Một bộ kiểm tra tối thiểu cho cửa hàng lab có thể gồm:

| Phép kiểm tra | Mục tiêu |
| --- | --- |
| HTTP endpoint danh mục | Endpoint trả cấu trúc và trạng thái kỳ vọng |
| Browser xem sản phẩm | Trang và nội dung chính có thể sử dụng |
| Browser thêm vào giỏ | Chuỗi tương tác tạo trạng thái giỏ đúng |
| Kiểm tra đăng nhập bằng tài khoản thử | Đường truy cập cần xác thực hoạt động |
| Kiểm tra từ mạng nội bộ nếu cần | Phạm vi kết nối nội bộ có thể truy cập |

Đừng bắt đầu bằng cách tạo test cho mọi URL. Chọn hành trình có tác động rõ, điều kiện đích kiểm tra được và dữ liệu thử duy trì được.

### 10.2. Location là một điều kiện của phép đo

Managed locations cung cấp điểm chạy do Datadog quản lý. Private locations cho phép chạy từ mạng hoặc vị trí tự quản lý, phù hợp khi endpoint không truy cập công khai hoặc cần đối chiếu đường nội bộ. [Private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Một test từ private location trong cùng mạng có thể rất nhanh nhưng không đi qua cùng DNS, CDN hoặc tuyến truy cập của khách hàng bên ngoài. Một test từ managed location có thêm góc nhìn bên ngoài, nhưng vẫn không đại diện cho mọi mạng dân dụng.

Chọn location dựa trên câu hỏi:

```text
Người dùng bên ngoài có tới được dịch vụ không?
→ cần góc nhìn qua đường bên ngoài liên quan

Ứng dụng nội bộ có hoạt động từ mạng doanh nghiệp không?
→ cần góc nhìn từ mạng nội bộ phù hợp

Cần khoanh lỗi ở đâu?
→ có thể đối chiếu hai phạm vi
```

### 10.3. Lịch chạy quyết định độ phân giải thời gian

Giả sử test chạy mỗi 5 phút. Nếu sự cố bắt đầu ngay sau một lần chạy đạt, lần chạy kế tiếp có thể cách gần 5 phút, chưa kể thời gian thực thi, retry, hàng đợi runner và điều kiện cảnh báo.

Do đó, khoảng chạy không phải cam kết chắc chắn “phát hiện trong đúng 5 phút”. Cần tính cả cơ chế chạy và đánh giá monitor khi đặt mục tiêu cảnh báo.

Một lỗi kéo dài 20 giây giữa hai lần kiểm tra có thể không bị test bắt gặp. RUM có thể cho bằng chứng nếu có session được thu trong khoảng đó; nếu không có cả hai nguồn, cần dữ liệu các lớp khác.

### 10.4. Duy trì dữ liệu và assertions

Tài khoản kiểm thử hết hạn, sản phẩm mẫu bị xóa hoặc môi trường test thay trạng thái có thể làm kịch bản thất bại. Hãy tách lỗi điều kiện thử khỏi lỗi hành trình mà không bỏ qua kiểm chứng.

Datadog browser test có cơ chế định vị phần tử và các tùy chọn locator. Dù hỗ trợ giảm việc test gãy do thay đổi UI, assertions vẫn cần xác nhận hành vi mong muốn để tránh test tương tác nhầm mà vẫn đạt. [Advanced options cho browser test steps](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

Tránh tăng timeout vô hạn chỉ để test xanh. Nếu thao tác thường mất 2 giây nhưng sau deploy mất 40 giây, cần xem đó có phải suy giảm thực tế và ngưỡng nghiệp vụ còn phù hợp không.

## 11. Kết hợp hai nguồn để điều tra một sự cố

### 11.1. Bắt đầu từ câu hỏi, không từ công cụ

Ví dụ cảnh báo: “Khách hàng mobile không thêm được hàng vào giỏ”.

Trình tự điều tra:

1. Xác định môi trường, phiên bản, khoảng thời gian và hành trình.
2. Kiểm tra RUM theo view, device và browser liên quan.
3. So số mẫu, tỷ lệ session lỗi và loại lỗi.
4. Mở một session hoặc replay được phép xem để tìm điều kiện trước lỗi.
5. Đối chiếu synthetic test đang bao phủ điều kiện nào.
6. Chạy hoặc bổ sung kịch bản lab tái hiện.
7. Đi tới resource/trace/backend nếu lỗi liên quan request.
8. Xác nhận tác động giảm trên dữ liệu thực sau khi sửa.

Hai nguồn đều phục vụ giả thuyết. Không dùng một lần test đạt để phủ định toàn bộ phản ánh từ khách hàng, cũng không lấy một session lỗi để kết luận toàn bộ dịch vụ mất khả dụng.

### 11.2. Liên kết RUM với backend cần cấu hình

Datadog hỗ trợ nối resource request frontend với backend trace khi các dịch vụ được instrument, URL được chọn cho tracing và trace tương ứng khả dụng. Với Browser SDK, `allowedTracingUrls` cần được giới hạn đúng các endpoint first-party liên quan. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Không cấu hình một mẫu URL quá rộng chỉ để “có trace cho mọi request”. Cần biết domain nào thuộc ứng dụng, cơ chế truyền context và cấu hình CORS phù hợp.

Ví dụ kết luận có cơ sở:

```text
Nhóm mobile ở version lab-02 có nhiều lỗi tại thao tác thêm giỏ.
Resource tới /api/cart trả lỗi trong các session mẫu.
Trace tương ứng cho thấy backend thất bại khi gọi inventory.
Synthetic test cũ chỉ mở trang sản phẩm, chưa gọi bước thêm giỏ.
```

Kết luận này nối tác động, dữ liệu kỹ thuật và khoảng trống kiểm thử. Nó hữu ích hơn phát biểu chung “RUM đỏ nhưng test xanh”.

### 11.3. Xác nhận sửa lỗi ở hai góc nhìn

Sau thay đổi:

- Synthetic test có dữ liệu/assertion phù hợp phải đạt.
- RUM ở phiên bản mới và nhóm bị ảnh hưởng phải cho thấy cải thiện với lượng mẫu đủ.
- Lỗi/backend metric liên quan phải giảm theo cùng phạm vi.
- Không còn khoảng trống thu thập làm dữ liệu trông tốt giả tạo.

Nếu tỷ lệ lỗi giảm vì SDK ngừng gửi dữ liệu sau deploy, đó không phải bằng chứng hồi phục. Theo dõi cả lượng session/view nhận được và tình trạng instrumentation.

## 12. Dashboard và cảnh báo cần giữ rõ nguồn dữ liệu

### 12.1. Một bố cục so sánh hữu ích

| Khu vực | Nội dung |
| --- | --- |
| Khả dụng chủ động | Kết quả test theo hành trình và location |
| Tác động thực tế | Session/view bị ảnh hưởng, lỗi, performance theo nhóm |
| Phân đoạn | Version, browser, device, vùng và view |
| Chẩn đoán | Resource chậm/lỗi, long task, replay và trace liên quan |
| Độ tin cậy dữ liệu | Lượng dữ liệu, sampling/retention và nguồn session |
| Bối cảnh thay đổi | Deploy, thay đổi cấu hình test và thay đổi thu thập |

Đặt tên widget rõ:

```text
Synthetic: hành trình thêm giỏ — location đã chọn
RUM: session có lỗi tại giỏ hàng — người dùng được quan sát
RUM: p75 LCP trang sản phẩm — nhóm mobile
Synthetic: thời gian bước mở sản phẩm
```

Không gọi tất cả là “response time”. Người trực cần thấy ngay đang xem source và đại lượng nào.

### 12.2. Cảnh báo Synthetics và RUM có ngữ nghĩa khác nhau

Một synthetic monitor có thể kiểm tra kịch bản thất bại từ các location đã chọn theo cửa sổ/rule. Một RUM monitor có thể dựa trên metrics hoặc event theo phạm vi dữ liệu tương ứng.

Với RUM without Limits, Datadog hướng dẫn dùng metric-based alert để quan sát dữ liệu ingest trước retention filters, và event-based alert khi cần phạm vi session/event được index cùng các attribute tương ứng. [Alerting with RUM data](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/).

Khi đặt cảnh báo, ghi:

1. Đếm gì hoặc đo chỉ số nào.
2. Mẫu số và phạm vi.
3. Cửa sổ đánh giá.
4. Lượng dữ liệu tối thiểu cần để diễn giải.
5. Cách xử lý khi không có dữ liệu.
6. Đội sở hữu và bước điều tra đầu tiên.

Không có RUM trong giờ không có khách có thể là bình thường. Không có RUM sau deploy trong lúc access logs vẫn cho thấy lưu lượng thì cần kiểm tra đường thu thập.

### 12.3. Mức độ khẩn cấp cần dựa tác động

Ví dụ chính sách lab:

| Tín hiệu | Mức phản ứng gợi ý |
| --- | --- |
| Luồng chính lỗi liên tục từ nhiều phép kiểm tra phù hợp | Điều tra ngay khả dụng |
| Một nhóm người dùng có tỷ lệ lỗi tăng rõ | Ưu tiên theo tác động nhóm đó |
| Một test gãy vì dữ liệu mẫu | Sửa điều kiện kiểm thử, kiểm chứng sản phẩm |
| Có vài lỗi không ảnh hưởng hành trình | Phân loại và theo dõi, tránh đánh đồng outage |
| Đường RUM mất dữ liệu sau release | Kiểm tra instrumentation song song với sức khỏe ứng dụng |

Đây là cách thiết kế vận hành cho ví dụ, không phải mức cảnh báo mặc định bắt buộc của Datadog.

## 13. Bài thực hành: so sánh cùng một hành trình từ hai nguồn

### 13.1. Chuẩn bị

Dùng ứng dụng lab có trang sản phẩm và giỏ hàng, Datadog application đúng site, Browser SDK được cài và một tài khoản kiểm thử nếu hành trình cần đăng nhập.

Giữ một định danh chung:

```text
service: storefront-web
env: lab
version: lab-01
Hành trình: mở sản phẩm → thêm vào giỏ → kiểm tra giỏ
```

Phiên thực hành do người học thao tác được dùng như dữ liệu sử dụng ứng dụng trong lab. Nó không phải mẫu đại diện cho khách hàng production, dù được thu bằng RUM SDK.

### 13.2. Tạo dữ liệu RUM

1. Khởi tạo SDK theo cấu hình lab.
2. Áp dụng preference/consent của người thử qua luồng ứng dụng.
3. Mở sản phẩm và thêm vào giỏ bằng tay.
4. Chờ dữ liệu được gửi và tìm đúng application, env, version trong RUM.
5. Xem view, action, resource và lỗi nếu có.
6. Ghi điểm nào được quan sát và điểm nào chưa.

Nếu không thấy dữ liệu, kiểm tra SDK khởi tạo, cấu hình, network request tới intake, sampling và phạm vi retention/UI. Không giả định rằng mọi thao tác phải xuất hiện ngay lập tức. [Troubleshooting Browser SDK](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

### 13.3. Tạo browser test tương ứng

1. Chọn URL lab.
2. Chọn một location và một cấu hình browser/viewport phù hợp.
3. Ghi các bước mở sản phẩm, thêm vào giỏ và mở giỏ.
4. Thêm assertion xác nhận đúng sản phẩm và số lượng.
5. Chạy theo yêu cầu và xem kết quả từng bước.
6. Ghi rõ phiên bản cấu hình test và dữ liệu mẫu.

Nếu bật Synthetic RUM cho test, đánh dấu nguồn trong ghi chép. Một session do test tạo phải được phân biệt với session thao tác tay trước đó.

Kết quả browser test có thể cung cấp trạng thái, thời gian, location, dữ liệu từng bước và các thông tin chẩn đoán khả dụng. [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

### 13.4. Tạo một khác biệt có kiểm soát

Chọn một chế độ lỗi đã được chuẩn bị trong lab, chẳng hạn:

- Lỗi chỉ xảy ra khi giỏ có từ hai dòng hàng.
- UI lỗi trên viewport nhỏ.
- Resource thử bị làm chậm.
- Nút hiển thị nhưng không tạo kết quả ở bước cuối.

Cho test ban đầu dùng một điều kiện còn thiếu, chẳng hạn một dòng hàng. Thao tác tay với điều kiện lỗi và xem RUM.

Kỳ vọng:

```text
Test ban đầu có thể đạt
RUM của phiên thử có thể cho thấy lỗi
```

Giải thích khác biệt bằng điều kiện đầu vào và độ phủ, không kết luận công cụ nào “sai”.

Sau đó bổ sung dữ liệu hoặc assertion cho browser test để tái hiện đúng tình huống. Test mới nên thất bại với bản lỗi và đạt sau khi ứng dụng lab được sửa/khôi phục theo kế hoạch.

### 13.5. Thử một lỗi không có lưu lượng người dùng

Trong khoảng không tạo session thao tác tay, dùng chế độ lab làm endpoint hoặc trang thử không đáp ứng điều kiện kiểm tra. Chạy test và quan sát tín hiệu.

Mục tiêu: thấy rằng phép kiểm tra chủ động vẫn có thể đưa bằng chứng khi chưa có người dùng. RUM im lặng lúc đó không tự diễn giải thành hệ thống tốt hay xấu.

Không cần gây gián đoạn hạ tầng thật. Dùng tuyến hoặc cờ lỗi đã được thiết kế cho thực hành và khôi phục sau thử nghiệm.

### 13.6. Ghi kết quả và kết thúc

| Tình huống | Nguồn hoạt động | Kết quả | Phạm vi kết luận |
| --- | --- | --- | --- |
| Thao tác tay bình thường | Người thử trong lab | Session RUM và kết quả ứng dụng | Một hành trình được quan sát |
| Test bình thường | Runner | Assertions đạt | Điều kiện test đã chọn |
| Điều kiện lỗi ngoài kịch bản cũ | Người thử trong lab | Có bằng chứng lỗi nếu được thu | Nhóm điều kiện tương ứng |
| Test được bổ sung đúng điều kiện | Runner | Tái hiện lỗi | Độ phủ kịch bản được cải thiện |
| Không có phiên tay, test vẫn chạy | Runner | Có kết quả chủ động | Khả dụng theo điểm chạy |

Khôi phục chế độ lab, dừng lịch không còn cần, kiểm tra tài nguyên hoặc dữ liệu thử đã tạo. Ghi các phần chưa quan sát được để lần học sau không hiểu nhầm thành kết quả không có lỗi.

## 14. Kiểm soát khối lượng và chi phí theo mục tiêu quan sát

### 14.1. RUM tăng theo dữ liệu ứng dụng và cấu hình thu

Các yếu tố cần xem gồm:

- Lượng session có thể phát sinh.
- Tỷ lệ session thu tại SDK.
- Tỷ lệ và chính sách replay.
- Cấu hình retention nếu đang dùng.
- Dữ liệu tương quan APM và các tính năng được bật.
- Attribute/tag và yêu cầu truy vấn thực tế.

Không giảm lấy mẫu đến mức nhóm người dùng ít lưu lượng không còn đủ bằng chứng. Cũng không bật mọi khả năng trên toàn ứng dụng mà chưa xác định người dùng dữ liệu và mục tiêu điều tra.

Ví dụ: một view ít lượt nhưng liên quan bước thanh toán quan trọng có thể cần chiến lược thu/giữ khác trang nội dung phổ biến. Khi ưu tiên giữ session lỗi, giữ luôn hiểu biết rằng tập điều tra đã được chọn có chủ đích.

### 14.2. Synthetics tăng theo cấu hình thực thi

Một ước lượng số lần thực thi theo cấu hình đơn giản:

```text
Số lượt một ngày gần đúng
  = số kịch bản
  × số location
  × số cấu hình browser
  × số lần chạy mỗi ngày
```

Ví dụ một kịch bản, hai location, hai cấu hình browser, mỗi 5 phút:

```text
1 × 2 × 2 × (1.440 / 5)
= 1.152 tổ hợp thực thi/ngày
```

Đây là phép ước lượng lập kế hoạch, không phải công thức hóa đơn. Retry, chạy tay, CI, lịch nâng cao, giới hạn thực thi và cách tính theo sản phẩm có thể làm số lượng thực khác.

Chọn tần suất và tổ hợp theo rủi ro cần phát hiện. Với một luồng rất quan trọng, tăng độ phủ có thể hữu ích; với nhiều trang giống nhau, một tập đại diện có assertions tốt có thể dễ duy trì hơn hàng loạt test trùng mục tiêu.

### 14.3. Dùng RUM để cải thiện độ phủ test

RUM cho biết người dùng thực thường làm gì và nhóm nào gặp vấn đề. Dữ liệu đó giúp ưu tiên bổ sung test cho các hành động có giá trị thay vì chỉ theo sơ đồ do đội phát triển tưởng tượng.

Datadog có Test Coverage kết hợp Browser RUM và Synthetic browser tests để tìm hành động/view chưa được kiểm thử. Chỉ số độ phủ cần được đọc theo hoạt động thu được và tập test đang có. [Synthetics Test Coverage](https://docs.datadoghq.com/synthetics/platform/test_coverage/).

Độ phủ hành động cao chưa chắc có assertion nghiệp vụ đầy đủ. Một test chạm nút nhưng không kiểm tra kết quả vẫn có thể bỏ sót lỗi quan trọng.

## 15. Những kết luận cần tránh

| Phát biểu dễ nhầm | Cách diễn giải chính xác hơn |
| --- | --- |
| “Test xanh nên khách hàng không có lỗi” | Test đạt trong các điều kiện và lần chạy đã chọn |
| “RUM không có lỗi nên dịch vụ luôn tốt” | Chưa thấy lỗi trong tập dữ liệu đang quan sát; cần xem độ phủ và lưu lượng |
| “Mọi dữ liệu trong RUM đều do khách hàng tạo” | Có thể có session từ Synthetic browser test |
| “Có replay cho mọi session” | Replay phụ thuộc cấu hình, sampling và dữ liệu đã ghi |
| “API 200 nghĩa là giao diện dùng được” | Cần kiểm tra UI và trạng thái nghiệp vụ phù hợp |
| “Một session bằng một khách hàng” | Session và danh tính người dùng có định nghĩa khác nhau |
| “p95 tổng thời gian test là p95 tải trang thực tế” | Hai đại lượng có phạm vi và tập mẫu khác |
| “Giữ nhiều session lỗi thì tỷ lệ lỗi ở Explorer đại diện tổng thể” | Tập giữ lại có thể bị thiên lệch theo mục tiêu điều tra |
| “Bật replay sau sự cố sẽ xem lại được quá khứ” | Chỉ có thể xem dữ liệu đã được thu và còn khả dụng |
| “Test chạy thường xuyên là đã kiểm tra tải tối đa” | Kiểm tra lịch chạy không tự xác định công suất chịu tải của hệ thống |

## 16. Tự kiểm tra cách hiểu

1. **Khi chưa có khách truy cập, nên lấy nguồn nào để kiểm tra trang đăng nhập có hoạt động không?**  
   Dùng phép kiểm tra tổng hợp phù hợp; vẫn cần xem điều kiện và location.

2. **Muốn biết phiên bản frontend mới có làm chậm một nhóm thiết bị thực không thì xem gì?**  
   Phân đoạn RUM theo version và thiết bị, kiểm tra chỉ số cùng lượng mẫu.

3. **Một HTTP test đạt nhưng nút thêm giỏ hỏng có mâu thuẫn không?**  
   Không. HTTP test và hành vi UI có phạm vi kiểm tra khác nhau.

4. **Session trong RUM Explorer có replay có chắc là khách hàng thật không?**  
   Không. Kiểm tra nguồn session và liên kết Synthetic test nếu có.

5. **Vì sao session lỗi chiếm một nửa tập giữ lại nhưng chưa chắc một nửa người dùng gặp lỗi?**  
   Chính sách retention có thể giữ lỗi nhiều hơn session bình thường.

6. **Vì sao không lấy tổng thời gian browser test so trực tiếp với LCP?**  
   Chúng có điểm đo, hành vi và điều kiện khác nhau.

7. **Sau khi sửa một lỗi, chỉ chạy test đạt là đủ chưa?**  
   Cần đối chiếu tác động thực trên RUM hoặc dữ liệu phù hợp, đồng thời xác minh đường thu thập vẫn hoạt động.

RUM giúp hiểu trải nghiệm trong các phiên được quan sát; Synthetics giúp chủ động kiểm tra các điều kiện đã định nghĩa. Khi ghi rõ nguồn, phạm vi, tập mẫu và ranh giới kết quả, hai cách quan sát bổ sung cho nhau trong phát hiện sự cố và cải thiện trải nghiệm người dùng.
