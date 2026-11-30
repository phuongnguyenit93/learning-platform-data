# Thông lượng, độ trễ trung bình, percentile và phần đuôi phân phối

Trong module **Computer Science System Foundations**, hiệu năng hệ thống được đánh giá bằng cách quan sát lượng công việc hệ thống hoàn thành và thời gian người dùng phải chờ. Hai đại lượng thường được dùng là **thông lượng** (*throughput*) và **độ trễ** (*latency*). Tuy nhiên, chỉ nhìn vào thông lượng và độ trễ trung bình có thể bỏ sót những yêu cầu chậm bất thường. Các percentile như p50, p95 và p99 giúp mô tả phân phối độ trễ, đặc biệt là **phần đuôi** (*tail*) nơi những yêu cầu chậm nhất tập trung.

Một dịch vụ có thể xử lý hàng nghìn yêu cầu mỗi giây nhưng vẫn khiến một nhóm người dùng phải chờ nhiều giây. Ngược lại, một dịch vụ có độ trễ thấp khi tải nhẹ có thể suy giảm mạnh khi hàng đợi tăng. Muốn đánh giá đúng, cần đọc các chỉ số cùng nhau, đo trong điều kiện đại diện và hiểu cách phân phối thời gian phản hồi thay đổi theo tải.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa throughput, latency và phân biệt thời gian xử lý với thời gian phản hồi đầu-cuối.
- Tính thông lượng từ số lượng công việc hoàn thành trong một khoảng thời gian.
- Giải thích trung bình, median và percentile như p50, p95, p99.
- Đọc biểu đồ phân phối độ trễ và nhận diện tail latency.
- Giải thích vì sao một số ít yêu cầu chậm có thể ảnh hưởng lớn đến trải nghiệm và hệ thống phân tán.
- Mô tả mối liên hệ giữa tải, hàng đợi, throughput và latency.
- Thiết kế phép đo hiệu năng có mẫu đủ lớn, ranh giới đo rõ ràng và tải thử nghiệm phù hợp.
- Tránh các lỗi như lấy trung bình của percentile, bỏ qua lỗi yêu cầu hoặc gặp coordinated omission trong kiểm thử tải.

## 1. Hai câu hỏi cốt lõi khi đo hiệu năng

Khi đánh giá một hệ thống, trước tiên hãy xác định hai điều:

- Hệ thống hoàn thành được bao nhiêu công việc trong một đơn vị thời gian?
- Một công việc mất bao lâu từ lúc bắt đầu đến khi hoàn tất?

Câu hỏi thứ nhất dẫn đến thông lượng; câu hỏi thứ hai dẫn đến độ trễ. Hai đại lượng có liên hệ với nhau nhưng không thể thay thế nhau.

### Thông lượng (throughput)

**Thông lượng** là lượng công việc hệ thống hoàn thành trong một đơn vị thời gian. Tùy loại hệ thống, công việc có thể là yêu cầu, giao dịch, thông điệp, tác vụ, byte hoặc bản ghi.

Ví dụ về đơn vị:

- 800 request/second (RPS): 800 yêu cầu hoàn thành mỗi giây.
- 120 transaction/second (TPS): 120 giao dịch hoàn thành mỗi giây.
- 250 MB/s: 250 megabyte dữ liệu được xử lý hoặc truyền mỗi giây.
- 40 job/minute: 40 công việc hoàn tất mỗi phút.

Nếu hệ thống hoàn thành \(N\) yêu cầu trong khoảng thời gian \(\Delta t\), thông lượng trung bình trong khoảng đó là:

\[
X = \frac{N}{\Delta t}
\]

Ví dụ, một dịch vụ hoàn thành 12.000 yêu cầu trong 60 giây:

\[
X = \frac{12.000}{60} = 200\ \text{request/second}
\]

Khi báo cáo thông lượng, cần nói rõ đang đếm yêu cầu được gửi, yêu cầu được hệ thống tiếp nhận hay yêu cầu hoàn tất thành công. Với dịch vụ có lỗi, chỉ đếm số lần gửi có thể khiến thông lượng trông cao dù nhiều yêu cầu không tạo ra kết quả hữu ích. Nên báo cáo đồng thời tốc độ yêu cầu đến, tốc độ hoàn tất thành công và tỷ lệ lỗi.

