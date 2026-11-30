# Độ trễ trung bình, phân vị và thông lượng

Một dịch vụ có thể xử lý hàng trăm yêu cầu mỗi giây nhưng vẫn khiến nhiều người dùng phải chờ lâu. Ngược lại, một chương trình trả lời rất nhanh khi chỉ có một người dùng chưa chắc giữ được tốc độ khi nhiều người truy cập đồng thời. Để hiểu hiệu năng, cần phân biệt ba khái niệm: **độ trễ (latency)** của một thao tác, **các thống kê mô tả phân bố độ trễ** và **thông lượng (throughput)** trong một khoảng thời gian.

Các khái niệm này nối kiến thức nền tảng khoa học máy tính với vận hành thực tế: độ phức tạp thuật toán ảnh hưởng thời gian xử lý khi đầu vào tăng; hệ điều hành quyết định thời điểm một luồng được cấp CPU; bộ nhớ và đĩa ảnh hưởng thời gian truy xuất; mạng bổ sung độ trễ truyền; cơ sở dữ liệu có thể phải đợi khóa; còn hàng đợi hình thành khi tốc độ yêu cầu đến gần hoặc vượt khả năng xử lý.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt độ trễ phía người dùng, độ trễ phía máy chủ, thời gian phục vụ và thời gian chờ.
2. Tính và diễn giải **trung bình**, **trung vị p50**, **p95**, **p99** và nhận biết khi nào mỗi chỉ số gây hiểu lầm.
3. Tính **thông lượng theo giây** và phân biệt lưu lượng yêu cầu, yêu cầu thành công, lỗi và số thao tác nghiệp vụ.
4. Giải thích mối liên hệ giữa lưu lượng, thời gian phản hồi và số thao tác đang xử lý bằng **định luật Little**.
5. Hiểu vì sao hàng đợi, tranh chấp tài nguyên và tải cao tạo ra **đuôi độ trễ (tail latency)**.
6. Thiết kế phép đo, thử tải, điều tra nút thắt và đề xuất cải thiện có thể kiểm chứng.
7. Tránh cộng hoặc lấy trung bình các phân vị một cách sai và biết giới hạn của dữ liệu mẫu.

## 2. Độ trễ là thời gian của một thao tác, nhưng phải xác định điểm bắt đầu và kết thúc

**Độ trễ (latency)** là khoảng thời gian trôi qua giữa một sự kiện bắt đầu và một sự kiện kết thúc đã được định nghĩa. Thường đo bằng mili giây (ms), giây (s) hoặc micro giây (µs).

Ví dụ với yêu cầu `GET /api/lessons`:

- **Độ trễ đầu cuối phía client:** tính từ khi client bắt đầu gửi yêu cầu đến khi nhận đủ phản hồi cần thiết. Có thể bao gồm kết nối, DNS/TLS nếu được tính trong cửa sổ đo, mạng, chờ và xử lý phía server.
- **Thời gian phản hồi phía server:** tính từ khi máy chủ nhận yêu cầu đến khi hoàn thành việc trả phản hồi tại ranh giới đo đã chọn. Có thể chưa bao gồm độ trễ trên đường mạng tới thiết bị người dùng.
- **Time to First Byte (TTFB):** thời gian từ mốc client bắt đầu đo đến khi nhận byte đầu tiên; không tương đương với thời gian nhận hết dữ liệu.
- **Thời gian phục vụ (service time):** thời gian cần để tài nguyên thực sự xử lý công việc, trong mô hình có thể tách khỏi thời gian chờ hàng đợi.
- **Thời gian chờ (queueing time):** thời gian công việc đợi tài nguyên hoặc đợi được lập lịch trước khi xử lý.

Mô hình đơn giản:

```text
Thời gian phản hồi ≈ thời gian chờ + thời gian phục vụ

Độ trễ đầu cuối ≈ kết nối/truyền mạng + chờ + xử lý
                  + truyền phản hồi + các chi phí liên quan
```

Dấu `≈` nhắc rằng cách chia giai đoạn phụ thuộc phạm vi đo: một thao tác có thể bao gồm nhiều lần chờ, nhiều lần gọi dịch vụ và nhiều lượt truyền mạng. Không nên cộng lại những chỉ số vốn đã bao gồm lẫn nhau.

```mermaid
flowchart LR
    A[Client gửi yêu cầu] --> B[Mạng và kết nối]
    B --> C[Hàng đợi máy chủ]
    C --> D[Xử lý ứng dụng]
    D --> E[Truy vấn CSDL / I-O]
    E --> F[Tạo và gửi phản hồi]
    F --> G[Client nhận kết quả]
```

Ví dụ: tổng độ trễ một yêu cầu là 240 ms. Nếu thời gian xử lý logic ứng dụng chỉ 15 ms, không thể kết luận hiệu năng đã tốt; phần lớn thời gian có thể nằm ở truy vấn CSDL, khóa, hàng đợi, mạng hoặc dịch vụ phụ thuộc. Vì vậy cần **truy vết từng giai đoạn (tracing)** trước khi tối ưu.

### 2.1. Đơn vị phải nhất quán

- 1 giây = 1.000 mili giây.
- 1 mili giây = 1.000 micro giây.
- Một yêu cầu mất 0,25 giây tương đương 250 ms.
- 100 yêu cầu/giây là một **tốc độ**; 100 ms/yêu cầu là một **khoảng thời gian**. Hai đại lượng này không thể thay thế trực tiếp cho nhau.

Một lỗi thường gặp là biểu diễn số đo trong giây nhưng đặt ngưỡng bằng mili giây, hoặc so sánh p95 của một tuyến API tính tại server với p95 đo từ mạng di động của người dùng.

## 3. Vì sao trung bình chưa đủ?

