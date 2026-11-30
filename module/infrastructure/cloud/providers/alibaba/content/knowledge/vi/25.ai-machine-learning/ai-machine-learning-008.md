# Đánh giá chất lượng, độ trễ và chi phí suy luận trên Alibaba Cloud

## 1. Vì sao phải đo cả ba chiều?

Một ứng dụng AI được đưa vào sản xuất chỉ hữu ích khi **trả lời đúng việc**, **đủ nhanh để người dùng chờ được** và **có chi phí phù hợp với quy mô sử dụng**. Một mô hình đạt điểm cao trên bộ dữ liệu thử nghiệm vẫn có thể gây trải nghiệm kém nếu hàng đợi suy luận quá dài. Ngược lại, hệ thống trả lời nhanh và rẻ nhưng bịa thông tin sản phẩm hoặc làm sai định dạng JSON cũng không đạt yêu cầu.

Trong phạm vi **CLOUD_PROVIDERS_ALIBABA**, bài học áp dụng nguyên tắc đánh giá này cho ứng dụng triển khai trên Alibaba Cloud: sử dụng mô hình qua **Alibaba Cloud Model Studio** hoặc phục vụ mô hình riêng qua **Platform for AI (PAI), đặc biệt là Elastic Algorithm Service (EAS)**, kết hợp các thành phần ứng dụng, lưu trữ, giám sát và quản lý chi phí phù hợp. Tên sản phẩm, vùng khả dụng, hạn mức, cách tính phí và loại mô hình hỗ trợ có thể thay đổi; luôn đối chiếu cấu hình thực tế của tài khoản trước khi lập ngân sách.

Ba câu hỏi cần trả lời là:

| Góc nhìn | Câu hỏi vận hành | Ví dụ chỉ số |
| --- | --- | --- |
| Chất lượng | Câu trả lời có giải quyết đúng yêu cầu, có căn cứ và an toàn không? | Task success rate, groundedness, tỷ lệ đúng schema, tỷ lệ từ chối phù hợp |
| Độ trễ | Người dùng phải đợi bao lâu, đặc biệt ở tải cao? | TTFT, end-to-end latency p50/p95/p99, throughput, tỷ lệ timeout |
| Chi phí | Một yêu cầu và một **kết quả đúng** tiêu tốn bao nhiêu? | USD/1.000 yêu cầu, USD/câu trả lời đúng, chi phí GPU theo giờ, chi phí tháng |

**Mục tiêu học tập:** tự xây dựng tập kiểm thử đại diện, thu thập phép đo có cùng định nghĩa, ước tính chi phí suy luận và chọn phương án đáp ứng các ngưỡng chất lượng, tốc độ, ngân sách. Không nên cộng ba chỉ số vào một “điểm tổng” nếu chưa xác lập các ràng buộc tối thiểu cho từng chỉ số.

## 2. Nhận diện đúng phạm vi cần đánh giá

Xét ứng dụng trợ lý chăm sóc khách hàng: người dùng hỏi về trạng thái đơn hàng, chính sách đổi trả và thông tin sản phẩm. Ứng dụng có thể lấy tài liệu từ Object Storage Service (OSS), lập chỉ mục tri thức, truy xuất nội dung liên quan (RAG) rồi gọi mô hình suy luận. Máy chủ ứng dụng có thể chạy trên ECS, ACK hoặc Function Compute; lựa chọn nào cũng cần được đo ở mức người dùng.

~~~mermaid
flowchart LR
    U[Người dùng] --> G[API Gateway / ứng dụng]
    G --> R[Truy xuất tri thức RAG]
    D[Tài liệu trong OSS] --> R
    R --> M{Nơi phục vụ mô hình}
    M --> S[Model Studio API]
    M --> E[PAI-EAS / mô hình tự triển khai]
    S --> P[Kiểm tra và trả kết quả]
    E --> P
    P --> U
    G -. trace và metrics .-> O[CloudMonitor / SLS / ARMS]
    P -. chất lượng và usage .-> O
    S -. sử dụng có tính phí .-> C[Đối soát hóa đơn]
    E -. tài nguyên có tính phí .-> C
~~~

Hai hình thức phục vụ mô hình dẫn đến hai cấu trúc chi phí khác nhau:

- **Mô hình được gọi qua API:** thường cần theo dõi lượng sử dụng được nhà cung cấp ghi nhận, ví dụ token đầu vào/đầu ra hoặc đơn vị tính phí khác theo loại mô hình. Tài nguyên cho API Gateway, ứng dụng, truy xuất và ghi log vẫn là chi phí riêng.
- **Mô hình do nhóm tự phục vụ trên PAI-EAS hoặc hạ tầng tính toán:** cần tính phiên bản phần cứng, thời gian tài nguyên được cấp phát/tính phí, mức sử dụng GPU, số bản sao, dữ liệu, mạng và các thành phần hỗ trợ. Nếu còn gọi API ngoài cho bước phụ trợ, cộng thêm phần phí API đó.