### Độ trễ (latency)

**Độ trễ** là thời gian từ một mốc bắt đầu được xác định đến khi công việc hoàn tất tại mốc kết thúc được xác định. Với API, latency thường được đo từ lúc client bắt đầu gửi yêu cầu đến khi client nhận đủ phản hồi. Với một thành phần nội bộ, ranh giới đo có thể là từ lúc yêu cầu vào hàng đợi đến lúc xử lý xong.

Độ trễ có thể gồm nhiều thành phần:

- Thời gian chờ trong hàng đợi.
- Thời gian CPU thực thi logic.
- Thời gian chờ khóa hoặc tài nguyên dùng chung.
- Thời gian đọc/ghi bộ nhớ, cache hoặc thiết bị lưu trữ.
- Thời gian truyền dữ liệu qua mạng.
- Thời gian tuần tự hóa, giải tuần tự hóa và xử lý ở các dịch vụ phụ thuộc.

Vì vậy, một phép đo chỉ tính thời gian CPU trong hàm không đại diện cho latency đầu-cuối mà người dùng cảm nhận. Khi so sánh hai con số latency, cần bảo đảm chúng có cùng ranh giới bắt đầu và kết thúc.

## 2. Độ trễ trung bình và giới hạn của nó

**Độ trễ trung bình** (*mean latency*) được tính bằng tổng thời gian của tất cả mẫu chia cho số mẫu:

\[
\bar{t} = \frac{t_1 + t_2 + \cdots + t_n}{n}
\]

Giả sử có 5 yêu cầu với độ trễ lần lượt là 20, 25, 30, 35 và 90 mili giây. Độ trễ trung bình là:

\[
\bar{t} = \frac{20 + 25 + 30 + 35 + 90}{5} = 40\ \text{ms}
\]

Trung bình hữu ích khi cần một con số tổng quát để so sánh mức tiêu thụ thời gian trong cùng điều kiện đo. Nhưng nó nhạy với các giá trị rất lớn và không cho biết phần lớn yêu cầu nằm ở đâu.

Một ví dụ khác có 1.000 yêu cầu:

- 980 yêu cầu hoàn tất trong 50 ms.
- 20 yêu cầu hoàn tất trong 1.000 ms.

Độ trễ trung bình là:

\[
\bar{t} = \frac{980 \times 50 + 20 \times 1.000}{1.000} = 69\ \text{ms}
\]

Con số 69 ms không cho thấy rõ rằng 2% yêu cầu phải chờ một giây. Nếu chỉ công bố trung bình, nhóm vận hành có thể bỏ qua một vấn đề ảnh hưởng nghiêm trọng đến một nhóm người dùng.

### Median (trung vị, p50)

**Median** là giá trị ở giữa sau khi sắp xếp các mẫu theo thứ tự tăng dần. Khoảng một nửa số mẫu có latency nhỏ hơn hoặc bằng median và khoảng một nửa có latency lớn hơn hoặc bằng giá trị đó. Median thường được gọi là **p50**.

Trong ví dụ 1.000 yêu cầu trên, p50 là 50 ms. Điều này cho biết yêu cầu điển hình ở giữa phân phối khá nhanh, nhưng không nói rằng tất cả yêu cầu đều nhanh. Để nhìn phần chậm, cần thêm các percentile cao hơn.

## 3. Percentile là gì?

**Percentile** (*phân vị*) là giá trị mà một tỷ lệ phần trăm mẫu không vượt quá. Với latency:

- **p50:** 50% mẫu có latency không lớn hơn giá trị này.
- **p90:** 90% mẫu có latency không lớn hơn giá trị này.
- **p95:** 95% mẫu có latency không lớn hơn giá trị này.
- **p99:** 99% mẫu có latency không lớn hơn giá trị này.
- **p99.9:** 99,9% mẫu có latency không lớn hơn giá trị này.

Ví dụ, nếu p95 = 180 ms thì có khoảng 95% yêu cầu hoàn tất trong 180 ms hoặc ít hơn; khoảng 5% còn lại chậm hơn. Nếu p99 = 900 ms thì khoảng 1% yêu cầu chậm hơn 900 ms. Percentile mô tả vị trí trong phân phối, không phải mức bảo đảm tuyệt đối cho mọi yêu cầu.