Giả sử ta ghi lại 10 lần phản hồi của cùng một API, sau khi sắp xếp tăng dần:

| Thứ tự | Độ trễ (ms) |
| ---: | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 14 |
| 4 | 18 |
| 5 | 20 |
| 6 | 25 |
| 7 | 30 |
| 8 | 140 |
| 9 | 230 |
| 10 | 501 |

Tổng thời gian là **1.000 ms**, vậy **độ trễ trung bình cộng (arithmetic mean)**:

\[
\bar{t}=\frac{1}{n}\sum_{i=1}^{n} t_i
       =\frac{1000}{10}=100\ \text{ms}.
\]

Trung bình 100 ms không có nghĩa “yêu cầu điển hình mất khoảng 100 ms”. Trong bảng này **7/10 yêu cầu hoàn thành trong 30 ms**, nhưng ba yêu cầu chậm làm trung bình tăng mạnh.

Trung bình hữu ích để ước lượng tổng thời gian tiêu thụ và là thành phần của một số mô hình hàng đợi. Tuy nhiên, nếu chỉ báo cáo trung bình, người đọc không nhìn thấy số ít yêu cầu có trải nghiệm rất chậm.

### 3.1. Trung vị (median, thường ký hiệu p50)

**Trung vị** là giá trị ở giữa của dữ liệu đã sắp xếp; với số phần tử chẵn, cách tính median thông dụng là trung bình của hai giá trị giữa. Với dãy trên:

\[
\text{median}=\frac{20+25}{2}=22{,}5\ \text{ms}.
\]

**Phân vị 50% (p50)** thường được dùng với ý nghĩa gần như trung vị, nhưng **giá trị cụ thể có thể khác một chút tùy quy ước tính phân vị**. Nếu dùng quy tắc nearest-rank ở phần sau, p50 của 10 mẫu là giá trị thứ 5, tức 20 ms. Cả hai quy ước hợp lệ khi được ghi rõ; không nên so sánh những con số dùng cách nội suy khác nhau mà không giải thích.

Trung vị ít bị một vài giá trị cực lớn kéo lên so với trung bình. Nhưng trung vị cũng có thể che giấu nhóm người dùng bị chậm: trong ví dụ, median chỉ 22,5 ms còn phản hồi chậm nhất tới 501 ms.

### 3.2. Phân vị p90, p95 và p99

**Phân vị (percentile)** mô tả vị trí của giá trị trong phân bố. Diễn giải trực giác: p95 là mốc mà khoảng 95% quan sát nằm ở hoặc dưới mốc đó, theo quy tắc tính và mẫu được chọn.

Một cách tính đơn giản cho dữ liệu hữu hạn là **nearest-rank**:

1. Sắp xếp `n` mẫu theo thứ tự tăng dần.
2. Với `0 < q <= 1`, chọn thứ hạng `r = ceil(q × n)` (đánh số từ 1).
3. Phân vị tương ứng là phần tử ở vị trí `r`.

Theo nearest-rank cho 10 mẫu trên:

| Chỉ số | Thứ hạng | Kết quả | Ý nghĩa trong mẫu |
| --- | ---: | ---: | --- |
| Mean | Không áp dụng | **100 ms** | Tổng độ trễ chia số yêu cầu |
| p50 | `ceil(0,50 × 10) = 5` | **20 ms** | 5/10 mẫu không lớn hơn 20 ms |
| p90 | `ceil(0,90 × 10) = 9` | **230 ms** | 9/10 mẫu không lớn hơn 230 ms |
| p95 | `ceil(0,95 × 10) = 10` | **501 ms** | Vì chỉ có 10 mẫu, p95 bằng mẫu lớn nhất |
| p99 | `ceil(0,99 × 10) = 10` | **501 ms** | Cũng bằng mẫu lớn nhất ở kích thước này |

**Chú ý:** Mười yêu cầu quá ít để ước lượng p99 một cách ổn định. Ví dụ này chỉ giúp tính toán, **không phải bằng chứng thống kê rằng 99% yêu cầu thực tế đều đạt 501 ms**. Với mẫu lớn hơn và đặc điểm tải đại diện, phân vị có ý nghĩa vận hành tốt hơn. Các thư viện có thể áp dụng nội suy, t-digest hoặc histogram thay vì nearest-rank; phải ghi rõ phương pháp nếu cần đối chiếu chính xác.

### 3.3. “Đuôi độ trễ” là gì?

**Tail latency** mô tả nhóm các yêu cầu chậm ở phần cuối phân bố, thường theo dõi bằng p95, p99 hoặc p99.9. Nếu p50 = 40 ms, p99 = 1.200 ms, nghĩa là phần lớn yêu cầu nhanh nhưng một phần nhỏ chậm hơn nhiều.

Đuôi dài có thể xuất hiện do:

- Chờ khóa CSDL hoặc giao dịch kéo dài.
- Bộ thu gom rác (garbage collection), thiếu bộ nhớ hoặc hoán đổi trang.
- Hàng đợi tăng khi CPU, worker pool hoặc kết nối CSDL bận.
- Truy vấn phụ thuộc dữ liệu lớn, chỉ mục không hiệu quả hay cache miss.
- Mạng chập chờn, truyền lại gói, dịch vụ khác phản hồi chậm.
- Chạy nền, khởi động lạnh, điều phối luồng hoặc retry.

Việc p99 cao **không tự chỉ ra nguyên nhân**; cần quan sát tài nguyên và từng chặng xử lý để phân biệt các khả năng.

## 4. Thông lượng: lượng công việc hoàn thành trong một khoảng thời gian

**Thông lượng (throughput)** là lượng công việc một hệ thống hoàn thành trên một đơn vị thời gian. Với API, thông thường đo bằng **yêu cầu/giây (requests per second, RPS)**; với giao dịch nghiệp vụ, có thể dùng **giao dịch/giây (TPS)**; với truyền dữ liệu, dùng byte/giây hoặc bit/giây.