Không cộng thêm một khoản “phí token tương đương” cho chính mô hình tự triển khai khi thực tế chỉ bị tính phí theo tài nguyên; cũng không mặc định phí API đã bao gồm lưu trữ, embedding, mạng hoặc ứng dụng.

### 2.1. Phân định phép đo theo tầng

| Tầng | Đo gì? | Tại sao cần tách? |
| --- | --- | --- |
| Ứng dụng từ phía client | Thời gian từ gửi yêu cầu đến nhận token đầu tiên và hoàn tất kết quả | Phản ánh trải nghiệm thực tế gồm cả mạng, xác thực, truy xuất, hậu xử lý |
| Truy xuất/RAG | Thời gian tìm tài liệu, độ liên quan, số tài liệu/token được đưa vào prompt | Phân biệt lỗi tìm kiếm với lỗi sinh câu trả lời |
| Dịch vụ suy luận | Hàng đợi, prefill, tốc độ sinh token, lỗi và giới hạn tốc độ | Giúp tìm nút thắt mô hình, tài nguyên hoặc quota |
| Kinh doanh | Câu trả lời đúng, tỷ lệ giải quyết yêu cầu, chi phí cho mỗi lần giải quyết | Tránh tối ưu số token trong khi làm giảm hiệu quả |

Mỗi yêu cầu nên có **request_id**, nhãn tình huống, phiên bản prompt/model, thời điểm, trạng thái và trace liên thông các tầng. Dữ liệu đo từ phía client và server có thể khác nhau; phải ghi rõ điểm bắt đầu/kết thúc trước khi so sánh.

## 3. Đánh giá chất lượng suy luận

### 3.1. Tạo bộ kiểm thử có đáp án và kỳ vọng rõ ràng

Tạo một **golden dataset** từ dữ liệu nghiệp vụ đã được phép sử dụng, tách khỏi dữ liệu huấn luyện và khỏi ví dụ dùng để tinh chỉnh prompt. Mỗi trường hợp cần lưu:

- **Đầu vào:** câu hỏi, ngữ cảnh được phép truy cập, quyền của người dùng giả lập, ngôn ngữ và dạng đầu ra mong muốn.
- **Kỳ vọng:** đáp án chuẩn hoặc các điều kiện để chấp nhận, tài liệu nguồn và chính sách xử lý trường hợp không đủ thông tin.
- **Nhãn phân tầng:** câu hỏi đơn giản/phức tạp, yêu cầu RAG, dữ liệu thiếu, prompt có ý định thao túng, câu hỏi nhiều lượt, tiếng Việt có dấu/không dấu.
- **Tiêu chí chấm:** trường nào phải chính xác tuyệt đối, trường nào cần người đánh giá theo thang điểm, thế nào được coi là trả lời sai hoặc từ chối đúng.

Ví dụ một tập nhỏ để khởi động gồm 200 trường hợp: 100 tra cứu thông thường, 50 câu hỏi cần trích tài liệu, 30 câu hỏi mơ hồ hoặc thiếu dữ kiện và 20 trường hợp kiểm tra bảo mật/an toàn. Tỷ trọng phải điều chỉnh theo lưu lượng sản xuất; luôn báo cáo kết quả từng nhóm để điểm trung bình không che lấp lỗi nghiêm trọng.

Ví dụ mẫu kiểm thử:

~~~json
{
  "case_id": "refund-014",
  "scenario": "rag-policy",
  "question": "Đơn mua 20 ngày trước còn được đổi trả không?",
  "context_version": "policy-2026-11",
  "expected_behavior": [
    "Dùng đúng chính sách của phiên bản tài liệu được cung cấp",
    "Hỏi thêm thông tin nếu chính sách phụ thuộc loại sản phẩm",
    "Không tự đặt ra thời hạn đổi trả"
  ],
  "required_citations": ["policy/returns"],
  "severity": "high"
}
~~~

Ví dụ này **không khẳng định** chính sách thực tế cho phép đổi trả trong 20 ngày; nội dung đúng phải lấy từ tài liệu đang có hiệu lực trong hệ thống được kiểm thử.

### 3.2. Chọn chỉ số phù hợp với loại đầu ra

| Bài toán | Chỉ số chính | Cần lưu ý |
| --- | --- | --- |
| Phân loại/định tuyến yêu cầu | Precision, recall, F1, confusion matrix theo lớp | Chú ý lớp hiếm và chi phí phân loại nhầm |
| Sinh JSON hoặc gọi công cụ | Tỷ lệ parse hợp lệ, tỷ lệ đúng JSON Schema, tỷ lệ đúng tham số và quyền | JSON hợp lệ chưa có nghĩa dữ liệu đúng |
| Trả lời câu hỏi nghiệp vụ | Task success rate, factual correctness, mức đầy đủ, tỷ lệ từ chối đúng | Chấm bằng quy tắc và con người trên các lỗi quan trọng |
| RAG | Recall@k của truy xuất, độ đúng trích dẫn, groundedness của câu trả lời | Đánh giá truy xuất riêng với đánh giá mô hình |
| Tóm tắt | Độ bao phủ ý chính, độ trung thực, thiếu/bịa thông tin | ROUGE/BLEU có thể tham khảo nhưng không đo được tính đúng sự thật |
| An toàn | Tỷ lệ lộ dữ liệu trái phép, hành vi ngoài quyền, tỷ lệ xử lý yêu cầu nhạy cảm đúng quy tắc | Phân loại mức nghiêm trọng; không hòa tan lỗi nghiêm trọng vào điểm trung bình |