### Cách tính percentile từ mẫu

Một cách tính đơn giản là sắp xếp \(n\) mẫu theo thứ tự tăng dần rồi lấy mẫu ở hạng tương ứng. Với quy ước *nearest rank*, hạng của percentile \(p\) (viết dưới dạng từ 0 đến 1) là:

\[
r = \lceil p \times n \rceil
\]

Với 1.000 mẫu, p95 lấy giá trị ở hạng 950 và p99 lấy giá trị ở hạng 990 theo quy ước này. Các thư viện thống kê có thể dùng quy tắc nội suy khác nhau, nhất là khi số mẫu nhỏ. Vì vậy, khi so sánh báo cáo từ nhiều công cụ, cần biết cách công cụ tính percentile.

Percentile cao cần đủ số mẫu. Nếu chỉ có 100 yêu cầu, p99 gần như phản ánh một trong những mẫu lớn nhất; nếu có 1.000 mẫu, p99 dựa vào vùng khoảng 10 mẫu cuối; nếu có một triệu mẫu, p99 dựa vào khoảng 10.000 mẫu cuối. Càng muốn quan sát phần đuôi rất sâu như p99.9 hoặc p99.99, càng cần lượng mẫu đủ lớn và phép đo ổn định.

### Bảng minh họa

Với tập dữ liệu gồm 980 yêu cầu ở 50 ms và 20 yêu cầu ở 1.000 ms, các giá trị theo quy ước nearest-rank là:

| Chỉ số | Giá trị | Cách hiểu |
|---|---:|---|
| Trung bình | 69 ms | Thời gian trung bình của tất cả yêu cầu |
| p50 | 50 ms | Ít nhất một nửa mẫu không vượt quá 50 ms |
| p95 | 50 ms | 95% mẫu không vượt quá 50 ms |
| p99 | 1.000 ms | 99% mẫu không vượt quá 1.000 ms; hạng 990 nằm trong nhóm chậm |
| p99.9 | 1.000 ms | Phần đuôi rất chậm vẫn hiện rõ |

Trong tập dữ liệu này, p95 cho thấy trải nghiệm của phần lớn yêu cầu, còn p99 cho thấy nhóm chậm. Hai con số cùng cần thiết để hiểu đầy đủ hơn phân phối.

## 4. Phần đuôi phân phối và tail latency

**Tail latency** là độ trễ ở phần đuôi chậm của phân phối, thường được quan sát bằng p95, p99, p99.9 hoặc các percentile cao hơn. Tail latency quan trọng vì một số ít yêu cầu chậm có thể gây ra trải nghiệm xấu, làm hàng đợi tích tụ hoặc kéo dài thời gian hoàn tất của một công việc lớn.

Độ trễ trong hệ thống thực tế thường không phân phối đối xứng như một đường cong chuông đơn giản. Phần lớn yêu cầu có thể hoàn tất nhanh, nhưng một số ít gặp điều kiện bất lợi và kéo dài rất lâu. Những nguyên nhân thường gặp gồm:

- **Hàng đợi tăng:** tải đến gần hoặc vượt khả năng xử lý khiến yêu cầu phải chờ.
- **Cache miss:** dữ liệu không có trong cache và phải lấy từ cấp bộ nhớ chậm hơn.
- **Tranh chấp tài nguyên:** nhiều luồng cùng chờ khóa, CPU, bộ nhớ, ổ đĩa hoặc kết nối mạng.
- **Garbage collection hoặc pause:** runtime tạm dừng một phần công việc để thu gom bộ nhớ hoặc thực hiện tác vụ quản trị.
- **I/O chậm:** một số lần đọc đĩa, gọi dịch vụ phụ thuộc hoặc truyền mạng mất lâu hơn bình thường.
- **Tái truyền mạng:** mất gói có thể kích hoạt cơ chế truyền lại và làm tăng thời gian hoàn tất.
- **Noisy neighbor:** một workload khác trên cùng máy chủ, máy ảo hoặc hạ tầng gây tranh chấp tài nguyên.
- **Retry khuếch đại tải:** yêu cầu chậm kích hoạt retry, làm tăng thêm lưu lượng và khiến hệ thống càng quá tải.