\[
\text{Throughput}=\frac{\text{Số đơn vị công việc hoàn thành}}{\text{Thời gian quan sát}}.
\]

Ví dụ: dịch vụ hoàn thành 18.000 yêu cầu trong 60 giây:

\[
\frac{18\,000}{60}=300\ \text{yêu cầu/giây}.
\]

Cần nói rõ **đơn vị công việc** là gì. Một yêu cầu HTTP có thể trả lỗi; một “giao dịch đặt hàng” có thể gọi nhiều API; một lần tải trang có thể kích hoạt nhiều yêu cầu. Vì vậy 300 RPS không tự động bằng 300 người dùng/giây hoặc 300 giao dịch nghiệp vụ thành công/giây.

### 4.1. Lưu lượng đến, thông lượng xử lý và tỷ lệ lỗi

Ba đại lượng dễ nhầm:

- **Arrival rate (`λ`):** tốc độ yêu cầu đến hệ thống, tính theo số yêu cầu/giây.
- **Completion rate:** tốc độ hệ thống hoàn thành yêu cầu (thành công **hoặc** lỗi, tùy cách đếm).
- **Successful throughput:** số thao tác thành công theo hợp đồng trên một đơn vị thời gian.

Ví dụ trong 60 giây, hệ thống nhận 18.600 yêu cầu, trả phản hồi cho 18.000 yêu cầu (17.820 thành công và 180 lỗi), còn 600 yêu cầu đang đợi/đang chạy khi cửa sổ đo kết thúc:

| Chỉ số | Phép tính | Kết quả |
| --- | --- | --- |
| Tốc độ yêu cầu đến trung bình | 18.600 / 60 | **310 RPS** |
| Tốc độ hoàn thành phản hồi trung bình | 18.000 / 60 | **300 RPS** |
| Thông lượng thành công | 17.820 / 60 | **297 thành công/giây** |
| Tỷ lệ lỗi của yêu cầu đã hoàn thành | 180 / 18.000 | **1%** |

Đây là ví dụ số học minh họa. Trong thực tế, các yêu cầu dở dang có thể chuyển từ trước cửa sổ sang hoặc sang cửa sổ tiếp theo; muốn suy ra hàng đợi thay đổi phải xác định chính xác ranh giới và lượng tồn đầu/cuối. Tốc độ đến cao hơn hoàn thành trong thời gian dài là dấu hiệu hệ thống có thể đang tích lũy công việc hoặc loại bỏ yêu cầu.

**Lưu lượng tăng không đồng nghĩa thông lượng thành công tăng mãi.** Khi bão hòa, thêm yêu cầu có thể chỉ làm tăng hàng đợi, lỗi và timeout; đôi khi số yêu cầu thành công/giây còn giảm.

### 4.2. Độ trễ và thông lượng không phải hai mặt của một công thức đơn giản

Không thể kết luận “một yêu cầu mất 100 ms nên hệ thống chỉ xử lý tối đa 10 yêu cầu/giây”. Kết luận này chỉ tương đối phù hợp với một tài nguyên xử lý **tuần tự** từng yêu cầu, không có chồng lấn. Một hệ thống có nhiều worker, thao tác I/O bất đồng bộ và nhiều thành phần có thể xử lý đồng thời rất nhiều yêu cầu.

Ví dụ: nếu 20 yêu cầu đang được xử lý đồng thời, mỗi yêu cầu mất trung bình 0,1 giây và hệ thống hoạt động ổn định, thông lượng có thể vào khoảng 200 yêu cầu/giây. Cần hiểu đúng quan hệ này qua định luật Little.

## 5. Định luật Little: liên hệ tải, thời gian và số công việc đang tồn tại

Trong một hệ thống ổn định về dài hạn, với cùng một ranh giới quan sát:

\[
L=\lambda W
\]

Trong đó:

- **`L`** là số công việc trung bình hiện có trong hệ thống (đang chờ **và** đang xử lý nếu ranh giới tính cả hai).
- **`λ`** là tốc độ hoàn thành/đến trung bình trong trạng thái ổn định, đơn vị công việc/giây.
- **`W`** là thời gian trung bình một công việc lưu lại trong ranh giới đó, đơn vị giây.

Ví dụ khi dịch vụ xử lý ổn định **200 yêu cầu/giây**, thời gian phản hồi trung bình **100 ms = 0,1 giây**:

\[
L=200\times0{,}1=20\ \text{yêu cầu}.
\]

Nghĩa là trung bình có khoảng **20 yêu cầu đang tồn tại** trong phần hệ thống được đo, không có nghĩa chỉ được cấu hình đúng 20 luồng.

Nếu tốc độ hoàn thành vẫn là 200 RPS nhưng thời gian trung bình tăng lên 0,5 giây, số yêu cầu đồng thời trung bình tăng lên khoảng 100. Điều này giúp giải thích vì sao độ trễ dài kéo theo nhu cầu giữ nhiều kết nối, bộ nhớ hoặc công việc đang chờ.

### 5.1. Điều kiện áp dụng và những giới hạn

Định luật Little không đòi hỏi mọi yêu cầu có thời gian giống nhau, cũng không yêu cầu một phân bố thời gian cụ thể. Tuy nhiên, khi áp dụng cần bảo đảm:

1. **Ranh giới thống nhất:** đo `L` và `W` trên cùng phần hệ thống. Không lấy số kết nối toàn máy nhân với thời gian của riêng một API.
2. **Đơn vị thống nhất:** nếu `λ` là yêu cầu/giây thì `W` phải tính bằng giây.
3. **Trạng thái ổn định hoặc trung bình dài hạn phù hợp:** không áp dụng máy móc trong lúc hàng đợi tăng không giới hạn hoặc hệ thống mới vừa chịu một đợt tải đột biến.
4. **Cách đếm nhất quán:** không trộn các thao tác bị hủy, thử lại, thành công và lỗi mà chưa mô tả cách tính.