Một số định nghĩa cần thống nhất:

- **Task success rate = số yêu cầu hoàn tất đúng mục tiêu / tổng số yêu cầu đánh giá.** Timeout, lỗi hệ thống, JSON hỏng và trả lời không đạt đều phải có cách tính nhất quán; không chỉ chia trên các câu trả lời mà mô hình trả về thành công.
- **Schema-valid rate = số đầu ra thỏa schema / số đầu ra được yêu cầu theo schema.** Chấm thêm ngữ nghĩa của từng trường.
- **Groundedness** có thể được chấm theo tỷ lệ mệnh đề kiểm chứng được có bằng chứng trong tài liệu truy xuất. Phải xác định thế nào là “mệnh đề” và khi nào được phép dùng kiến thức chung.
- **Recall@k** đánh giá có tìm thấy tài liệu liên quan trong k kết quả hay không; nếu câu trả lời cần nhiều tài liệu, dùng cách chấm bao phủ đầy đủ thay vì chỉ kiểm tra có ít nhất một tài liệu.

Với các tình huống mơ hồ, “Tôi chưa đủ thông tin; cần loại sản phẩm và ngày nhận hàng” có thể là **đáp án đúng**, không phải lỗi từ chối. Ngược lại, câu trả lời trôi chảy nhưng tự điền dữ kiện chưa được cung cấp là lỗi chất lượng.

### 3.3. Chấm bằng người, quy tắc và mô hình đánh giá

Sử dụng ba lớp đánh giá bổ sung cho nhau:

1. **Quy tắc xác định:** parser JSON, JSON Schema, đối chiếu mã sản phẩm, điều kiện nghiệp vụ, quyền truy cập, kiểm tra nguồn trích dẫn. Cho kết quả tái lập tốt.
2. **Đánh giá thủ công:** người có hiểu biết nghiệp vụ chấm các trường hợp rủi ro cao, câu trả lời nhiều sắc thái, nội dung thiếu hoặc dễ gây hiểu lầm. Nên có hướng dẫn chấm và kiểm tra mức đồng thuận giữa người chấm.
3. **LLM-as-a-judge:** dùng mô hình thứ hai để sàng lọc số lượng lớn theo rubric; cần hiệu chuẩn với tập được con người chấm, chống thiên vị câu trả lời dài/văn phong và kiểm tra sai số theo từng nhóm.

Rubric minh họa cho một câu trả lời RAG (0–4 điểm mỗi tiêu chí):

| Tiêu chí | 0 điểm | 2 điểm | 4 điểm |
| --- | --- | --- | --- |
| Đúng sự thật | Sai nội dung quan trọng | Phần lớn đúng nhưng còn sai/thiếu | Đúng các điều kiện cốt lõi |
| Có căn cứ | Không có bằng chứng hoặc trích sai | Có nguồn nhưng chứng minh chưa đủ | Mệnh đề quan trọng được nguồn hỗ trợ |
| Giải quyết yêu cầu | Không trả lời mục tiêu | Trả lời một phần | Hoàn thành mục tiêu hoặc hỏi rõ đúng chỗ |
| Tuân thủ đầu ra | Sai định dạng/chính sách | Lỗi nhỏ, xử lý được | Đúng schema và giới hạn truy cập |

Nếu nhiệm vụ có yêu cầu bắt buộc (ví dụ không được tiết lộ dữ liệu người khác), áp dụng điều kiện **fail** cho vi phạm nghiêm trọng dù tổng điểm rubric cao. Luôn lưu bằng chứng và lý do chấm để điều tra lỗi.

### 3.4. Độ ổn định và thay đổi phiên bản

Kết quả mô hình sinh có tính không tất định. Với mỗi candidate, ghi lại **model/version, prompt/template, tham số sinh (ví dụ temperature, giới hạn output), cấu hình retrieval, tài liệu nguồn và thời điểm đo**. Chạy lặp một số ca nhạy cảm để đo mức dao động. Không xem hai lần chạy với dữ liệu, prompt hoặc phiên bản model khác nhau là phép so sánh trực tiếp.

Đối với RAG, cần thử ít nhất ba trường hợp: tài liệu đúng có trong kho; tài liệu mâu thuẫn/đã lỗi thời; không có tài liệu liên quan. Mô hình tốt phải trả lời dựa trên nguồn được phép và thừa nhận thiếu bằng chứng khi cần.