Một hệ thống có thể có p50 rất tốt nhưng p99 rất xấu. Khi đó, tối ưu thêm đường đi thông thường có thể đem lại ít lợi ích hơn việc tìm và xử lý nguyên nhân của những mẫu chậm.

### Minh họa phân phối độ trễ

```text
Số yêu cầu
  ^
  |       ******
  |      *********
  |     ***********
  |    *************
  |   ***************
  |  *****************                    *
  | *******************                  **
  +------------------------------------------------> Latency
      nhanh      p50      p95        p99       rất chậm
```

Đây là hình minh họa khái niệm: phần lớn mẫu nằm ở vùng latency thấp, trong khi một số ít kéo dài sang bên phải tạo thành đuôi. Độ dài và hình dạng tail phụ thuộc workload, kiến trúc và tình trạng hệ thống.

## 5. Vì sao tail latency quan trọng trong hệ phân tán?

Một yêu cầu đầu-cuối có thể cần gọi nhiều dịch vụ con song song. Nếu hệ thống chỉ trả kết quả sau khi tất cả dịch vụ con hoàn tất, thời gian phản hồi phụ thuộc vào dịch vụ chậm nhất.

Giả sử một yêu cầu gọi 100 dịch vụ con độc lập. Mỗi dịch vụ con có xác suất 99% hoàn tất trong một ngưỡng thời gian nhất định. Xác suất tất cả 100 dịch vụ đều hoàn tất trong ngưỡng đó là:

\[
P(\text{tất cả đúng hạn}) = 0{,}99^{100} \approx 0{,}366
\]

Như vậy, chỉ khoảng 36,6% yêu cầu đầu-cuối có tất cả dịch vụ con hoàn tất trong ngưỡng; khoảng 63,4% có ít nhất một dịch vụ con vượt ngưỡng. Phép tính giả định các dịch vụ độc lập và cùng xác suất; trong thực tế, lỗi tương quan hoặc chia sẻ hạ tầng có thể làm kết quả khác đi.

Ví dụ này giải thích vì sao tail latency có thể bị khuếch đại bởi fan-out. Một dịch vụ con có p99 tốt chưa chắc bảo đảm yêu cầu đầu-cuối có p99 tương đương khi phải chờ nhiều dịch vụ.

Các cách giảm ảnh hưởng của tail latency có thể gồm:

- Giảm số lời gọi phụ thuộc trong đường đi quan trọng.
- Chạy song song những thao tác độc lập thay vì nối tiếp.
- Đặt deadline đầu-cuối và truyền thời gian còn lại xuống các dịch vụ con.
- Dùng cache hoặc dữ liệu dự phòng khi phù hợp.
- Dùng hedged request có kiểm soát cho một số thao tác đọc, đồng thời hủy hoặc bỏ qua yêu cầu chậm khi đã có kết quả hợp lệ.
- Giảm nguyên nhân gây hàng đợi và tranh chấp tài nguyên.

Hedged request có thể giảm latency ở một số trường hợp nhưng cũng tạo thêm tải. Cần giới hạn số request phụ và theo dõi tác động đến hệ thống.

## 6. Quan hệ giữa throughput, latency và tải

Thông lượng và độ trễ thay đổi theo mức tải. Khi tải thấp, hệ thống có thể xử lý yêu cầu gần như ngay khi chúng đến. Khi tải tăng, CPU, bộ nhớ, mạng hoặc thiết bị lưu trữ bắt đầu bận hơn; yêu cầu có thể phải xếp hàng. Đến gần mức bão hòa, một thay đổi nhỏ của tải có thể khiến latency tăng rất nhanh.

Một hệ thống có thể trải qua ba vùng:

1. **Tải thấp:** tài nguyên còn dư, throughput tăng gần theo tốc độ yêu cầu đến và latency tương đối ổn định.
2. **Vùng tải cao nhưng còn ổn định:** tài nguyên được sử dụng nhiều, hàng đợi xuất hiện và latency tăng; throughput vẫn có thể tăng.
3. **Bão hòa hoặc quá tải:** throughput hoàn tất đạt trần hoặc giảm, hàng đợi tăng, latency và tỷ lệ lỗi tăng mạnh.

