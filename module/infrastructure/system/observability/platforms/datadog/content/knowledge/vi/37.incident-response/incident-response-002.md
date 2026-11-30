# Khai báo incident, severity và phạm vi tác động

Khi hệ thống xuất hiện lỗi, việc đầu tiên không chỉ là tìm biểu đồ bất thường. Nhóm vận hành còn cần một bản ghi chung: đang xảy ra điều gì, ảnh hưởng tới ai, mức khẩn cấp nào phù hợp và ai điều phối việc xác minh. Nếu mỗi người mô tả sự cố bằng một con số hoặc một ảnh chụp khác nhau, hoạt động điều tra dễ bị chia nhỏ ngay từ đầu.

Bài học thuộc chương **Ứng phó sự cố**, hướng dẫn khai báo một incident trong Datadog bằng dữ liệu từ metrics, logs, APM traces và các nguồn quan sát liên quan. Trọng tâm là khai báo đúng mức thông tin đang biết, chọn severity theo chính sách và mô tả phạm vi tác động có bằng chứng. Tất cả tên service, số liệu và thời điểm minh họa đều tự dựng cho lab. Bài viết không tạo incident, chỉnh thiết lập hoặc gửi thông báo thật.

## 1. Incident là đơn vị phối hợp ứng phó

Một monitor có thể phát hiện tín hiệu vượt ngưỡng. Một incident tập hợp bối cảnh để nhiều người cùng ứng phó: tác động, bằng chứng, người điều phối, quyết định và diễn biến. Không cần mỗi monitor báo đỏ tạo ra một incident riêng.