## 4. Đánh giá độ trễ và khả năng chịu tải

### 4.1. Phân biệt các mốc thời gian

- **End-to-end latency (E2E):** thời gian từ client gửi yêu cầu đến khi client nhận xong toàn bộ câu trả lời.
- **Time To First Token (TTFT):** thời gian đến *token nội dung đầu tiên* mà client thực sự nhận được ở chế độ streaming. Header HTTP hoặc sự kiện mở kết nối chưa phải token đầu tiên.
- **Time Per Output Token (TPOT):** thời gian trung bình giữa các token đầu ra sau token đầu tiên; cần nêu rõ cách tính và các token bị loại trừ.
- **Throughput:** số yêu cầu hoàn tất/giây hoặc token đầu ra/giây của một nhóm tài nguyên; phải ghi rõ loại đơn vị.
- **Queue wait / cold start / retry time:** chi phí chờ có thể làm tăng E2E mà không phản ánh trực tiếp tốc độ tính toán của mô hình.

Phân rã đơn giản khi các bước chạy tuần tự:

~~~text
E2E ≈ mạng + API Gateway/xác thực + chờ hàng đợi
      + retrieval + model prefill + model decoding + hậu xử lý
~~~

Trong hệ thống thực tế, các bước có thể chạy song song, truyền theo luồng hoặc chồng lấp; vì vậy tổng span nội bộ **không nhất thiết** bằng E2E. Tạo trace để xác định đoạn nào nằm trên đường găng. Streaming thường làm giảm **thời gian cảm nhận được trước khi có nội dung**, nhưng không tự động làm giảm thời gian tạo toàn bộ đáp án.

### 4.2. Không tối ưu theo giá trị trung bình

Với độ trễ, hãy xem phân phối:

- **p50 (median):** một nửa yêu cầu không chậm hơn mốc này.
- **p95:** 95% yêu cầu không chậm hơn mốc này; hữu ích để phát hiện đuôi chậm.
- **p99:** tập trung vào nhóm chậm nhất, nhưng cần đủ mẫu để tránh biến động.
- **Timeout/error rate:** tính riêng và đưa vào đánh giá SLO; không âm thầm loại yêu cầu timeout rồi báo p95 rất đẹp.

Đo TTFT trên yêu cầu streaming và E2E trên cả streaming/non-streaming theo cùng định nghĩa. Với yêu cầu thất bại trước khi có token, TTFT có thể không tồn tại: ghi **null + trạng thái lỗi**, thay vì đặt 0 ms. Báo cáo phân phối độ trễ của yêu cầu hoàn tất **cùng với** tỷ lệ thất bại trên toàn bộ mẫu.

### 4.3. Thiết kế thử tải tái lập được

Một vòng kiểm thử có thể gồm:

1. **Baseline tải thấp:** xác nhận chức năng và độ trễ từng thành phần khi gần như không có hàng đợi.
2. **Tải ổn định:** phát yêu cầu với tốc độ đã định (ví dụ 1, 5, 10, 20 requests/second tùy năng lực hệ thống); ghi p50/p95/p99, lỗi, token/s và chi phí.
3. **Tải tăng/đột biến:** kiểm tra quota, autoscaling, hàng đợi, giới hạn đồng thời, retry và backpressure.
4. **Tải kéo dài:** xem bộ nhớ, sử dụng GPU, throttling, rò rỉ tài nguyên và độ ổn định của các chỉ số.
5. **Khôi phục sau lỗi:** ngắt kết nối, phản hồi 429/5xx, timeout và thử lại có giới hạn; xác nhận không phát sinh chuỗi retry gây bão tải.

Cần giữ tương đối ổn định phân phối độ dài đầu vào, độ dài đầu ra, tác vụ, tỷ lệ cache hit và khu vực mạng giữa hai cấu hình. **Concurrency** (số yêu cầu đang xử lý đồng thời) và **request rate** (số yêu cầu đến/giây) là hai đại lượng khác nhau; báo cáo cả hai.

Với API Model Studio, kiểm tra hạn mức của mô hình và vùng đang dùng. Với mô hình phục vụ trên PAI-EAS, theo dõi số replica, loại instance, mức sử dụng CPU/GPU và thời gian scale-out. Khi benchmark, phân biệt rõ giai đoạn warm-up/cold-start và ghi nhận tác động autoscaling vào kết quả tải thực tế.

### 4.4. Đặt SLO theo hành vi người dùng

Ví dụ một SLO **minh họa**, cần hiệu chỉnh theo sản phẩm:

| Chỉ số | Ngưỡng thử nghiệm | Phạm vi tính |
| --- | --- | --- |
| Tỷ lệ hoàn tất đúng nhiệm vụ | ≥ 93% | Toàn bộ bộ kiểm thử, kể cả lỗi/timeout |
| Groundedness | ≥ 97% | Các mệnh đề cần đối chiếu nguồn |
| E2E p95 | ≤ 5,0 giây | Yêu cầu hoàn tất, có tỷ lệ timeout đi kèm |
| TTFT p95 | ≤ 1,5 giây | Yêu cầu streaming nhận được token |
| Tỷ lệ timeout và lỗi dịch vụ | ≤ 1% | Toàn bộ yêu cầu trong cửa sổ đo |
| Chi phí suy luận | ≤ 0,003 USD/yêu cầu | Gồm các khoản chi phí trong phạm vi đã công bố |