```text
Throughput                         Latency
    ^                                  ^
    |              ______              |                 /
    |           __/                     |              __/
    |        __/                        |           __/
    |     __/                           |        __/
    |____/                              |_______/
    +--------------------> Load         +--------------------> Load
             bão hòa                              bão hòa
```

Hai đường cong chỉ minh họa xu hướng thường gặp, không phải dạng bắt buộc của mọi hệ thống. Một hệ thống có thể giảm throughput khi quá tải do timeout, retry, thrashing hoặc lỗi dây chuyền.

### Định luật Little

Trong một hệ thống ổn định, **định luật Little** liên hệ số công việc trung bình đang ở trong hệ thống, throughput và thời gian trung bình ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số yêu cầu trung bình đang ở trong hệ thống, bao gồm yêu cầu đang chờ và đang xử lý.
- \(\lambda\): throughput trung bình, tính bằng yêu cầu mỗi giây.
- \(W\): thời gian trung bình một yêu cầu ở trong hệ thống, tính bằng giây.

Ví dụ, một dịch vụ hoàn thành trung bình 200 yêu cầu mỗi giây và mỗi yêu cầu ở trong hệ thống trung bình 0,25 giây. Số yêu cầu trung bình đang chờ hoặc được xử lý là:

\[
L = 200 \times 0{,}25 = 50\ \text{yêu cầu}
\]

Định luật Little áp dụng cho hệ thống ổn định với ranh giới đo nhất quán. Nó không khẳng định rằng tăng số yêu cầu đồng thời luôn làm throughput tăng; khi hệ thống quá tải, hàng đợi có thể tăng mà throughput không tăng tương ứng.

## 7. Đo latency và throughput đúng cách

Một phép đo chỉ có ích khi biết chính xác điều gì được đo. Trước khi chạy benchmark hoặc load test, hãy xác định:

- **Ranh giới đo:** tính từ lúc client gửi, lúc server nhận, lúc vào hàng đợi hay lúc bắt đầu xử lý?
- **Đơn vị công việc:** yêu cầu đến, yêu cầu hoàn tất, giao dịch thành công hay byte được xử lý?
- **Phạm vi thời gian:** đo trong 10 giây, một phút hay một giờ? Có bỏ qua giai đoạn khởi động không?
- **Điều kiện tải:** số client đồng thời, tốc độ yêu cầu đến, kích thước dữ liệu và tỷ lệ đọc/ghi.
- **Trạng thái hệ thống:** cache nóng hay lạnh, dữ liệu đã nằm trong RAM hay phải đọc từ đĩa, có workload khác chạy cùng lúc không?
- **Tỷ lệ lỗi:** timeout, lỗi ứng dụng và yêu cầu bị từ chối có được ghi nhận riêng không?

### Dùng đồng hồ phù hợp

Khi đo thời lượng trong cùng một máy, nên dùng đồng hồ đơn điệu hoặc performance counter, chẳng hạn `time.perf_counter_ns()` trong Python. Đồng hồ thời gian thực (*wall clock*) có thể bị điều chỉnh và không phù hợp để lấy hiệu thời gian chính xác cho benchmark.

Ví dụ đo một thao tác:

```python
import time

start_ns = time.perf_counter_ns()
result = perform_request()
end_ns = time.perf_counter_ns()

latency_ms = (end_ns - start_ns) / 1_000_000
```

Nếu đo từ client, kết quả có thể bao gồm thời gian mạng hai chiều, chờ phía client, xử lý server và thời gian nhận phản hồi. Nếu đo bên trong server, kết quả có thể không bao gồm thời gian truyền mạng hoặc thời gian chờ trước khi request đến server. Cả hai góc nhìn đều hữu ích, nhưng cần ghi rõ ranh giới.

### Thu thập phân phối thay vì chỉ lưu trung bình

Với từng mẫu latency, có thể lưu histogram hoặc bộ dữ liệu để tính mean, p50, p95, p99 và p99.9. Trong hệ thống chạy lâu, histogram có thể giảm bộ nhớ so với lưu mọi mẫu, nhưng cần chọn bucket hoặc cấu trúc có độ phân giải đủ tốt ở vùng tail.