Định luật Little liên hệ các **giá trị trung bình**; không có công thức tương đương `L = λ × p99` để suy ra số yêu cầu đang chạy từ p99 một cách đúng chung.

## 6. Hàng đợi, mức sử dụng tài nguyên và hiện tượng tăng độ trễ khi bão hòa

Khi nhiều yêu cầu tranh cùng một tài nguyên hữu hạn, chúng có thể phải chờ. Tải gần khả năng phục vụ tối đa thường khiến thời gian chờ biến động mạnh hơn thời gian xử lý bản thân công việc.

Ví dụ minh họa bằng mô hình lý thuyết **M/M/1**: yêu cầu đến theo quá trình Poisson, thời gian phục vụ phân bố mũ, một máy phục vụ, hàng đợi đủ chỗ, hoạt động ổn định và `λ < μ`. Khi đó:

\[
\rho=\frac{\lambda}{\mu},\qquad
W=\frac{1}{\mu-\lambda}.
\]

- `μ`: tốc độ phục vụ trung bình tối đa của một máy phục vụ khi luôn có việc.
- `ρ`: mức sử dụng trung bình của máy phục vụ trong mô hình.
- `W`: thời gian trung bình **trong toàn hệ thống** gồm chờ và phục vụ.

Giả sử `μ = 100` yêu cầu/giây, nghĩa là thời gian phục vụ trung bình 10 ms:

| Tốc độ đến `λ` | Mức sử dụng `ρ` | Thời gian phản hồi trung bình `W` theo M/M/1 |
| ---: | ---: | ---: |
| 20 RPS | 20% | `1/(100-20) = 12,5 ms` |
| 50 RPS | 50% | `1/(100-50) = 20 ms` |
| 80 RPS | 80% | `1/(100-80) = 50 ms` |
| 90 RPS | 90% | `1/(100-90) = 100 ms` |
| 95 RPS | 95% | `1/(100-95) = 200 ms` |

Công suất phục vụ vẫn 100 RPS nhưng khi tải tiến gần mốc đó, thời gian chờ tăng rất nhanh. Đây là **mô hình minh họa**, không phải dự báo chính xác cho bất kỳ API nào. Hệ thống thật có nhiều worker, đợt tải không đều, thời gian phục vụ không phân bố mũ, kết nối giới hạn, retry và chính sách xếp hàng khác nhau.

Mức sử dụng CPU 80% **không có nghĩa** độ trễ chắc chắn là một giá trị nhất định. Cần xác định tài nguyên gây nghẽn: CPU, bộ nhớ, đĩa, network, thread pool, connection pool, khóa trong CSDL hoặc giới hạn bên thứ ba.

### 6.1. Tác động của retry và timeout

Giả sử một dịch vụ đang quá tải nên một phần yêu cầu timeout. Nếu client lập tức gửi lại không giới hạn, lưu lượng thực tế vào server tăng thêm, làm hàng đợi dài hơn và tạo vòng phản hồi xấu.

Các biện pháp thường xem xét là giới hạn số lần thử, backoff có jitter, hạn chế tải (admission control), timeout theo ngân sách đầu cuối và thiết kế idempotency. Tuy nhiên chúng đều có đánh đổi: từ chối sớm có thể giúp giữ hệ thống khỏe nhưng phải có phản hồi phù hợp cho người dùng; retry chỉ an toàn về nghiệp vụ khi thao tác hỗ trợ xử lý lặp hoặc có cơ chế chống trùng.

## 7. Đo và trình bày độ trễ sao cho có thể tin cậy

Một báo cáo “p95 = 250 ms” chỉ có ý nghĩa khi biết **đo cái gì, ở đâu, trên cửa sổ nào và với tải nào**.

### 7.1. Định nghĩa một phép đo có thể tái hiện

Với API lưu tiến độ bài học, ví dụ đặc tả phép đo:

- **Đối tượng:** `POST /api/progress` ở phiên bản server được kiểm thử.
- **Điểm đo:** từ lúc server nhận request đến khi gửi xong phản hồi tại lớp HTTP.
- **Phân nhóm:** phương thức, route mẫu (không chứa ID người dùng), vùng triển khai và loại phản hồi khi phù hợp.
- **Đơn vị:** giây tại hệ thống metric, trình bày ms ở bảng báo cáo nếu cần.
- **Cửa sổ:** ví dụ 5 phút hoặc 15 phút.
- **Đối tượng đưa vào phân vị:** cần nói rõ gồm tất cả phản hồi hay chỉ thành công; nếu chỉ thành công phải **báo riêng tỷ lệ lỗi**.
- **Thông tin tải:** tốc độ đến, tốc độ hoàn thành, số đang chạy, cỡ dữ liệu và cấu hình hệ thống.
- **Mục tiêu:** chẳng hạn 95% yêu cầu thành công trong cửa sổ phải hoàn thành dưới 300 ms ở tải thử 200 RPS; tỷ lệ lỗi có mục tiêu riêng.

Một API trả `500` trong 5 ms có thể khiến “độ trễ trung bình” đẹp hơn mà dịch vụ thực tế tệ hơn. Vì thế **độ trễ và tính đúng đắn/tỷ lệ lỗi phải được theo dõi cùng nhau**.

### 7.2. Những cách lưu dữ liệu độ trễ