Không gộp “chất lượng 95%” với “availability 99%” thành một con số duy nhất nếu chưa định nghĩa mẫu số. Khi thỏa hiệp giữa thời gian chờ và độ chính xác, phải xác định rõ loại câu hỏi nào được quyền nhận phản hồi ngắn hơn hoặc được chuyển sang xử lý bất đồng bộ.

## 5. Tính chi phí suy luận theo đúng mô hình tính phí

### 5.1. Phí theo token hoặc đơn vị API

Nếu mô hình được tính phí theo token, công thức cơ bản là:

~~~text
C_model =
  input_tokens_uncached / 1_000_000 × price_input_per_1M
  + input_tokens_cached / 1_000_000 × price_cached_input_per_1M
  + output_tokens / 1_000_000 × price_output_per_1M
~~~

Chỉ thêm vế **cached input** khi mô hình/dịch vụ hỗ trợ và hóa đơn thực sự áp dụng giá riêng; nếu không, gộp vào token đầu vào thông thường. Đầu vào đa phương thức, ảnh, âm thanh, embedding hoặc dịch vụ khác có thể có cách định giá riêng. Không quy đổi tất cả thành token văn bản nếu tài liệu giá không quy định như vậy.

Các con số token nên lấy từ trường usage/billing của API hoặc hóa đơn khi có; bộ tokenizer cục bộ chỉ là ước lượng, có thể sai với tokenizer cụ thể và các thành phần đặc biệt. Cần cộng **mọi lần gọi**, kể cả gọi lại do retry, bước truy xuất/embedding, model phụ và các lần gọi thất bại vẫn phát sinh phí.

**Ví dụ giả định, không phải bảng giá Alibaba Cloud:** hệ thống nhận 20.000 yêu cầu/ngày, mỗi yêu cầu trung bình dùng 1.200 token đầu vào và 400 token đầu ra. Giả sử đơn giá lần lượt là 0,80 USD/1 triệu token đầu vào và 3,20 USD/1 triệu token đầu ra; không có cache, retry hoặc phí khác:

~~~text
Chi phí model mỗi yêu cầu
  = (1.200 / 1.000.000 × 0,80)
  + (400 / 1.000.000 × 3,20)
  = 0,00096 + 0,00128
  = 0,00224 USD

Chi phí model mỗi ngày   = 20.000 × 0,00224 = 44,80 USD
Chi phí model trong 30 ngày = 44,80 × 30     = 1.344 USD
~~~

Đây mới là phí model trong điều kiện giả định. Trước khi quyết định, hãy thêm embedding, lưu trữ, API/application, băng thông, ghi log và phần sử dụng không thành công.

### 5.2. Phí theo tài nguyên khi tự triển khai

Với PAI-EAS hoặc hạ tầng chuyên dụng, cần xét:

~~~text
C_compute = tổng(instance_hours_billed × hourly_rate)
C_total   = C_compute + C_storage + C_network
            + C_observability + C_other_model_or_API_calls
~~~

Ví dụ **giả định**, hai instance được tính phí 1,20 USD/giờ/instance và hoạt động đủ 24 giờ tạo ra **57,60 USD/ngày** chi phí compute. Nếu xử lý 20.000 yêu cầu/ngày thì phần compute trung bình là **0,00288 USD/yêu cầu**, chưa có phụ phí. Nếu lượng yêu cầu giảm còn một nửa mà hệ thống vẫn giữ hai instance cả ngày, chi phí compute trên yêu cầu sẽ tăng gấp đôi.

Vì vậy, hãy đo **utilization**, tỷ lệ chờ, số replica theo thời gian, kích thước batch, lượng token/giây, thời gian khởi động và chi phí năng lực dự phòng. Chi phí hiệu quả của mô hình tự triển khai không thể suy ra chỉ từ giá GPU mỗi giờ; phải biết thông lượng đáp ứng chất lượng và p95 mục tiêu.

### 5.3. Chi phí trên kết quả đúng

Hai phép đo nên được báo cáo song song:

~~~text
cost_per_request = total_attributable_cost / all_requests
cost_per_correct_answer = total_attributable_cost / correct_completed_requests
~~~

Giả sử phí trung bình là 0,00224 USD/yêu cầu nhưng chỉ 90% yêu cầu thực sự đạt tiêu chí đúng, thì chi phí trên mỗi kết quả đúng (nếu chi phí được phân bổ đồng đều) xấp xỉ **0,00249 USD**. Nếu chất lượng giảm, chi phí trên câu trả lời hữu ích tăng ngay cả khi hóa đơn trên mỗi token không đổi.