Không nên tính p99 của mỗi máy chủ rồi lấy trung bình các p99 để tạo p99 toàn cụm. Percentile không có tính cộng tuyến tính. Muốn có percentile tổng hợp, cần gộp histogram tương thích hoặc gộp mẫu thô theo cùng quy tắc rồi tính lại percentile.

Tương tự, trung bình của các trung bình chỉ đúng khi mỗi trung bình được cân trọng số theo số mẫu tương ứng. Nếu máy A đo 10 yêu cầu và máy B đo 10.000 yêu cầu, lấy trung bình đơn giản của hai giá trị mean sẽ cho kết quả sai lệch.

## 8. Coordinated omission trong kiểm thử tải

**Coordinated omission** là sai lệch đo có thể xuất hiện khi công cụ kiểm thử chỉ gửi yêu cầu mới sau khi yêu cầu trước hoàn tất. Khi hệ thống chậm, công cụ cũng tự giảm tốc độ gửi. Chính lúc hệ thống đang chậm nhất, phép đo lại thu thập ít mẫu hơn, khiến histogram latency trông tốt hơn thực tế dưới một tốc độ yêu cầu đến cố định.

Ví dụ, công cụ muốn tạo tải 100 yêu cầu mỗi giây nhưng dùng một luồng gửi tuần tự. Nếu một yêu cầu mất 500 ms, công cụ phải chờ nửa giây mới gửi yêu cầu tiếp theo. Trong khoảng đó, nó không tạo các yêu cầu mà một nguồn tải độc lập lẽ ra vẫn gửi đến. Thời gian chờ của các yêu cầu bị bỏ qua không xuất hiện trong thống kê.

Để giảm sai lệch:

- Dùng mô hình tải mở (*open-loop*) khi cần mô phỏng tốc độ yêu cầu đến độc lập với thời gian phản hồi.
- Lập lịch thời điểm gửi theo tốc độ mục tiêu và ghi nhận độ trễ kể cả khi yêu cầu bị trễ so với lịch.
- Nếu dùng mô hình tải đóng (*closed-loop*) với số client cố định, hãy nêu rõ đó là mô hình tải đang đo.
- Theo dõi cả tốc độ gửi, tốc độ hoàn tất, số yêu cầu đang chờ và số lỗi.

Mô hình open-loop có thể tạo lượng yêu cầu vượt quá khả năng xử lý và làm hàng đợi tăng rất nhanh. Cần đặt giới hạn an toàn cho tải thử nghiệm và quan sát sức khỏe hệ thống.

## 9. Đọc percentile cùng tỷ lệ lỗi và SLO

Một chỉ số latency riêng lẻ không mô tả toàn bộ chất lượng dịch vụ. Ví dụ, dịch vụ có thể báo p99 = 100 ms nhưng từ chối 30% yêu cầu khi quá tải. Nếu chỉ tính latency của những yêu cầu thành công, báo cáo sẽ bỏ qua phần người dùng không nhận được kết quả.

Khi đánh giá dịch vụ, nên kết hợp:

- Throughput yêu cầu đến và throughput hoàn tất thành công.
- Tỷ lệ lỗi, timeout và yêu cầu bị từ chối.
- p50, p95, p99 hoặc percentile phù hợp với mục tiêu dịch vụ.
- Tài nguyên như CPU, bộ nhớ, I/O, mạng và độ dài hàng đợi.
- Mức tải, số yêu cầu đồng thời và loại thao tác.

**SLO** (*Service Level Objective*) là mục tiêu chất lượng dịch vụ được xác định bằng một chỉ số và một cửa sổ đo. Ví dụ: 99% yêu cầu đọc thành công trong 30 ngày có latency không vượt quá 300 ms. Cách diễn đạt này cần định nghĩa rõ yêu cầu nào được tính, lỗi có được xem là không đạt hay không, cách lấy mẫu và cách tính percentile.

SLO thường được áp dụng cho một endpoint hoặc nhóm thao tác cụ thể. Gộp mọi loại yêu cầu có đặc tính khác nhau vào một percentile có thể che giấu vấn đề của nhóm quan trọng. Nên phân nhóm theo endpoint, loại giao dịch hoặc vùng địa lý khi điều đó có ý nghĩa vận hành.