| Cách lưu | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Lưu từng quan sát thô | Có thể tính phân vị chính xác theo cách đã chọn và phân tích ngoại lệ | Tốn lưu trữ ở tải lớn, cần quản lý dữ liệu và quyền truy cập |
| Histogram theo bucket | Tổng hợp được qua nhiều instance, thuận tiện cho dashboard và cảnh báo | Phân vị được ước lượng từ bucket, phụ thuộc ranh giới bucket |
| Sketch như t-digest hoặc DDSketch | Gọn hơn khi biểu diễn phân bố lớn, có thể hỗ trợ tổng hợp theo thuật toán | Có sai số và quy tắc merge riêng; cần hiểu công cụ sử dụng |
| Chỉ lưu trung bình | Rẻ và dễ đọc | Không khôi phục được p95/p99 hay hình dạng phân bố |
| Chỉ lưu p95/p99 | Dễ xem xu hướng đuôi | Không thể tái tạo phân bố chung khi muốn gộp nhóm |

Không nên tạo label metrics từ `user_id`, `request_id` hoặc URL chứa ID động vì làm số chuỗi thời gian tăng đột biến. Dùng route mẫu như `/api/lessons/{id}` và chỉ gắn nhãn có số lượng giá trị được kiểm soát.

### 7.3. Không lấy trung bình của các phân vị

Giả sử hai máy chủ:

- Máy A xử lý **100 yêu cầu**, p95 = 80 ms.
- Máy B xử lý **9.900 yêu cầu**, p95 = 400 ms.

Tính `(80 + 400) / 2 = 240 ms` **không phải p95 của 10.000 yêu cầu**. Ngay cả trung bình p95 có trọng số theo số yêu cầu cũng không nói chung bằng p95 toàn hệ thống. Muốn tính phân vị chung cần **phân bố gốc**, hoặc cấu trúc có thể gộp như histogram với bucket thống nhất hay sketch tương thích.

Cộng p95 của các dịch vụ liên tiếp cũng không cho ra p95 của đường đi đầu cuối. Các lần chậm có thể xảy ra trên những yêu cầu khác nhau hoặc tương quan với nhau. Khi nghiên cứu trải nghiệm thật, hãy đo **độ trễ đầu cuối** rồi dùng tracing để tìm nơi đóng góp vào phần chậm.

### 7.4. Ví dụ tính thống kê bằng Python

Đoạn mã dưới đây dùng đúng 10 mẫu ở phần 3 và quy tắc nearest-rank để minh họa phép tính. Đây là ví dụ học tập, không dùng làm hệ thống thu thập metric sản xuất:

```python
from math import ceil
from statistics import mean, median

latencies_ms = [10, 12, 14, 18, 20, 25, 30, 140, 230, 501]

def percentile_nearest_rank(values, percent):
    if not values:
        raise ValueError("Need at least one observation")
    if not 0 < percent <= 100:
        raise ValueError("Percent must be in (0, 100]")

    ordered = sorted(values)
    rank = ceil(percent / 100 * len(ordered))
    return ordered[rank - 1]

print(f"mean:   {mean(latencies_ms):.1f} ms")
print(f"median: {median(latencies_ms):.1f} ms")
for p in (50, 90, 95, 99):
    print(f"p{p}:    {percentile_nearest_rank(latencies_ms, p)} ms")

# Kết quả theo dữ liệu ở trên:
# mean:   100.0 ms
# median: 22.5 ms
# p50:    20 ms
# p90:    230 ms
# p95:    501 ms
# p99:    501 ms
```

Nếu mọi độ trễ được lưu bằng số thực, phải xử lý đầu vào `NaN`, vô cực, giá trị âm không hợp lệ hoặc dữ liệu thiếu trước khi tính thống kê. Các hệ thống sản xuất thường sử dụng công cụ metric chuyên dụng.

### 7.5. Ví dụ histogram ở Prometheus