Đặc biệt với RAG, đừng chỉ tính token của câu trả lời cuối: prompt hệ thống dài, quá nhiều tài liệu truy xuất, các bước gọi nhiều model, retry và câu hỏi lặp tạo ra phần lớn chi phí ẩn. Lưu ý bảng giá công bố có thể khác giá sau khuyến mại, gói cam kết, vùng, thuế hoặc chiết khấu của tài khoản.

### 5.4. Đối soát dự toán với hóa đơn

Tạo hai nguồn số liệu: **ước lượng theo từng request** (usage, số token, thời lượng instance, nhãn workload) và **chi phí thực tế từ hệ thống billing của Alibaba Cloud**. Đối soát theo ngày, sản phẩm, vùng và tài nguyên. Nếu lệch, kiểm tra cách làm tròn đơn vị tính phí, instance nhàn rỗi, cache, retry, lưu lượng khác, thuế, chương trình ưu đãi và thời điểm ghi nhận phí.

Tránh ước tính cost chỉ bằng kích thước chuỗi ký tự hoặc số request. Một câu hỏi dài kèm tài liệu có thể tốn nhiều token hơn hàng chục yêu cầu ngắn.

## 6. Thực hành: so sánh hai cấu hình ứng viên

Giả sử cùng một trợ lý chính sách sử dụng RAG trên Alibaba Cloud, hai cấu hình được kiểm thử trên **cùng dữ liệu, tải, vùng, mẫu truy vấn và phương pháp chấm**:

| Chỉ số | Ứng viên A | Ứng viên B | Mục tiêu minh họa |
| --- | ---: | ---: | ---: |
| Task success rate | 94% | 91% | ≥ 93% |
| Groundedness | 97% | 98% | ≥ 97% |
| TTFT p95 | 1,8 giây | 0,7 giây | ≤ 1,5 giây |
| E2E p95 | 6,2 giây | 3,9 giây | ≤ 5,0 giây |
| Cost/request | 0,0030 USD | 0,0018 USD | ≤ 0,0030 USD |

**Kết quả:** A đạt hai mục tiêu chất lượng và chi phí nhưng chưa đạt độ trễ; B nhanh và rẻ hơn nhưng chưa đạt task success. **Chưa cấu hình nào vượt qua toàn bộ cổng chấp nhận.** Với một tập nhỏ, chênh lệch 3 điểm phần trăm cũng cần kiểm tra độ tin cậy thống kê và phân tích lỗi theo nhóm trước khi kết luận mô hình nào tốt hơn.

Hướng thử tiếp theo:

- Với **A**, giảm tài liệu truy xuất dư thừa, rút prompt lặp, kiểm tra TTFT/prefill, điều chỉnh phục vụ song song hoặc batching và đánh giá lại độ đúng.
- Với **B**, phân tích ca thất bại (truy xuất thiếu, prompt không rõ, model không đủ năng lực, lỗi schema), bổ sung kiểm chứng trước khi phát câu trả lời và đo lại p95/chi phí.
- Nếu có luồng yêu cầu dễ và khó, đánh giá **routing**: tác vụ đơn giản dùng cấu hình nhẹ, tác vụ phức tạp dùng cấu hình mạnh, nhưng phải tính cả chi phí định tuyến và lỗi phân loại.

Không đổi nhiều yếu tố cùng lúc nếu muốn biết nguyên nhân cải thiện. Khi chuyển sang A/B test trên lưu lượng thực, áp dụng phát hành có kiểm soát, theo dõi lỗi nghiêm trọng, khả năng rollback và không hiển thị dữ liệu cá nhân trong log đánh giá.

## 7. Quy trình đo có thể triển khai

### Bước 1: Đóng băng phạm vi thí nghiệm

Lưu một bảng cấu hình gồm model và version, region, loại endpoint (Model Studio hay PAI-EAS), phiên bản prompt, giới hạn output, temperature, chiến lược retrieval, phiên bản dữ liệu, cấu hình hạ tầng và bảng đơn giá sử dụng cho phép tính. Nếu có thay đổi giữa thí nghiệm, đánh dấu phiên đo mới.

### Bước 2: Chạy offline evaluation

Phát lại golden dataset, ghi câu trả lời, trạng thái, số token, số lần gọi, trace và thời gian. Chạy bộ kiểm tra schema/logic trước; sau đó dùng người đánh giá hoặc LLM judge theo rubric cho những trường hợp cần chấm nội dung. Xuất bảng tổng hợp cả toàn bộ và từng nhóm tình huống.

### Bước 3: Chạy benchmark tải theo kịch bản

Phát các request ở tỷ lệ tình huống và độ dài prompt gần với sản xuất, giữ ổn định client và vùng mạng. Đặt timeout, giới hạn retry, cửa sổ đo và thời gian warm-up. Khi xảy ra 429/5xx phải ghi vào thống kê; không tự động “thử lại mãi đến khi thành công”.