Datadog xem các vấn đề đã hoặc có thể ảnh hưởng khách hàng, cũng như tình huống nội bộ cần xử lý khẩn cấp, là các trường hợp phù hợp để khai báo incident. Vì vậy, không phải đợi xác nhận đủ mọi tác động hoặc tìm được nguyên nhân gốc mới bắt đầu phối hợp. [Tài liệu Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Ví dụ tự dựng:

- Một pod khởi động lại nhưng service vẫn phục vụ bình thường có thể chỉ cần người trực điều tra theo quy trình.
- Checkout timeout ở nhiều người dùng cần phối hợp ứng dụng, hạ tầng và hỗ trợ khách hàng có thể cần incident.
- Hệ thống nội bộ phục vụ khôi phục đang hỏng trong thời điểm cần dùng có thể là tình huống khẩn cấp dù chưa có khách hàng bên ngoài báo lỗi.

Các ví dụ là gợi ý tư duy, không thay chính sách của tổ chức. Cần có tiêu chí kích hoạt rõ để người trực có thể hành động khi thông tin còn chưa đầy đủ.

```mermaid
flowchart LR
    A["Tín hiệu hoặc báo cáo"] --> B["Xác minh nhanh và tìm incident liên quan"]
    B --> C["Khai báo nếu cần phối hợp khẩn cấp"]
    C --> D["Severity tạm thời và phạm vi đã biết"]
    D --> E["Điều tra bằng metrics, logs, traces"]
    E --> F["Cập nhật tác động và quyết định"]
    F --> E
```

Xác minh nhanh giúp tránh nhầm môi trường hoặc sự cố trùng lặp; không có nghĩa phải hoàn thành điều tra trước khi khai báo.

## 2. Phân biệt bốn thông tin dễ bị trộn lẫn

| Thông tin | Câu hỏi nó trả lời | Ví dụ lab |
|---|---|---|
| Severity | Tác động hiện tại hoặc nguy cơ đã biết cần mức ứng phó nào? | Mức cao theo chính sách vì chức năng mua hàng bị gián đoạn |
| Status | Ứng phó đang ở giai đoạn nào? | Đang Active |
| Impact scope | Ai, chức năng nào, môi trường nào bị ảnh hưởng? | Một phần checkout trên production ở một region |
| Confidence | Bằng chứng cho nhận định mạnh tới đâu? | Timeout đã xác nhận; ảnh hưởng thanh toán chưa xác minh |

Confidence trong bảng là cách ghi nhận của bài học, không phải lời khẳng định mọi tổ chức có sẵn một field mang tên đó. Có thể thể hiện qua phần mô tả hoặc custom field được quản lý.

Severity cao không chứng minh đã biết root cause. Ngược lại, biết chính xác nguyên nhân của một lỗi nhỏ không làm sự cố trở nên nghiêm trọng hơn. Một incident có thể giữ nguyên severity trong khi giả thuyết nguyên nhân thay đổi nhiều lần.

Status cũng không phải thang severity thứ hai. Đổi từ Active sang Stable thể hiện một thay đổi trong tiến trình ứng phó; không đồng nghĩa tự giảm tác động lịch sử xuống mức nhỏ hơn.

## 3. Viết bản khai báo ban đầu đủ để người khác tham gia

Một bản khai báo tốt cho người vừa nhận nhiệm vụ biết nơi bắt đầu. Tránh tiêu đề chung như “production có vấn đề” hoặc kết luận sớm như “database chết” khi mới thấy request timeout.

Mẫu cấu trúc tiêu đề tự dựng:

```text
[TEST] Checkout timeout tăng trên production ở region lab-a
```

Trong bài này, chữ production mô tả bối cảnh mô phỏng, không phải hệ thống thật đang được kiểm tra. Nhãn `[TEST]` chỉ giúp người đọc nhận ra tình huống luyện tập; phần sau sẽ phân biệt nó với tính năng Test Incident.

Phần mô tả ban đầu có thể trả lời sáu câu hỏi:

1. **Triệu chứng:** người dùng hoặc hệ thống quan sát thấy điều gì?
2. **Nơi xảy ra:** service, environment, region hoặc luồng nghiệp vụ nào?
3. **Thời gian:** bắt đầu thấy dấu hiệu từ lúc nào, theo múi giờ nào?
4. **Tác động:** phần nào đã xác nhận, phần nào chưa biết?
5. **Bằng chứng:** monitor, dashboard, truy vấn hoặc trace nào giúp xác minh?
6. **Điều phối:** ai đang dẫn dắt và khi nào cập nhật tiếp?

Ví dụ bản nháp:

```text
Quan sát lúc 09:10 +07:00:
Tỷ lệ timeout của request checkout trên env:prod, region:lab-a tăng.
Trong cửa sổ 09:05–09:10 có 90 timeout / 600 request checkout đã ghi nhận.
Đã xác nhận luồng đặt hàng bị lỗi trong nhóm request này.

Chưa xác nhận:
Tỷ lệ người dùng duy nhất bị ảnh hưởng, region khác và trạng thái giao dịch thanh toán.
Độ bao phủ telemetry của các đường đi checkout ngoài bộ lọc đang dùng.

Bằng chứng:
Liên kết monitor và truy vấn theo cùng cửa sổ, environment, region.

Điều phối dự kiến:
Đầu mối trực checkout; cập nhật tiếp trong 10 phút hoặc sớm hơn nếu tác động tăng.
```

Đây là nội dung để đọc và điền, không phải payload API hoặc thông báo đã gửi. Không đưa token, thông tin thanh toán hoặc dữ liệu người dùng vào phần mô tả để minh họa.

## 4. Kiểm tra bối cảnh trước khi tạo bản ghi mới

Trước thao tác khai báo, người ứng phó nên kiểm tra nhanh:

- Đúng Datadog organization/site, environment và service cần điều tra.
- Có incident đang mở liên quan tới cùng triệu chứng, khoảng thời gian và luồng nghiệp vụ hay không.
- Người điều phối hoặc đầu mối tiếp nhận ban đầu đã rõ chưa.
- Trường severity, visibility và các trường bắt buộc trong loại incident đang dùng.
- Việc khai báo có kích hoạt kênh trao đổi, notification hoặc automation nào không.

Đây là bước chuẩn bị vận hành, không phải lý do trì hoãn ứng phó trong tình huống khẩn cấp. Nếu chưa tìm thấy mọi thông tin, ghi rõ điều còn thiếu và giao người bổ sung.

Nếu một incident đang xử lý cùng tác động, có thể bổ sung tín hiệu vào bản ghi đó theo quy trình của nhóm. Nếu là hai vấn đề độc lập, giữ bản ghi riêng có thể giúp phân công và theo dõi đúng hơn. Đừng gom chỉ vì hai monitor có cùng tag `team`, cũng đừng tách chỉ vì tên monitor khác nhau.

Một dependency chung là giả thuyết đáng điều tra, chưa đủ để khẳng định mọi triệu chứng đều cùng nguyên nhân. Nên ghi liên hệ nghi ngờ cùng bằng chứng trước khi quyết định gộp cách điều phối.

## 5. Các đường khai báo trong Datadog

Datadog hỗ trợ khai báo từ trang Incidents, monitor hoặc graph. Khi khai báo từ monitor, monitor được gắn làm signal của incident; từ graph cũng có thể đưa graph vào ngữ cảnh điều tra. Trong cửa sổ khai báo, title và severity là các thành phần bắt buộc; Incident Commander là người dẫn dắt ứng phó. Các trường bổ sung phụ thuộc cấu hình tổ chức. [Tài liệu cửa sổ khai báo và các điểm truy cập](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Trong môi trường đã cho phép thực hành, trình tự thao tác có thể là:

1. Mở khu vực Incidents trên Datadog site đang dùng.
2. Chọn loại thao tác khai báo phù hợp với bài luyện tập.
3. Đọc helper text và mô tả severity của tổ chức.
4. Điền title, severity ban đầu, người điều phối và các trường được yêu cầu.
5. Kiểm tra lại visibility, tác động và tùy chọn tích hợp trước khi xác nhận.
6. Sau khi tạo, đọc lại bản ghi và signal để chắc nội dung đúng như dự định.

Tên nút và trường hiển thị có thể khác theo site, quyền hoặc cấu hình. Bài học không yêu cầu bật một tích hợp mới để thực hiện các bước trên.

Khai báo từ một monitor không khiến mọi service liên quan monitor đó trở thành đã xác nhận bị ảnh hưởng. Signal giải thích vì sao bắt đầu điều tra; mô tả impact cần bằng chứng riêng về tác động.

Nếu khai báo tự động đã được cấu hình, kiểm tra các giá trị được điền từ nguồn trước khi dùng chúng để kết luận. Một tag sai hoặc thiếu có thể làm bối cảnh sai ngay cả khi tín hiệu cảnh báo là thật.

## 6. Severity phải có định nghĩa chung

Severity giúp nhóm chọn mức huy động và nhịp phối hợp phù hợp. Nó có ích khi các nhóm cùng hiểu tiêu chí, không chỉ cùng dùng một chuỗi ký tự.

Mặc định Datadog dùng SEV-1 tới SEV-5, với số thấp hơn nghiêm trọng hơn. Tổ chức có thể đổi cấu hình, bắt đầu mức cao nhất ở SEV-0 hoặc SEV-1, thay mô tả và bật mức Unknown. Vì vậy cần đọc định nghĩa đang áp dụng; không mặc định SEV-1 luôn mang cùng ý nghĩa ở mọi organization. [Tài liệu cấu hình severity](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/information/)

Bảng sau là **chính sách tự dựng cho lab**, không phải ngưỡng mặc định Datadog:

| Mức lab | Ý nghĩa minh họa | Câu hỏi để quyết định |
|---|---|---|
| SEV-1 | Chức năng nghiệp vụ cốt lõi gián đoạn rộng hoặc hậu quả nghiêm trọng đang diễn ra | Có cần huy động ngay nhiều đội và đầu mối quyết định không? |
| SEV-2 | Chức năng quan trọng suy giảm đáng kể ở phạm vi đã xác định | Nhóm người dùng nào không hoàn thành được công việc chính? |
| SEV-3 | Ảnh hưởng hạn chế, có cách làm thay thế đã kiểm chứng | Giới hạn phạm vi và hiệu quả cách thay thế đã được xác nhận chưa? |
| SEV-4 | Tác động nhỏ, cần phối hợp nhưng chưa cản trở luồng chính | Có bằng chứng mức ảnh hưởng thực sự nhỏ không? |
| SEV-5 | Vấn đề nhẹ theo quy trình lab | Có còn lý do cần incident thay vì công việc vận hành thông thường không? |

Không dùng bảng lab để thay tiêu chí đang có của tổ chức. Trong thực tế, dữ liệu, tính toàn vẹn giao dịch, thời điểm kinh doanh, đối tượng quan trọng hoặc mất khả năng khôi phục có thể làm mức khẩn cấp tăng dù lượng request bị ảnh hưởng nhỏ.

Mức severity không nhất thiết là một công thức lấy phần trăm lỗi lớn nhất. Cần xem mức độ mất chức năng, phạm vi, thời gian kéo dài, khả năng phục hồi và điều chưa chắc chắn có thể tạo hậu quả gì.
## 7. Dùng Unknown như thông tin chưa được xác định

Nếu tổ chức bật Unknown, mức này có thể biểu đạt rằng severity chưa được xác định. Unknown không phải “nhẹ hơn SEV-5”, cũng không có nghĩa không có tác động khách hàng.

Giả sử người trực mới nhận một cảnh báo checkout nhưng chưa biết phạm vi. Một bản ghi ghi rõ “severity chưa xác định; đang kiểm tra production và số request không hoàn tất” hữu ích hơn việc chọn mức thấp chỉ để điền đủ form.

Cần đi kèm:

- Dữ kiện đã quan sát, nguồn và thời điểm.
- Phần còn chưa biết có thể thay đổi mức huy động.
- Người chịu trách nhiệm phân loại lại.
- Mốc cập nhật tiếp hoặc điều kiện cần xem lại ngay.

Mốc 5 hay 10 phút nếu dùng trong lab là lựa chọn huấn luyện, không phải cam kết sản phẩm Datadog. Khi dấu hiệu cho thấy hậu quả nghiêm trọng, không giữ Unknown để chờ đủ mọi con số; áp dụng quy trình tăng mức ứng phó của tổ chức.

Nếu Unknown không có trong cấu hình, chọn mức tạm thời theo chính sách đang áp dụng và ghi rõ lý do, độ chắc chắn. Không tự sửa danh sách severity trong lúc khai báo để làm cho form khớp với ví dụ học tập.

Mức nghiêm trọng có thể thay đổi khi hiểu rõ hơn. Việc phân loại lại có căn cứ là một phần bình thường của ứng phó; cần giữ lịch sử để mọi người biết quyết định trước dựa trên thông tin nào.

## 8. Mô tả phạm vi theo các chiều có ích

“Ảnh hưởng checkout” vẫn quá rộng để người khác điều tra. Mô tả scope nên cho thấy ranh giới của tác động và ranh giới của bằng chứng.

| Chiều | Điều nên ghi | Điều cần tránh |
|---|---|---|
| Chức năng | Đặt hàng, xác nhận thanh toán, xem giỏ hàng | Chỉ ghi tên máy hoặc pod |
| Service | Service quan sát triệu chứng và service đã xác nhận liên quan | Gọi mọi dependency là đã bị ảnh hưởng |
| Environment | Production, staging hoặc môi trường lab | Nhầm dữ liệu staging thành tác động production |
| Vị trí | Region, zone hoặc điểm truy cập đã kiểm tra | Suy rộng từ một region ra toàn cầu |
| Đối tượng | Nhóm tenant, loại tài khoản, thiết bị hoặc tuyến request | Công bố danh tính người dùng không cần thiết |
| Thời gian | Cửa sổ quan sát, lúc bắt đầu đã biết hoặc ước lượng | Dùng “từ nãy” mà không có mốc |
| Mức độ | Lỗi hoàn toàn, timeout, chậm, dữ liệu không nhất quán | Gộp mọi suy giảm thành “down” |
| Độ chắc chắn | Xác nhận, nghi ngờ, chưa kiểm tra | Biến việc thiếu tín hiệu thành bằng chứng không bị ảnh hưởng |

Các chiều trên là khung mô tả, không phải tất cả đều có sẵn thành field native. Chọn thông tin phù hợp với hệ thống; ghi chi tiết trong summary hoặc field được tổ chức quản lý.

Ví dụ:

```text
Đã xác nhận:
Luồng tạo đơn trên env:prod, region:lab-a có timeout trong cửa sổ 09:05–09:10.
90/600 request checkout được nguồn lab ghi nhận là timeout.

Đang kiểm tra:
Người dùng trên mobile, region:lab-b và đơn đã bị trừ tiền nhưng chưa xác nhận.

Chưa có bằng chứng để kết luận:
Toàn bộ nền tảng bị gián đoạn; database là nguyên nhân; dữ liệu đã bị mất.
```

Một scope tốt có thể mở rộng sau khi có bằng chứng mới. Không cần viết câu bao quát nhất ngay từ đầu để biểu đạt tính khẩn cấp.

## 9. Tách tác động đã xác nhận khỏi giả thuyết kỹ thuật

Metrics cho thấy mức độ và diễn biến. Logs và traces có thể cho biết request lỗi đi qua đâu. Những nguồn này cần được ghép trong cùng bối cảnh để tránh nhầm tương quan thành nguyên nhân.

Trong tình huống lab:

- Metrics xác nhận timeout tăng ở `checkout-lab`.
- Một nhóm trace có span gọi `payment-lab` kéo dài.
- Logs ở một worker có thông báo hết thời gian chờ connection.

Ba dữ kiện đó giúp hình thành giả thuyết về đường gọi hoặc tài nguyên chờ. Chúng chưa tự chứng minh dịch vụ thanh toán, database hay mạng là nguyên nhân gốc. Một request có thể dành nhiều thời gian chờ ở tầng trước khi đến dependency.

Nên chia nội dung mô tả thành ba phần:

```text
Quan sát:
Request checkout timeout tăng; các trace được kiểm tra có thời gian chờ cao.

Giả thuyết:
Có thể nghẽn kết nối ở đường gọi thanh toán.

Việc xác minh:
So sánh tập request lỗi và thành công; kiểm tra pool kết nối, dependency
và thay đổi gần đây theo cùng environment, region, version, cửa sổ thời gian.
```

Đây là cách ghi chú vận hành, không phải ba field bắt buộc của Datadog. Nếu ghi một giả thuyết vào Root Cause để theo dõi, nêu rõ nó chưa được xác nhận và cập nhật khi bị bác bỏ.

Một thông báo “chưa xác định nguyên nhân” vẫn có thể đi cùng mô tả tác động rất cụ thể. Ngược lại, biết một host hết memory không đủ để biết bao nhiêu khách hàng bị ảnh hưởng.

## 10. Ghi số lượng và tỷ lệ với mẫu số rõ ràng

Tác động định lượng cần có đơn vị, bộ lọc và cửa sổ thời gian. Con số 15% không tự nói đó là phần trăm request, phiên truy cập, người dùng hay giá trị giao dịch.

Với dữ liệu lab:

```text
Cửa sổ: 09:05–09:10 +07:00
Tập quan sát: request checkout, env:prod, region:lab-a
Timeout: 90 request
Tổng request trong tập: 600 request

Tỷ lệ timeout trong tập quan sát = 90 / 600 × 100% = 15%
```

Cách viết phù hợp: “15% request checkout được ghi nhận trong tập quan sát này bị timeout”. Không tự đổi thành “15% khách hàng toàn hệ thống không mua được hàng”.

Những câu hỏi cần đặt trước khi suy rộng:

- Nguồn có ghi nhận đầy đủ hay chỉ lấy mẫu?
- Retry có làm một thao tác người dùng tạo nhiều request không?
- Request timeout có thể đã hoàn tất tác vụ ở backend sau khi client bỏ chờ không?
- Bộ lọc có bỏ sót một đường đi hoặc nhóm người dùng nào không?
- Tổng request thuộc đúng cùng tập với số request lỗi không?

Số request thành công cũng chưa chắc bằng số đơn hàng thành công. Nếu quyết định liên quan tác động giao dịch, cần nguồn nghiệp vụ phù hợp và cách đối chiếu đã được thống nhất.

Giả sử toàn nền tảng có một triệu request trong cùng kỳ nhưng chỉ 600 request là checkout trong tập đang xem. Lấy 90 chia một triệu có thể làm mức lỗi trông nhỏ đi trong khi chức năng mua hàng của nhóm liên quan suy giảm đáng kể. Chọn mẫu số theo câu hỏi nghiệp vụ cần trả lời.

Nếu chưa có số đáng tin cậy, ghi “chưa định lượng được” cùng bằng chứng định tính. Không điền 0 chỉ để hoàn thành bảng.

## 11. Phân biệt các mốc thời gian

Một incident thường được khai báo sau khi ảnh hưởng đã bắt đầu. Cần giữ riêng thời điểm khách hàng bắt đầu bị ảnh hưởng, thời điểm phát hiện, thời điểm khai báo và thời điểm kết thúc tác động.

Datadog phân biệt `declared`, `detected` và `resolved`. Theo tài liệu, `detected` có thể lấy từ tài nguyên nguồn khi khai báo từ một tín hiệu Datadog; nếu không khai báo từ nguồn đó, nó bằng `declared`. Vì vậy không mặc định timestamp tự điền là lúc con người thực sự nhận ra mọi tác động. [Tài liệu incident timestamps](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

Bảng lab dùng ngày 2026-11-29, múi giờ +07:00:

| Mốc | Thời điểm tự dựng | Ý nghĩa |
|---|---|---|
| Bắt đầu tác động | 09:02 | Sau điều tra, xác nhận request đầu tiên bị ảnh hưởng |
| Monitor phát tín hiệu | 09:07 | Dấu hiệu được phát hiện qua monitor |
| Khai báo incident | 09:12 | Bắt đầu có bản ghi phối hợp |
| Kết thúc tác động | 09:25 | Luồng nghiệp vụ trở lại mức chấp nhận đã kiểm tra |
| Chuyển Resolved | 09:40 | Hoàn thành phần ứng phó theo định nghĩa đang dùng |

Trong ví dụ, khoảng ảnh hưởng 09:02–09:25 là 23 phút, còn khoảng từ khai báo tới Resolved là 28 phút. Không lấy một khoảng thay cho khoảng kia.

Lúc khai báo 09:12, có thể mới biết tác động xuất hiện từ 09:05. Sau khi xác minh có bằng chứng từ 09:02, cập nhật mốc và ghi căn cứ; không dựng độ chính xác mà nguồn không hỗ trợ.

Ghi múi giờ rõ ràng. `2026-11-29T09:02:00+07:00` và `2026-11-29T02:02:00Z` chỉ cùng một thời điểm. Khi chia sẻ với nhóm khác, tránh gửi một timestamp không có ngày hoặc offset rồi để mỗi người tự hiểu.

Timestamp override trong Datadog cần được bật và có quyền phù hợp. Override có thể thay đổi kết quả analytics nhưng không viết lại lịch sử tự ghi trên timeline; cần giữ lý do và bằng chứng khi hiệu chỉnh. [Tài liệu timestamp overrides](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/#timestamp-overrides)

Không sửa thời gian chỉ để chỉ số đẹp hơn. Nếu mốc chưa chắc chắn, mô tả nguồn và khoảng ước lượng để người đọc đánh giá được độ tin cậy.

## 12. Ghi customer impact trong bản ghi Datadog

Trong Overview, Datadog cho phép cập nhật thông tin incident và ghi tác động khách hàng với thời điểm bắt đầu, kết thúc. Các dữ liệu impact này tham gia phân tích sự cố. [Tài liệu Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

Khi nhập thông tin impact, mô tả trải nghiệm hoặc kết quả công việc bị ảnh hưởng. “Một pod restart” là hiện tượng kỹ thuật; “người dùng không nhận được xác nhận đặt hàng” gần với tác động cần phối hợp hơn.

Bản ghi mẫu:

```text
Tác động đã xác nhận:
Một phần thao tác tạo đơn tại region lab-a nhận timeout hoặc không có xác nhận.
Phạm vi đã định lượng: 90/600 request checkout trong cửa sổ 09:05–09:10.
Mức ảnh hưởng tới người dùng duy nhất và trạng thái thanh toán đang xác minh.

Bắt đầu:
09:02 +07:00, xác định lại từ bằng chứng request sau điều tra.

Kết thúc:
Chưa xác nhận khi khai báo; cập nhật sau khi kiểm tra phục hồi.
```

Không chọn thời điểm kết thúc ngay khi bắt đầu rollback hoặc khi monitor vừa recovery. Cần tiêu chí phục hồi phù hợp: request hoặc hành trình quan trọng đã thành công, mức lỗi/độ trễ ổn định trong cửa sổ được nhóm chấp nhận và không còn tác động đang xác nhận.

Nếu có nhiều nhóm người dùng hoặc nhiều đợt tác động, giữ mô tả và thời gian đủ rõ để phân biệt. Không tự cộng các cửa sổ chồng nhau thành tổng thời gian hoặc tổng người dùng độc nhất nếu chưa có cách tính tương ứng.

Một incident nội bộ khẩn cấp có thể chưa có tác động khách hàng bên ngoài. Ghi đúng sự khác biệt giữa “đã xác nhận không có tác động trong phạm vi kiểm tra” và “chưa biết có tác động hay không”.

Ở API tạo incident, `customer_impacted` là boolean bắt buộc; khi giá trị true cần mô tả `customer_impact_scope`. Boolean này không có trạng thái thứ ba biểu đạt Unknown. Tích hợp phải có quy ước rõ cho trường hợp chưa biết, kèm mô tả và quy trình cập nhật; không coi false là bằng chứng đã xác minh không ảnh hưởng. [Tài liệu API Create an incident](https://docs.datadoghq.com/api/latest/incidents/create-an-incident/)

## 13. Cập nhật severity khi hiểu rõ tác động hơn

Một quyết định phân loại lại nên ghi thời điểm, dữ kiện mới, mức trước/sau và lý do. Tránh chỉ đổi nhãn mà không giải thích, vì người đang tham gia cần biết điều gì đã thay đổi.

Diễn biến lab:

| Thời điểm | Dữ kiện mới | Quyết định minh họa |
|---|---|---|
| 09:12 | Xác nhận timeout, chưa biết phạm vi ngoài region lab-a | Mức tạm thời theo chính sách; ghi phần đang điều tra |
| 09:16 | Xác nhận luồng mua hàng của nhóm liên quan suy giảm đáng kể | Đặt SEV-2 theo chính sách lab |
| 09:20 | Phát hiện tác động mở rộng và giao dịch cần đối chiếu | Xem lại mức huy động ngay; có thể tăng severity nếu đúng tiêu chí |
| 09:25 | Một phần chức năng phục hồi, còn giao dịch chưa xác minh | Giữ mô tả phần còn ảnh hưởng; chưa kết luận mọi tác động đã hết |

Các mức và quyết định trên chỉ thuộc tình huống tự dựng. Không dùng thời lượng đã trôi qua hoặc số lượng người trong cuộc gọi làm điều kiện duy nhất để đổi severity.

Giảm severity khi thông tin mới chứng minh tác động nhỏ hơn có thể phù hợp. Tuy nhiên, sự cố bớt nóng sau giảm thiểu không xóa mức ảnh hưởng đã xảy ra. Cần giữ lịch sử và làm rõ severity đang thể hiện đánh giá hiện tại theo chính sách nào.

Khi sửa severity, service hoặc team, kiểm tra hệ quả thông báo. Datadog notification rules có thể chạy khi khai báo hoặc khi thuộc tính cập nhật làm incident khớp điều kiện; không phải mọi lần sửa đều có cùng cách gửi. [Tài liệu Incident Notification Rules](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/notification_rules/)

Chỉ định một người điều phối quyết định phân loại giúp giảm tình trạng nhiều người đổi qua lại. Người khác vẫn cần cung cấp dữ kiện và chất vấn phạm vi khi có bằng chứng mới.
## 14. Status theo dõi tiến trình, severity mô tả mức nghiêm trọng

Mặc định Datadog có Active, Stable và Resolved; có thể bật thêm Completed. Tài liệu mô tả Stable là không còn ảnh hưởng nhưng việc điều tra chưa hoàn tất; Resolved là không còn ảnh hưởng và điều tra hoàn tất; Completed là đã hoàn tất toàn bộ remediation. Cần đọc mô tả tổ chức đang cấu hình trước khi chuyển trạng thái. [Tài liệu status levels](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/#status-levels)

Không nhầm “đã có người tiếp nhận” với “đã hết ảnh hưởng”. Một page được acknowledge, một người được thêm vào incident hoặc một kế hoạch rollback được chấp thuận đều chưa tự chứng minh tác động kết thúc.

Tương tự, monitor recovery là một bằng chứng cần xem xét. Nó có thể recovery vì tín hiệu thực sự tốt lên, vì đường đi được theo dõi đã thay đổi hoặc vì bộ lọc không còn nhận dữ liệu như trước. Việc chuyển trạng thái incident cần dựa trên điều kiện phục hồi của sự cố, cùng bằng chứng phù hợp.

Nếu luồng checkout đã phục hồi nhưng đang xác minh các giao dịch trước đó, ghi rõ phần tác động còn chưa kết luận. Chọn trạng thái theo định nghĩa của tổ chức; không dùng một nhãn để che việc còn công việc ảnh hưởng khách hàng chưa được làm rõ.

Giữ riêng các thông tin: mức nghiêm trọng đã đánh giá, giai đoạn ứng phó, thời gian tác động và các việc khắc phục tiếp theo. Nhờ vậy người đọc không phải suy ra mọi thứ từ một màu trạng thái.

## 15. Chọn services, teams và các thuộc tính có ý nghĩa

Một mô tả rõ giúp con người hiểu; thuộc tính có cấu trúc giúp lọc, báo cáo và định tuyến theo các quy tắc đã cấu hình. Cần duy trì sự thống nhất giữa hai phần.

Datadog có các property fields mặc định như Detection Method, Summary, Root Cause, Services và Teams. Services có thể dùng tên APM service khi APM được cấu hình; Teams lấy từ các team trong organization. Các field tùy chỉnh có thể bổ sung những chiều phân loại tổ chức cần. [Tài liệu Property Fields](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

Trong lab, cần phân biệt:

| Thông tin | Cách dùng |
|---|---|
| Service có triệu chứng | Nơi xác nhận request lỗi, ví dụ `checkout-lab` |
| Dependency đang điều tra | Có liên hệ kỹ thuật cần kiểm tra, chưa khẳng định bị ảnh hưởng |
| Đội điều phối | Đầu mối tập hợp hoạt động ứng phó |
| Đội tham gia | Cung cấp chuyên môn hoặc quyền thao tác cần thiết |
| Environment/region | Bối cảnh giúp tránh ghép nhầm tín hiệu |
| Detection method | Nguồn phát hiện ban đầu, không phải root cause |

Bảng là cách phân tích của bài học, không quy định mỗi hàng đều có field native riêng. Nếu chỉ có một danh sách Services, dùng summary để làm rõ vai trò của từng service thay vì để người đọc hiểu rằng mọi tên trong danh sách đều chịu cùng mức tác động.

Đặt tên service nhất quán với telemetry để người ứng phó mở đúng APM, logs và dashboard. Khi hai environment dùng cùng tên service, ghi environment cùng truy vấn hoặc liên kết; danh sách service một mình có thể chưa diễn đạt đủ phạm vi.

Một trường được đánh dấu “Required at Declaration” trong giao diện không tự bảo đảm yêu cầu đó được áp dụng cho Workflow automations hoặc API requests. Khi tổ chức dùng nhiều đường khai báo, cần xác minh dữ liệu thực tế do từng đường tạo ra. [Tài liệu Required at declaration](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/#required-at-declaration)

Không điền giá trị suy đoán chỉ để vượt qua trường bắt buộc. Nếu tổ chức cho phép giá trị “chưa xác định”, dùng đúng quy ước và giao người cập nhật sau.

## 16. Visibility và loại incident là hai vấn đề riêng

Chọn loại incident có thể giúp áp dụng quy trình, trường và automation phù hợp. Nó không tự tạo một ranh giới quyền truy cập.

Theo Datadog, incident có visibility organization có thể được người có quyền Incidents Read xem; private giới hạn vào responders hoặc người có Private Incidents Global Access. Incident type không có bộ kiểm soát truy cập riêng. Vì thế chỉ đổi type thành “Security” chưa làm incident trở thành riêng tư. [Tài liệu incident visibility](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/information/#private-incidents-incident-visibility)

Trước khi ghi thông tin nhạy cảm, kiểm tra người có thể xem bản ghi và các nơi nội dung sẽ được sao chép qua tích hợp. Quyền trên incident không tự chứng minh mọi chat, ticket hoặc tài liệu liên kết có cùng phạm vi người xem.

Bài tập chỉ cần dữ liệu tự dựng. Trong ứng phó thật, dùng định danh hoặc liên kết phù hợp với quy trình tổ chức thay cho việc chép raw log chứa bí mật hoặc thông tin cá nhân vào title. Title thường xuất hiện ở nhiều nơi hơn phần điều tra chi tiết.

Không trì hoãn một cảnh báo khẩn cấp vì chưa soạn xong mô tả dài. Có thể khai báo nội dung tối thiểu phù hợp, giới hạn thông tin nhạy cảm và bổ sung bằng chứng theo kênh được phép.

## 17. Thực hành bằng Test Incident có cấu hình rõ

Đặt `[TEST]` trong title của incident thông thường chỉ thay đổi chữ trong tiêu đề. Nó không tự chuyển incident sang chế độ test hoặc vô hiệu hóa quy tắc thông báo.

Datadog có tính năng Test Incident riêng, cần được bật trước khi sử dụng. Mặc định, test incident không xuất hiện trong search hoặc analytics và không chạy integrations hay notification rules; người khai báo có thể bật lại các hành vi này trong tùy chọn. Test incident có banner màu tím để phân biệt. [Tài liệu Using Test Incidents](https://docs.datadoghq.com/incident_response/incident_management/guides/test_incidents/)

Nếu môi trường thực hành đã được chuẩn bị và người học có quyền phù hợp:

1. Mở trang Incidents.
2. Trong menu cạnh Declare Incident, chọn **Declare Test Incident**.
3. Điền nội dung tình huống tự dựng.
4. Kiểm tra các tùy chọn test trước khi xác nhận, đặc biệt việc chạy tích hợp và gửi thông báo.
5. Sau khi tạo, đọc lại banner và nội dung để xác nhận đúng loại bản ghi.

Thao tác này là hướng dẫn cho môi trường lab được tổ chức cho phép. Nếu chưa có tính năng test hoặc chưa rõ quyền, người học vẫn có thể hoàn thành bài bằng bản nháp trên giấy; không cần tạo một incident thường để thay thế.

Tùy chọn test chỉ mô tả hành vi đã cấu hình. Nếu chủ động bật chạy tích hợp hoặc notification để luyện tập, cần xác định trước nơi nhận và người tham gia; không suy ra rằng chữ “test” khiến mọi hành động chỉ là mô phỏng.

Để đánh giá kết quả bài học, kiểm tra khả năng mô tả và phân loại sự cố. Số lượng incident đã tạo không phải thước đo người học đã hiểu tác động.

## 18. Bài thực hành: khai báo checkout timeout

Tình huống độc lập dưới đây dùng mốc 10 giờ, múi giờ +07:00. Các dữ kiện được cung cấp theo từng bước để người học luyện cập nhật nhận định.

### 18.1. Vòng đầu: biết triệu chứng, chưa biết toàn bộ tác động

Dữ liệu lab:

```text
10:04: Monitor báo tỷ lệ timeout checkout tăng.
Tập quan sát: env:prod, region:lab-a, cửa sổ 10:00–10:04.
Có 60 timeout / 400 request checkout được ghi nhận.
Một thao tác Synthetic đặt hàng không hoàn thành.
Chưa có số người dùng duy nhất hoặc xác nhận từ hệ thống giao dịch.
Chưa kiểm tra region:lab-b.
```

Soạn title và summary. Giữ rõ “15% request trong tập đã ghi nhận” và “một thao tác Synthetic không hoàn thành”; không viết “15% người dùng toàn cầu mất đơn hàng”.

Quyết định có cần incident theo chính sách lab: luồng mua hàng có dấu hiệu ảnh hưởng và cần phối hợp nhiều nguồn xác minh. Ghi severity tạm thời hoặc Unknown nếu được bật và phù hợp quy trình; nêu đầu mối đánh giá lại.

Bản khai báo cần có:

- Triệu chứng và phạm vi ban đầu.
- Khoảng thời gian, múi giờ và nguồn phát hiện.
- Mức severity cùng lý do tạm thời.
- Người điều phối dự kiến.
- Phần chưa xác minh và mốc cập nhật tiếp.

### 18.2. Vòng hai: xác nhận phạm vi cụ thể hơn

Dữ liệu thêm lúc 10:08:

```text
Nguồn nghiệp vụ lab xác nhận một nhóm thao tác tạo đơn không nhận được xác nhận.
Các request thành công ở region:lab-b chưa cho thấy cùng triệu chứng
trong cửa sổ đã kiểm tra; độ bao phủ một số client vẫn chưa rõ.
Một số trace lỗi có thời gian chờ ở đường gọi payment-lab.
```

Cập nhật impact scope: tác động đặt hàng ở lab-a đã có thêm bằng chứng. Với lab-b, chỉ ghi kết quả kiểm tra và giới hạn bao phủ; không tuyên bố “chắc chắn không ảnh hưởng mọi người dùng”.

Đặt severity theo bảng chính sách lab. Nếu chọn SEV-2 vì một chức năng quan trọng suy giảm đáng kể trong phạm vi xác nhận, ghi lý do đó. Không dùng tên dependency trong trace làm lý do tự động tăng hoặc giảm severity.

Giao việc xác minh giả thuyết về đường gọi thanh toán. Root cause vẫn chưa được kết luận chỉ từ những trace đã xem.

### 18.3. Vòng ba: thay đổi phạm vi và giữ lịch sử

Dữ liệu thêm lúc 10:12:

```text
Phát hiện một nhóm mobile client đi qua đường khác chưa được truy vấn vòng đầu.
Một số thao tác timeout có kết quả backend cần đối chiếu.
Đã bắt đầu biện pháp giảm thiểu được nhóm phê duyệt trong tình huống mô phỏng.
```

Mở rộng phần đang điều tra và xem lại severity theo nguy cơ đã biết. Nêu rằng mẫu số vòng đầu chỉ phản ánh đường đi đã quan sát, không phải toàn bộ checkout.

Ghi thời điểm dữ kiện mới được biết. Nếu sau đó xác nhận tác động thực tế đã bắt đầu trước 10:00, lưu mốc bắt đầu với bằng chứng; không thay thời điểm nhận biết dữ kiện thành mốc sớm hơn để tạo cảm giác đã biết từ đầu.

Không viết “đã khôi phục” chỉ vì biện pháp giảm thiểu đã bắt đầu.

### 18.4. Vòng bốn: kiểm tra phục hồi

Dữ liệu cuối:

```text
10:20: Monitor checkout recovery.
10:20–10:24: Các đường đi lab đã chọn được kiểm tra lại, request thành công;
chỉ số lỗi và độ trễ trở về mức chấp nhận của bài tập.
10:24: Hoàn tất đối chiếu các thao tác giao dịch cần kiểm tra trong tập lab.
```

Người học cần giải thích vì sao 10:20 chưa tự là mốc kết thúc tác động được xác nhận cho mọi vấn đề. Với dữ kiện lab này, có thể ghi điều kiện và bằng chứng dẫn tới việc xác nhận phục hồi ở 10:24, rồi chọn status theo định nghĩa đang dùng.

Nếu còn một tập giao dịch chưa đối chiếu, phải nêu rõ phần còn tồn tại. Không kết luận mọi khách hàng đã hết ảnh hưởng chỉ vì các request mới thành công.

### 18.5. Sản phẩm của bài thực hành

Nộp một bản nháp gồm title, severity có lý do, scope đã xác nhận, scope đang điều tra, bằng chứng, các mốc thời gian và nội dung cập nhật. Không cần tạo bản ghi thật.

Người đọc mới phải có thể xác định: chức năng nào lỗi, dữ liệu bao phủ tới đâu, cần huy động ai, điều gì khiến severity thay đổi và cần bằng chứng gì để kết luận tác động kết thúc.

## 19. Những lỗi khai báo thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chờ biết root cause rồi mới khai báo | Phối hợp và ghi nhận bị chậm | Khai báo theo triệu chứng và tác động đã biết, đánh dấu phần chưa xác nhận |
| Mọi monitor đỏ tạo một incident | Tác động bị phân mảnh | Kiểm tra bản ghi đang xử lý và liên hệ giữa các tín hiệu |
| Severity lấy nguyên từ độ ưu tiên monitor | Có thể sai mức huy động | Dùng tiêu chí incident của tổ chức và impact thực tế |
| Unknown bị hiểu thành không nghiêm trọng | Trì hoãn đánh giá lại | Ghi người phân loại, mốc xem lại và nguy cơ còn chưa rõ |
| Một region lỗi được ghi thành toàn cầu | Huy động và thông tin sai phạm vi | Ghi ranh giới quan sát, kiểm tra phần còn lại |
| Không có telemetry được coi là không ảnh hưởng | Bỏ sót tác động | Kiểm tra độ bao phủ và nguồn thay thế |
| Tỷ lệ request đổi thành tỷ lệ người dùng | Sai đối tượng và mẫu số | Giữ đơn vị, cửa sổ và cách đếm |
| Dependency xuất hiện trong trace bị gọi là root cause | Điều tra bị khóa vào giả thuyết sớm | Tách quan sát, giả thuyết và việc xác minh |
| Khai báo lúc nào thì ghi impact bắt đầu lúc đó | Sai thời gian tác động | Giữ riêng declared, detected và impact start |
| Monitor recovery là incident hết ảnh hưởng | Bỏ sót hậu quả còn tồn tại | Kiểm tra phục hồi theo chức năng và dữ liệu liên quan |
| Chữ `[TEST]` được coi là chế độ test | Có thể chạy thông báo hoặc tích hợp thật | Dùng cơ chế Test Incident và kiểm tra tùy chọn |
| Đổi incident type để hạn chế người xem | Quyền xem chưa chắc thay đổi | Kiểm tra visibility và quyền thực tế |

Một bản khai báo không cần dài để đúng. Nó cần phân biệt được dữ kiện, giới hạn và hành động tiếp theo.

## 20. Mẫu bàn giao một bản khai báo có thể tiếp tục điều tra

Mẫu dưới đây là hồ sơ đọc và điền, không phải schema API:

```text
Title:
Loại incident / chế độ test nếu dùng:
Datadog organization/site và visibility:

Triệu chứng:
Chức năng nghiệp vụ:
Service / environment / region:
Đối tượng đã xác nhận bị ảnh hưởng:
Tác động định lượng, đơn vị và mẫu số:
Cửa sổ dữ liệu, múi giờ và giới hạn bao phủ:

Severity hiện tại:
Định nghĩa chính sách được áp dụng:
Lý do và mức chắc chắn:
Thời điểm / lý do thay đổi severity:

Impact bắt đầu:
Căn cứ hoặc khoảng ước lượng:
Detection time và nguồn phát hiện:
Declaration time:
Impact kết thúc và bằng chứng xác nhận, nếu đã có:

Signal / dashboard / logs / traces liên quan:
Giả thuyết đang kiểm tra:
Phạm vi chưa xác minh:
Người điều phối và đầu mối điều tra:
Thời điểm cập nhật tiếp:
Tiêu chí kiểm tra phục hồi:
```

Người học hoàn thành bài khi có thể khai báo từ thông tin chưa đầy đủ mà vẫn biểu đạt trung thực, chọn severity theo định nghĩa đang dùng và mô tả scope với bằng chứng cùng mẫu số rõ ràng. Cần giải thích được vì sao một signal không thay cho impact, Unknown không đồng nghĩa không ảnh hưởng và mốc khai báo không đồng nghĩa mốc bắt đầu tác động.

Một bản ghi incident có ích giúp người mới tham gia hiểu tình huống đủ nhanh để tiếp tục công việc. Cập nhật tác động, phạm vi và lý do phân loại theo dữ kiện mới sẽ giữ hoạt động ứng phó thống nhất trong khi điều tra còn đang diễn ra.