Giả sử hệ thống dùng metric histogram `http_request_duration_seconds_bucket`, có label `route` và `le` (ranh giới bucket), câu truy vấn sau ước lượng p95 trên cửa sổ 5 phút:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      route="/api/progress"
    }[5m])
  )
)
```

Đây là ví dụ với **classic histogram** của Prometheus. Cần bảo đảm bucket được thiết kế quanh vùng quan tâm (ví dụ ngưỡng 300 ms), metric và nhãn đúng với hệ thống, dữ liệu có đủ quan sát và phương pháp tính xấp xỉ được hiểu rõ. Native histograms hoặc các công cụ giám sát khác có cách truy vấn riêng. Không nên diễn giải kết quả như phép tính nearest-rank chính xác trên toàn bộ mẫu gốc.

Để đánh giá khả dụng, còn cần đếm tổng yêu cầu, tổng lỗi và tỷ lệ thành công trong cùng khoảng thời gian, thay vì chỉ nhìn một đường p95.

## 8. Đo hiệu năng đúng bằng thử tải

**Thử tải (load testing)** giúp quan sát hiệu năng với lượng công việc được kiểm soát. Một quy trình có ý nghĩa cần thống nhất:

1. **Chọn hành vi quan trọng:** đọc danh sách bài, ghi tiến độ, nộp bài hay tính kết quả; mỗi hành vi có chi phí khác nhau.
2. **Định nghĩa tải:** số yêu cầu đến/giây, tỷ lệ các loại yêu cầu, phân bố kích thước dữ liệu, số phiên người dùng và yêu cầu xác thực.
3. **Chuẩn bị môi trường đại diện:** số instance, CPU/RAM, cơ sở dữ liệu, dữ liệu mẫu, cache, mạng và phụ thuộc đủ giống mục tiêu để có giá trị so sánh.
4. **Làm ấm và ghi baseline:** cho cache/JIT/kết nối ổn định nếu kịch bản cần trạng thái ổn định; đo riêng cold start nếu đó là hành vi cần kiểm tra.
5. **Tăng tải có kiểm soát:** từ mức thấp lên tải mục tiêu và cao hơn khi cần kiểm tra giới hạn.
6. **Thu thập đồng thời:** arrival RPS, completion RPS, lỗi, p50/p95/p99, số yêu cầu đang chạy, hàng đợi, CPU, bộ nhớ, disk I/O, DB locks và connection pool.
7. **Giữ mỗi mức tải đủ lâu:** để quan sát xu hướng bão hòa, backlog và dao động, không chỉ kết quả một vài giây.
8. **Phân tích và xác minh lại:** tìm tài nguyên nghẽn, thay một biến chính rồi chạy kịch bản tương đương để so sánh.

### 8.1. Tải đóng (closed-loop) và tải mở (open-loop)

Trong **mô hình closed-loop**, một client ảo có thể đợi phản hồi xong rồi mới gửi yêu cầu kế tiếp. Nếu server chậm, chính bộ sinh tải cũng tự giảm tốc gửi; biểu đồ có thể trông ít tệ hơn thực tế khi nhu cầu độc lập với tốc độ phản hồi.

Trong **mô hình open-loop**, lịch gửi yêu cầu được đặt theo tốc độ bên ngoài (ví dụ 200 yêu cầu/giây) bất kể yêu cầu trước đã xong hay chưa. Điều này phù hợp hơn khi cần kiểm tra hệ thống chịu tải đến cố định; công cụ phải đủ tài nguyên và ghi nhận cả trễ phát sinh do không gửi yêu cầu đúng lịch.

**Coordinated omission** là hiện tượng bỏ sót những khoảng trễ đáng lẽ được ghi nhận vì công cụ tạo tải dừng gửi yêu cầu mới trong lúc chờ các yêu cầu cũ. Nó có thể khiến phân vị độ trễ đo được thấp giả tạo. Khi yêu cầu đến theo lịch độc lập, nên dùng công cụ/bộ cấu hình tính cả thời điểm dự kiến gửi và số yêu cầu đã bị trễ hoặc không thể gửi, phù hợp với mục tiêu kiểm thử.

### 8.2. Tải mục tiêu, stress và soak khác nhau

- **Load test:** kiểm tra chất lượng ở mức tải dự kiến.
- **Stress test:** tăng vượt mức dự kiến để tìm điểm bão hòa, hành vi khi lỗi và khả năng phục hồi.
- **Soak test:** duy trì tải trong thời gian dài để phát hiện rò rỉ bộ nhớ, tích lũy tài nguyên hoặc suy giảm theo thời gian.
- **Spike test:** tạo tăng đột ngột để quan sát autoscaling, hàng đợi và giới hạn chấp nhận tải.

Các nhãn này mô tả mục tiêu; thời lượng và mức tải phải được chọn theo sản phẩm thực tế.

## 9. Ca thực tế: đọc tiến độ trong một nền tảng học tập

Giả sử nhóm quản lý API `GET /api/progress` và đặt **mục tiêu minh họa**, chưa phải số đo của hệ thống đang chạy:

- Trong kịch bản thử tải **300 yêu cầu đến/giây**, API cần p95 độ trễ phía server **không quá 300 ms** trong cửa sổ đo 15 phút.
- Tỷ lệ phản hồi lỗi theo định nghĩa kiểm thử **dưới 0,1%**.
- Dữ liệu kiểm thử có quy mô tương ứng vài trăm nghìn người học và số bản ghi tiến độ đủ lớn để truy vấn có ý nghĩa.

Kết quả thử tải minh họa:

| Metric | Kết quả |
| --- | ---: |
| Tốc độ đến trung bình | 300 RPS |
| Thông lượng phản hồi hoàn thành | 300 RPS |
| Độ trễ trung bình của phản hồi thành công | 120 ms |
| p50 của phản hồi thành công | 70 ms |
| p95 của phản hồi thành công | 270 ms |
| p99 của phản hồi thành công | 750 ms |
| Tỷ lệ lỗi | 0,5% |

**Phân tích:** p95 của phản hồi thành công đạt mục tiêu 300 ms, nhưng tỷ lệ lỗi 0,5% cao hơn mục tiêu 0,1%; vậy **kịch bản chưa đạt yêu cầu chung**. p99 750 ms cho thấy một phần yêu cầu chậm đáng kể và cần điều tra, dù không nhất thiết vi phạm ngưỡng p95 đã đặt.

Cần xét tiếp: lỗi là HTTP 5xx, timeout hay từ chối hợp lệ? Thời gian chậm tập trung ở bài có nhiều bản ghi, phân vùng dữ liệu nào, đợt cache miss hay giai đoạn CSDL bị khóa? Có thể phân nhóm metric theo tuyến và trạng thái phản hồi có kiểm soát, dùng tracing để xác định nguyên nhân.

### 9.1. Một kế hoạch điều tra nút thắt

Giả sử tracing cho thấy nhiều yêu cầu chậm dành phần lớn thời gian chờ truy vấn cơ sở dữ liệu:

1. **Xác nhận bằng dữ liệu:** đối chiếu truy vấn chậm, kế hoạch thực thi, số hàng được quét và thời gian đợi kết nối/khóa.
2. **Phát biểu giả thuyết:** ví dụ “truy vấn lọc theo `learner_id` đang quét quá nhiều bản ghi vì chưa có chỉ mục phù hợp”.
3. **Thử thay đổi nhỏ:** tạo chỉ mục phù hợp trong môi trường kiểm thử, tính chi phí bổ sung với thao tác ghi và dung lượng lưu trữ.
4. **Chạy lại cùng tải và dữ liệu:** so sánh p50/p95/p99, RPS thành công, CPU và thời gian truy vấn; theo dõi cả lỗi và các tác dụng phụ.
5. **Phát hành có kiểm soát:** theo dõi sau khi áp dụng; chuẩn bị phương án đảo chiều nếu truy vấn ghi hoặc thời gian triển khai bị ảnh hưởng.

Không nên tự động chọn “thêm cache” khi gặp độ trễ cao. Cache có thể cải thiện đường đọc nhưng làm phức tạp việc cập nhật và nhất quán dữ liệu; nếu người học vừa hoàn thành bài phải đọc thấy tiến độ mới ngay thì cache cần cơ chế đồng bộ thích hợp.

### 9.2. Độ phức tạp thuật toán và độ trễ thực tế

Giả sử một thao tác tính tiến độ đang duyệt toàn bộ lịch sử học tập `O(n)` ở mỗi lần truy vấn. Khi số bản ghi tăng từ 1.000 lên 100.000, lượng thao tác lý thuyết có thể tăng rất mạnh. Chuyển sang cấu trúc dữ liệu hoặc chỉ mục phù hợp có thể giảm chi phí một số truy vấn, nhưng còn phụ thuộc I/O, phân bố dữ liệu, cập nhật chỉ mục và việc giữ nhất quán.

**Ký hiệu Big-O mô tả xu hướng tăng của độ phức tạp**, không thay cho phép đo p95/p99. Ngược lại, một lần benchmark nhanh ở dữ liệu nhỏ không chứng minh thuật toán sẽ mở rộng tốt với dữ liệu lớn.

## 10. Hiệu năng gắn liền với độ tin cậy

Một dịch vụ có thể rất nhanh khi hoạt động nhưng thường xuyên thất bại. Vì vậy hệ thống cần theo dõi cả hiệu năng lẫn khả dụng, tính đúng đắn và khả năng phục hồi.

Một **Service Level Indicator (SLI)** có thể đo tỷ lệ yêu cầu hợp lệ hoàn thành thành công dưới một ngưỡng thời gian. Ví dụ:

```text
SLI nhanh và thành công
  = số yêu cầu hợp lệ thành công dưới 300 ms
    / tổng số yêu cầu hợp lệ được tính trong cửa sổ