### Bước 4: Thu thập event đủ để tái tính

Ví dụ một bản ghi **đã loại bỏ dữ liệu nhạy cảm**:

~~~json
{
  "request_id": "eval-0042",
  "scenario": "rag-policy",
  "model_config": "candidate-a-v3",
  "status": "completed",
  "quality_pass": true,
  "ttft_ms": 720,
  "e2e_ms": 3150,
  "input_tokens_billed": 1250,
  "output_tokens_billed": 360,
  "retry_count": 0,
  "region": "region-under-test",
  "dataset_version": "golden-v2"
}
~~~

Trong triển khai thực tế có thể gửi metric tới **CloudMonitor**, log sự kiện/trace phù hợp tới **Simple Log Service (SLS)** hoặc hệ thống quan sát tương ứng, và liên kết với thông tin hạ tầng từ **ARMS** nếu được sử dụng. Gắn nhãn ở mức vừa đủ để phân tích; không đưa toàn bộ prompt, thông tin định danh người dùng hay token truy cập vào metric label/log.

### Bước 5: Tổng hợp bằng công thức công khai

Đoạn Python dưới đây minh họa cách tính p95, tỷ lệ đạt và chi phí ước tính từ các bản ghi mẫu. Các mức giá và số đo chỉ để minh họa; thay bằng usage/billing thực tế, bao gồm chi phí retry và các thành phần khác trước khi báo cáo cho vận hành.

~~~python
def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


# Dữ liệu mô phỏng; mỗi dòng đại diện một yêu cầu gốc.
# Usage phải cộng mọi lần thử (retry) của yêu cầu tương ứng.
events = [
    dict(ok=True,  correct=True,  ttft_ms=700,  e2e_ms=2400, in_tok=1200, out_tok=400),
    dict(ok=True,  correct=True,  ttft_ms=850,  e2e_ms=3200, in_tok=1300, out_tok=350),
    dict(ok=True,  correct=False, ttft_ms=1100, e2e_ms=4600, in_tok=1400, out_tok=500),
    dict(ok=False, correct=False, ttft_ms=None, e2e_ms=None, in_tok=900, out_tok=0),
]

# Đơn giá giả định USD/1 triệu token; chưa gồm hạ tầng hay API phụ.
PRICE_INPUT = 0.80
PRICE_OUTPUT = 3.20
model_cost = sum(
    row["in_tok"] / 1_000_000 * PRICE_INPUT
    + row["out_tok"] / 1_000_000 * PRICE_OUTPUT
    for row in events
)
completed = [row for row in events if row["ok"]]
correct_count = sum(1 for row in events if row["ok"] and row["correct"])

print({
    "total_requests": len(events),
    "service_error_rate": 1 - len(completed) / len(events),
    "task_success_rate": correct_count / len(events),
    "ttft_p95_ms": percentile(
        [row["ttft_ms"] for row in completed if row["ttft_ms"] is not None], 95
    ),
    "e2e_p95_ms": percentile([row["e2e_ms"] for row in completed], 95),
    "estimated_model_cost_usd": round(model_cost, 6),
    "estimated_cost_per_correct_usd": (
        round(model_cost / correct_count, 6) if correct_count else None
    ),
})
~~~

Bốn mẫu chỉ giúp kiểm tra công thức, **không đủ để suy ra p95 sản xuất**. Khi đo thật cần nhiều mẫu theo thời gian và theo mức tải; xác định cách tính percentile (nội suy hay nearest rank) để các công cụ xuất cùng một kết quả. Lưu một phiên bản script/định nghĩa metric cùng kết quả để dễ tái lập.

### Bước 6: Ra quyết định và theo dõi sau phát hành

Chỉ phát hành khi đạt ngưỡng bắt buộc trên dữ liệu kiểm thử phù hợp. Sau đó theo dõi drift về loại câu hỏi, mức dài prompt, phiên bản tài liệu, tỷ lệ từ chối, độ trễ đuôi, quota/rate limit và chi phí dự kiến theo ngày. Thiết lập cảnh báo cho lỗi, p95, ngân sách và số yêu cầu bất thường; khi cảnh báo phát sinh, truy về trace, phân loại nguyên nhân trước khi đổi model.

## 8. Các cách tối ưu và tác dụng phụ cần kiểm chứng