## 10. Những nhầm lẫn thường gặp

**Cho rằng throughput cao đồng nghĩa latency thấp.** Hệ thống có thể xử lý nhiều yêu cầu mỗi giây nhưng một số yêu cầu vẫn phải chờ lâu trong hàng đợi. Cần đọc cả hai chỉ số.

**Chỉ báo cáo latency trung bình.** Trung bình có thể che khuất tail. Hãy xem median và các percentile cao phù hợp với mục tiêu dịch vụ.

**Cho rằng p99 là thời gian tối đa.** p99 chỉ nói khoảng 99% mẫu không vượt giá trị đó; khoảng 1% còn lại có thể chậm hơn rất nhiều.

**So sánh percentile từ các tập mẫu quá nhỏ.** Một số ít mẫu không đủ để ước lượng ổn định p99 hoặc p99.9. Cần đủ mẫu và cửa sổ đo phù hợp.

**Lấy trung bình của các p99.** Percentile của toàn bộ dữ liệu không bằng trung bình percentile của từng máy. Hãy gộp histogram hoặc mẫu tương thích rồi tính lại.

**Bỏ qua yêu cầu lỗi hoặc timeout.** Chỉ tính mẫu thành công có thể làm latency trông tốt hơn trong khi trải nghiệm thực tế xấu đi. Báo cáo lỗi và throughput thành công cùng latency.

**Chạy benchmark chỉ ở tải thấp.** Kết quả tải thấp không dự báo được hành vi khi hệ thống gần bão hòa. Cần đo qua nhiều mức tải và tìm điểm throughput bắt đầu chững trong khi latency tăng.

**Dùng thời gian wall clock để đo duration.** Điều chỉnh đồng hồ có thể làm phép đo sai. Dùng monotonic clock hoặc performance counter.

## 11. Quy trình đánh giá hiệu năng

Một quy trình thực tế có thể gồm:

1. **Xác định mục tiêu:** hệ thống cần throughput bao nhiêu, p95/p99 tối đa bao nhiêu và tỷ lệ lỗi cho phép là bao nhiêu?
2. **Chọn workload đại diện:** xác định tỷ lệ đọc/ghi, kích thước payload, phân bố khóa dữ liệu, số client và kiểu truy cập.
3. **Xác định ranh giới đo:** thống nhất thời điểm bắt đầu, kết thúc và cách xử lý yêu cầu lỗi.
4. **Chạy qua nhiều mức tải:** bắt đầu thấp, tăng dần tốc độ đến vùng bão hòa; quan sát throughput, latency và hàng đợi.
5. **Thu thập phân phối:** ghi histogram và p50/p95/p99; dùng đủ mẫu và tránh coordinated omission.
6. **Tìm nguyên nhân tail:** đối chiếu yêu cầu chậm với log, trace, GC pause, cache miss, retry, I/O và tranh chấp tài nguyên.
7. **Thay đổi một yếu tố có kiểm soát:** đo lại cùng workload, môi trường và thời lượng để so sánh công bằng.
8. **Đánh giá đánh đổi:** xác nhận throughput tăng không làm latency hoặc tỷ lệ lỗi vượt mục tiêu.

Khi cần tìm nguyên nhân một request chậm, distributed tracing có thể liên kết thời gian ở client, gateway và từng dịch vụ phụ thuộc. Histogram cho biết phân phối tổng thể; trace giúp tìm chặng cụ thể gây ra phần đuôi.

## Ghi nhớ

Throughput đo lượng công việc hoàn tất trong một đơn vị thời gian; latency đo thời gian một công việc cần để hoàn tất theo ranh giới đã chọn. Trung bình cho biết mức tổng quát nhưng có thể che giấu các yêu cầu rất chậm. Percentile như p50, p95 và p99 cho biết vị trí trong phân phối, còn tail latency tập trung vào phần yêu cầu chậm nhất. Khi tải tăng, hàng đợi có thể làm latency tăng nhanh dù throughput đã gần đạt trần. Đánh giá đúng cần đo đủ mẫu, dùng đồng hồ đơn điệu, theo dõi lỗi, tránh coordinated omission và đọc throughput, percentile cùng trạng thái tài nguyên trong cùng điều kiện workload.