```

Ví dụ này kết hợp lỗi và độ trễ, nhưng cần xác định rõ yêu cầu nào được xem là hợp lệ, trường hợp client hủy, timeout, những loại lỗi nào được loại trừ, và thời điểm tính cửa sổ. **SLO (Service Level Objective)** là mức mục tiêu cho SLI trong một khoảng xác định; không tự động đồng nghĩa cam kết hợp đồng pháp lý (SLA).

Ngoài phân vị, nên xem **tỷ lệ vượt ngưỡng**. Hai hệ thống cùng p95 250 ms có thể khác đáng kể ở tỷ lệ yêu cầu vượt 1 giây, tác động người dùng và phân bố theo vùng mạng. Khi chỉ có vài mẫu, báo cáo p99 có thể dao động mạnh; số lần vượt ngưỡng trên tổng số yêu cầu thường giúp người đọc hiểu thêm quy mô ảnh hưởng.

Một chiến lược tin cậy cần bao gồm timeout hợp lý, giới hạn tài nguyên, backpressure/admission control, cách xử lý retry, phát hiện lỗi sớm và cơ chế phục hồi. **Tối ưu throughput bằng mọi giá** có thể làm tăng độ trễ đuôi và rủi ro lỗi; đôi khi giới hạn lưu lượng chấp nhận là cần thiết để giữ cam kết với yêu cầu đã được nhận.

## 11. Những lỗi diễn giải số liệu thường gặp

| Sai lầm | Vì sao gây hiểu lầm | Cách khắc phục |
| --- | --- | --- |
| Chỉ công bố độ trễ trung bình | Một nhóm nhỏ yêu cầu rất chậm bị che khuất | Theo dõi trung bình, p50, p95/p99 và tỷ lệ lỗi |
| Gọi p99 là “99% mọi yêu cầu luôn nhanh hơn mốc đó” | Đây là thống kê trên mẫu và cửa sổ xác định | Nêu phạm vi, cách tính, số lượng mẫu và độ bất định |
| Lấy trung bình p95 từ nhiều instance | Trung bình phân vị không bằng phân vị của dữ liệu gộp | Gộp phân bố/histogram trước rồi tính phân vị |
| Cộng p95 của nhiều dịch vụ | Các yêu cầu chậm không nhất thiết xảy ra đồng thời | Đo độ trễ đầu cuối, tracing để chia thành phần |
| Đếm mọi HTTP response là “thành công” | Lỗi nhanh có thể làm metric trông đẹp | Tách tổng yêu cầu, thành công, lỗi và timeout |
| Nhầm arrival rate với throughput hoàn thành | Hàng đợi tăng mà tưởng hệ thống vẫn theo kịp | Đo hai tốc độ và số công việc tồn |
| Đổi ms thành s sai | Ngưỡng và dashboard sai hàng nghìn lần | Gắn đơn vị rõ trong metric, phép tính và bảng |
| Không ghi tải, cỡ dữ liệu hoặc cấu hình | Hai phép đo không so sánh được | Ghi môi trường, dataset, workload, phiên bản |
| Đo closed-loop khi muốn giữ arrival rate cố định | Server chậm làm bộ tạo tải tự gửi ít đi | Chọn mô hình phát tải phù hợp; kiểm tra coordinated omission |
| Kết luận chỉ số CPU cao là nguyên nhân duy nhất | Có thể đang chờ khóa, đĩa, mạng hoặc pool | Đối chiếu tracing, hàng đợi, tài nguyên và thời điểm |
| Dùng 10 mẫu để báo p99 như một KPI tin cậy | Phân vị cao nhạy với cỡ mẫu nhỏ | Tăng số quan sát, thể hiện số mẫu và cửa sổ |
| Chỉ tối ưu kết quả benchmark | Có thể giảm an toàn, đúng đắn hoặc chất lượng thực tế | Đặt điều kiện đúng đắn và tỷ lệ lỗi cùng mục tiêu hiệu năng |

## 12. Bài tập thực hành

### Bài 1 — Tính thống kê từ dữ liệu nhỏ

Với 10 độ trễ (ms):

```text
10, 12, 14, 18, 20, 25, 30, 140, 230, 501
```

1. Tính mean và median theo cách phổ biến.
2. Tính p50, p90, p95, p99 theo quy tắc nearest-rank.
3. Giải thích vì sao median, p50 nearest-rank và mean khác nhau.
4. Nếu chỉ dùng 10 mẫu, điều gì khiến p99 chưa đủ tin cậy để báo cáo về một hệ thống nhiều người dùng?

**Đáp án kiểm tra:** mean = **100 ms**; median = **22,5 ms**; nearest-rank p50 = **20 ms**, p90 = **230 ms**, p95 = **501 ms**, p99 = **501 ms**. Với 10 mẫu, p95 và p99 đều trùng giá trị lớn nhất; muốn ước lượng đuôi tốt hơn cần dữ liệu lớn và đại diện.

### Bài 2 — Thông lượng và định luật Little

Một dịch vụ chạy ổn định, hoàn thành 9.000 yêu cầu trong 60 giây; thời gian một yêu cầu nằm trong hệ thống trung bình là 200 ms.

1. Tính thông lượng hoàn thành theo RPS.
2. Ước lượng số yêu cầu đang tồn tại trung bình qua định luật Little.
3. Nếu số yêu cầu đang tồn tại tăng liên tục trong khi completion RPS giữ nguyên, điều đó có thể cho thấy gì?

**Đáp án kiểm tra:** thông lượng = `9000/60 = 150` RPS. Thời gian trung bình = `0,2` s. `L = 150 × 0,2 = 30` yêu cầu. Nếu số yêu cầu tồn tích lũy, tốc độ đến có thể lớn hơn tốc độ hoàn thành hoặc hệ thống đang trong giai đoạn quá độ; cần kiểm tra mức tải và ranh giới đo trước khi kết luận.

### Bài 3 — Đánh đổi khi tối ưu hệ thống

Giả sử nhóm đề xuất dùng cache cho API xem tiến độ. Trước đó p95 = 320 ms, lỗi 0,1%; sau thay đổi p95 = 100 ms, lỗi 0,1%, nhưng người học đôi khi nhìn thấy tiến độ cũ trong 30 giây.

1. Chỉ số nào cho thấy hiệu năng cải thiện?
2. Vì sao không thể nói phương án mới tốt hơn nếu sản phẩm yêu cầu “đọc thấy ngay sau khi ghi”?
3. Nêu ít nhất hai cách giải quyết vấn đề nhất quán dữ liệu và đánh đổi của từng cách.
4. Viết một kế hoạch đo kiểm trước và sau gồm tải, p95, lỗi và kiểm thử hành vi “ghi xong → đọc ngay”.

**Gợi ý:** Có thể cân nhắc vô hiệu cache khi ghi, thời hạn cache thích hợp, đường đọc nhất quán hay sửa mô hình dữ liệu; mỗi cách có chi phí và giới hạn. Kiểm thử phải chứng minh cả hiệu năng và hợp đồng chức năng.

### Bài 4 — Thiết kế dashboard và thử tải

Bạn quản lý API `POST /api/submissions` cho nền tảng học tập. Hãy đề xuất:

1. Đơn vị và ranh giới đo độ trễ.
2. Các metric về tải đến, throughput thành công, lỗi, p50, p95, p99.
3. Cách trình bày theo route và mã lỗi mà không tạo quá nhiều label.
4. Một thử tải open-loop và một thử tải soak, kèm dữ liệu mô phỏng đại diện.
5. Ba tín hiệu khiến phải dừng tăng tải hoặc điều tra, ví dụ backlog tăng liên tục, tỷ lệ lỗi tăng, p99 bùng lên hoặc CSDL chờ khóa.

## 13. Checklist khi đọc hoặc trình bày báo cáo hiệu năng

- [ ] Đã định nghĩa đầu và cuối của mỗi độ trễ đo.
- [ ] Đã ghi đơn vị ms/s, cửa sổ thời gian, cỡ mẫu và phương pháp tính phân vị.
- [ ] Đã báo cáo cả mean, p50, p95/p99 và tỷ lệ lỗi phù hợp.
- [ ] Đã phân biệt lưu lượng đến với số phản hồi hoàn thành và số thành công.
- [ ] Đã biết cỡ dữ liệu, mô hình tải, cấu hình phần cứng/phần mềm và phiên bản đang đo.
- [ ] Đã tổng hợp phân vị từ phân bố đúng cách, không lấy trung bình các p95.
- [ ] Đã kiểm tra hàng đợi, mức dùng tài nguyên và tracing trước khi kết luận nguyên nhân.
- [ ] Đã tránh điều kiện đo làm mất các yêu cầu chậm hoặc che timeout.
- [ ] Đã đánh giá tính đúng đắn, tính nhất quán và khả năng phục hồi cùng hiệu năng.
- [ ] Đã ghi giả thuyết, phép thử xác minh và kết quả trước/sau khi tối ưu.

**Ghi nhớ:** **Mean** cho biết trung bình về thời gian, **p95/p99** phơi bày phần chậm của phân bố và **throughput** cho biết lượng công việc hoàn thành theo thời gian. Không chỉ số nào tự mình mô tả toàn bộ chất lượng hệ thống. Khi đo đúng ranh giới, đúng đơn vị, đúng tải và kiểm tra cùng tỷ lệ lỗi, ta mới có cơ sở đáng tin để tìm nút thắt và cải thiện phần mềm.