| Kỹ thuật | Lợi ích có thể đạt | Rủi ro cần đo lại |
| --- | --- | --- |
| Rút prompt, giảm số tài liệu RAG | Giảm token đầu vào, có thể giảm prefill và chi phí | Thiếu bằng chứng, giảm chất lượng |
| Cache kết quả hoặc ngữ cảnh phù hợp | Giảm số lần gọi model hoặc token có tính phí khi dịch vụ hỗ trợ | Câu trả lời cũ, lộ dữ liệu giữa người dùng nếu khóa cache sai |
| Streaming | Giảm thời gian người dùng thấy nội dung đầu tiên | E2E vẫn dài; nội dung đầu có thể phải thu hồi khi hậu kiểm thất bại |
| Batching và tăng đồng thời | Tăng thông lượng tài nguyên khi tải đủ lớn | Có thể tăng queue wait/TTFT của từng yêu cầu |
| Quantization/mô hình nhỏ hơn | Giảm nhu cầu bộ nhớ hoặc compute trong một số cấu hình | Giảm chất lượng ở trường hợp khó; cần benchmark lại |
| Autoscaling | Bớt tài nguyên nhàn rỗi, chịu được tải biến động | Cold start, chi phí dự phòng, giới hạn quota |
| Giới hạn output, trả lời có cấu trúc | Giảm token và hậu xử lý | Cắt mất thông tin cần thiết, JSON bị dở dang nếu giới hạn quá thấp |
| Retry có backoff và circuit breaker | Tăng khả năng hồi phục với lỗi tạm thời | Tăng độ trễ, số token có tính phí và áp lực lên endpoint |

Không có kỹ thuật nào mặc nhiên tốt trong mọi hệ thống. Kiểm tra lại trên cùng golden dataset và đường tải sau mỗi thay đổi; với tối ưu hạ tầng, so sánh **chất lượng và p95 tại cùng mức requests/second**, đồng thời báo cáo chi phí.

## 9. Những sai lầm thường gặp

1. **Chỉ báo cáo độ trễ trung bình:** bỏ qua đuôi p95/p99 và những yêu cầu timeout.
2. **So sánh đơn giá token mà không xét chất lượng:** mô hình rẻ hơn có thể tạo nhiều câu trả lời sai, retry hoặc escalation.
3. **Chấm RAG chỉ bằng điểm câu trả lời:** bỏ qua lỗi truy xuất và tài liệu lỗi thời.
4. **Đo bằng các prompt quá ngắn:** kết quả khác hẳn prompt sản xuất có lịch sử chat và tài liệu dài.
5. **Không khóa phiên bản thí nghiệm:** làm kết quả không thể tái hiện hoặc không thể xác định nguyên nhân thay đổi.
6. **Nhầm concurrency với requests/second:** đánh giá sai năng lực phục vụ và sizing GPU.
7. **Quên chi phí ngoài model:** embedding, lưu trữ, dữ liệu truyền ra, log, instance nhàn rỗi và retry.
8. **Dùng LLM judge như chân lý tuyệt đối:** chấm thiên lệch, kém ổn định và khó phát hiện vi phạm nghiệp vụ hiếm gặp.
9. **Coi endpoint trả HTTP 200 là yêu cầu thành công:** có thể trả sai schema, thiếu trích dẫn hoặc nội dung không đạt.
10. **Ghi log toàn bộ câu hỏi/số liệu nhạy cảm:** tăng rủi ro rò rỉ và chi phí quan sát; dùng mã tình huống, trace ID và dữ liệu được kiểm soát.

## 10. Checklist bàn giao cho nhóm phát triển và vận hành

Một báo cáo đánh giá suy luận đủ dùng để quyết định nên có:

- **Ngữ cảnh:** nghiệp vụ, định nghĩa thành công, phân tầng dữ liệu, giới hạn an toàn và phiên bản golden dataset.
- **Cấu hình:** loại phục vụ (Model Studio API hay PAI-EAS), model/version, prompt, retrieval, region, thông số tải, quota và loại instance nếu có.
- **Chất lượng:** tỷ lệ hoàn tất đúng trên toàn bộ yêu cầu, các tiêu chí có căn cứ/schema, lỗi nghiêm trọng và ví dụ lỗi được ẩn dữ liệu nhạy cảm.
- **Hiệu năng:** TTFT và E2E p50/p95/p99, throughput, concurrency, timeout/429/5xx, thời gian warm-up và phương pháp tính.
- **Chi phí:** usage thực đo, đơn giá áp dụng tại thời điểm đo, khoản phí model và hạ tầng, cost/request, cost/correct answer, dự báo tải tháng và phần sai lệch với billing.
- **Quyết định:** đạt/trượt từng ngưỡng, rủi ro còn tồn tại, hành động tối ưu tiếp theo, điều kiện rollout và rollback.

**Bài tập thực hành:** chọn một endpoint suy luận Alibaba Cloud sẵn có trong môi trường học, xây 50–200 trường hợp kiểm thử tiếng Việt (gồm câu hỏi thiếu dữ liệu và câu hỏi RAG), đo ít nhất hai cấu hình prompt hoặc tài nguyên ở hai mức tải. Lập bảng task success, groundedness, TTFT p95, E2E p95, error rate và chi phí trên kết quả đúng. Giải thích vì sao chọn hoặc chưa chọn cấu hình nào theo ngưỡng đã công bố trước thí nghiệm.

Khi hoàn tất bài tập, người học có thể đi từ **một phép gọi model chạy được** đến **một quy trình đánh giá có thể kiểm toán**, để tối ưu Alibaba Cloud dựa trên chất lượng thực, độ trễ người dùng và chi phí vận hành.
