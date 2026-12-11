# Độ trễ trung bình, p95, p99 và độ biến thiên

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập, cùng những đánh đổi về thứ tự, độ tin cậy và độ trễ. Khi đo hiệu năng, chỉ nhìn vào độ trễ trung bình thường chưa đủ. Một dịch vụ có thể phản hồi rất nhanh với phần lớn yêu cầu nhưng vẫn khiến một nhóm nhỏ người dùng phải chờ lâu vì mất gói, retransmission, hàng đợi bị đầy, xử lý phía máy chủ hoặc lịch chạy của ứng dụng.

Để thấy rõ phần đuôi của phân phối độ trễ, cần theo dõi **mean (trung bình)**, **p95**, **p99** và **độ biến thiên**. Mean mô tả mức trung bình; p95 và p99 mô tả ngưỡng mà 95% hoặc 99% mẫu nằm ở hoặc thấp hơn; độ biến thiên cho biết kết quả dao động ra sao. Các chỉ số này giúp phân biệt một hệ thống thường nhanh nhưng đôi lúc chậm với một hệ thống có độ trễ ổn định hơn.

## 1. Độ trễ đang được đo ở đâu?

Trước khi tính mean hay percentile, phải định nghĩa chính xác điểm bắt đầu và điểm kết thúc của phép đo. Từ “latency” có thể chỉ nhiều khoảng thời gian khác nhau:

| Chỉ số | Điểm bắt đầu và kết thúc | Điều nó phản ánh |
|---|---|---|
| DNS lookup time | Bắt đầu phân giải tên đến khi có kết quả địa chỉ | Chi phí phân giải tên, cache và đường đến DNS resolver. |
| TCP connect time | Bắt đầu gọi `connect()` đến khi kết nối TCP được thiết lập | Thời gian thiết lập TCP, thường chịu ảnh hưởng của RTT và tình trạng mạng. |
| TLS handshake time | Bắt đầu thương lượng TLS đến khi hoàn tất | Chi phí thiết lập bảo mật, chứng chỉ, RTT và xử lý mật mã. |
| Time to first byte (TTFB) | Gửi yêu cầu đến khi nhận byte phản hồi đầu tiên | Mạng chiều đi, hàng đợi, xử lý server và mạng chiều về đến byte đầu tiên. |
| Request/response latency | Bắt đầu gửi yêu cầu đến khi nhận đủ phản hồi theo giao thức ứng dụng | Thời gian hoàn tất một thao tác mà người dùng hoặc ứng dụng quan tâm. |
| RTT | Gửi một gói/yêu cầu thăm dò đến khi nhận phản hồi tương ứng | Thời gian khứ hồi giữa hai điểm đo, gồm cả chiều đi và chiều về. |
| One-way delay | Thời điểm gói rời nguồn đến thời điểm gói đến đích | Độ trễ một chiều; cần đồng bộ đồng hồ giữa hai đầu đủ chính xác. |

Không nên so sánh hai con số cùng tên nếu chúng được đo ở các ranh giới khác nhau. Ví dụ, ping đo RTT của ICMP; nó không đo đầy đủ thời gian xử lý một HTTP request. Tương tự, TTFB không giống thời gian tải xong toàn bộ response.

### Độ trễ mạng và độ trễ ứng dụng

Thời gian một yêu cầu hoàn tất có thể bao gồm nhiều thành phần:

```text
Client gửi
   |
   v
Mạng chiều đi
   |
   v
Hàng đợi / nhận dữ liệu tại server
   |
   v
Xử lý ứng dụng / database / dịch vụ phụ trợ
   |
   v
Mạng chiều về
   |
   v
Client nhận đủ response
```

Nếu chỉ đo từ client, kết quả là latency đầu cuối và phản ánh trải nghiệm thực tế, nhưng không tự chỉ ra thành phần nào gây chậm. Để tìm nguyên nhân, cần thêm timestamp hoặc trace ở các ranh giới như lúc server nhận request, bắt đầu xử lý, kết thúc xử lý và gửi response.

## 2. Mean (độ trễ trung bình)

Mean được tính bằng tổng các giá trị đo chia cho số mẫu:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Trong đó, `x_i` là độ trễ của mẫu thứ `i`, còn `n` là tổng số mẫu hợp lệ theo quy tắc đo đã xác định.

Ví dụ, năm request có độ trễ lần lượt là `10`, `12`, `13`, `15` và `50` ms:

```text
Mean = (10 + 12 + 13 + 15 + 50) / 5
     = 100 / 5
     = 20 ms
```

Mean dễ tính và hữu ích khi theo dõi xu hướng tổng thể. Tuy nhiên, nó nhạy với các giá trị rất lớn và có thể che khuất trải nghiệm của nhóm yêu cầu chậm. Trong ví dụ, bốn request hoàn tất trong 10–15 ms, nhưng mean là 20 ms do một request mất 50 ms.

Mean cũng không cho biết phân phối có tập trung hay phân tán. Hai hệ thống có mean 30 ms có thể rất khác nhau: một hệ thống luôn quanh 28–32 ms, hệ thống kia thường 10 ms nhưng đôi lúc lên đến vài trăm ms.

## 3. Percentile: p50, p95 và p99

Percentile là ngưỡng trong phân phối mẫu. **p95 = 100 ms** có nghĩa khoảng 95% mẫu có độ trễ không vượt quá 100 ms và khoảng 5% mẫu nằm ở phía trên ngưỡng đó, theo quy ước percentile được sử dụng. Tương tự, **p99 = 250 ms** nghĩa là khoảng 99% mẫu không vượt quá 250 ms và khoảng 1% nằm ở phần đuôi cao hơn.

| Chỉ số | Cách đọc | Câu hỏi nó giúp trả lời |
|---|---|---|
| p50 | Trung vị; một nửa mẫu ở hoặc thấp hơn ngưỡng | Một yêu cầu điển hình thường mất bao lâu? |
| p90 | 90% mẫu ở hoặc thấp hơn ngưỡng | Nhóm 10% chậm nhất bắt đầu từ mức nào? |
| p95 | 95% mẫu ở hoặc thấp hơn ngưỡng | Nhóm 5% chậm nhất có thể phải chờ ít nhất khoảng bao lâu? |
| p99 | 99% mẫu ở hoặc thấp hơn ngưỡng | Đuôi chậm hơn của phân phối đang ở mức nào? |
| p99.9 | 99,9% mẫu ở hoặc thấp hơn ngưỡng | Các trường hợp rất hiếm nhưng có thể ảnh hưởng nghiêm trọng đang chậm đến đâu? |

Percentile không nói rằng mọi request đều hoàn tất trong ngưỡng đó. Nếu p99 là 250 ms, vẫn có thể có request mất 1 giây hoặc timeout. Vì vậy, nên xem percentile cùng với số mẫu, tỷ lệ lỗi, timeout và giá trị tối đa.

### Ví dụ: mean thấp nhưng p99 cao

Giả sử có 100 request với phân phối sau:

| Số request | Độ trễ |
|---:|---:|
| 90 | 20 ms |
| 5 | 40 ms |
| 4 | 100 ms |
| 1 | 600 ms |

Mean là:

\[
\frac{90\times20+5\times40+4\times100+1\times600}{100}=30\text{ ms}
\]

Với cách tính nearest-rank, p95 là `40 ms`, p99 là `100 ms`, trong khi giá trị lớn nhất là `600 ms`. Nếu dashboard chỉ hiển thị mean 30 ms, người xem có thể bỏ qua việc một số request chậm hơn nhiều.

*Minh họa phân phối mẫu: phần lớn request nhanh, nhưng vẫn có đuôi độ trễ cao.*

```text
Số request
90 | ██████████████████████████████████████████████████  20 ms
 5 | ███                                                 40 ms
 4 | ██                                                  100 ms
 1 | █                                                   600 ms
   +------------------------------------------------------------
```

## 4. Cách tính percentile từ một tập mẫu

Một cách đơn giản là sắp xếp các mẫu tăng dần rồi chọn phần tử ở thứ hạng tương ứng. Với quy tắc **nearest-rank**, thứ hạng của percentile (p) là:

\[
r=\lceil p\times n\rceil
\]

Trong đó `p` được biểu diễn từ 0 đến 1. Phần tử ở vị trí `r` (đếm từ 1) là percentile theo quy tắc này.

Ví dụ với 100 mẫu, p95 lấy phần tử thứ 95 và p99 lấy phần tử thứ 99 sau khi sắp xếp. Có nhiều phương pháp tính percentile khác nhau, đặc biệt khi số mẫu nhỏ hoặc percentile nằm giữa hai mẫu. Một số công cụ nội suy giữa các giá trị thay vì dùng nearest-rank. Do đó, khi so sánh kết quả giữa công cụ, cần dùng cùng định nghĩa hoặc ghi rõ thuật toán.

Ví dụ Python dùng nearest-rank:

```python
from math import ceil

def percentile_nearest_rank(samples, p):
    if not samples:
        raise ValueError("Cần ít nhất một mẫu")
    if not 0 < p <= 1:
        raise ValueError("p phải nằm trong khoảng (0, 1]")

    ordered = sorted(samples)
    rank = ceil(p * len(ordered))
    return ordered[rank - 1]

latencies_ms = [10, 12, 13, 15, 50]

print("p50:", percentile_nearest_rank(latencies_ms, 0.50))
print("p95:", percentile_nearest_rank(latencies_ms, 0.95))
print("p99:", percentile_nearest_rank(latencies_ms, 0.99))
```

Với tập chỉ có năm mẫu, p95 và p99 theo nearest-rank đều rơi vào mẫu lớn nhất. Kết quả đó không có nghĩa ta đã ước lượng tốt phần đuôi của một hệ thống thực; nó chỉ phản ánh tập mẫu quá nhỏ. Muốn đánh giá tail latency, cần thu thập đủ số lượng request trong một khoảng thời gian và tải đại diện.

## 5. Độ biến thiên: variance, standard deviation và jitter

Hai dịch vụ có mean giống nhau vẫn có thể đem lại trải nghiệm rất khác nhau nếu một dịch vụ có độ trễ ổn định còn dịch vụ kia dao động mạnh.

### Variance và standard deviation

Variance (phương sai) đo mức phân tán bình phương quanh mean. Với một tập mẫu, sample variance thường được tính bằng:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Standard deviation (độ lệch chuẩn) là căn bậc hai của phương sai:

\[
s=\sqrt{s^2}
\]

Độ lệch chuẩn có cùng đơn vị với độ trễ, ví dụ ms, nên dễ diễn giải hơn phương sai. Giá trị nhỏ thường cho thấy mẫu tập trung quanh mean; giá trị lớn cho thấy độ trễ phân tán rộng hơn. Tuy nhiên, với phân phối lệch mạnh hoặc có đuôi dài, standard deviation cũng có thể bị ảnh hưởng bởi outlier.

### Jitter

Jitter thường mô tả sự thay đổi độ trễ hoặc thời gian đến giữa các gói liên tiếp. Không có một công thức duy nhất được mọi ứng dụng dùng giống nhau. Một cách đơn giản để theo dõi độ dao động là tính độ chênh lệch tuyệt đối giữa hai mẫu liên tiếp:

\[
J_i=|d_i-d_{i-1}|
\]

Trong đó `d_i` là độ trễ của mẫu thứ `i`. Với thoại/video thời gian thực, các giao thức và công cụ có thể dùng định nghĩa interarrival jitter riêng; ví dụ RTP dùng một phép ước lượng có làm mượt dựa trên chênh lệch giữa khoảng cách thời gian gửi và nhận. Khi báo cáo jitter, phải ghi rõ định nghĩa hoặc công cụ đang dùng.

Jitter thấp thường giúp phát lại âm thanh/video đều hơn. Jitter cao khiến receiver phải dùng buffer lớn hơn để làm phẳng biến động, đổi lại có thể tăng độ trễ phát lại. Nếu buffer quá nhỏ, gói đến muộn có thể bị bỏ dù cuối cùng vẫn đến đích.

## 6. Vì sao p95 và p99 quan trọng với TCP?

TCP cung cấp luồng byte tin cậy và đúng thứ tự. Khi một segment bị mất, TCP có thể phát hiện qua ACK trùng lặp hoặc timeout rồi truyền lại. Dữ liệu đến sau khoảng trống có thể phải chờ byte thiếu được khôi phục trước khi ứng dụng nhận đủ luồng theo thứ tự. Điều này có thể làm một tỷ lệ nhỏ request chậm hơn đáng kể so với phần lớn request.

Các yếu tố có thể làm tail latency TCP tăng:

- **RTT tăng:** ACK và phản hồi cần nhiều thời gian hơn để đi về.
- **Retransmission:** segment mất phải được truyền lại; thời gian chờ phát hiện mất và khôi phục có thể kéo dài request.
- **Congestion control:** khi phát hiện tắc nghẽn, TCP điều chỉnh tốc độ gửi; throughput và thời gian hoàn tất có thể thay đổi.
- **Receive window nhỏ:** ứng dụng nhận đọc chậm hoặc buffer đầy có thể giới hạn dữ liệu đang truyền.
- **Head-of-line blocking trong một luồng:** byte đến sau không thể được giao vượt qua khoảng trống byte bị mất.
- **Thiết lập kết nối:** nếu mỗi request tạo kết nối mới, thời gian handshake có thể cộng vào thời gian hoàn tất; tái sử dụng kết nối làm thay đổi kết quả đo.

Không phải mọi request có p99 cao đều do TCP retransmission. Hàng đợi server, database, lock, garbage collection, scheduler hoặc dịch vụ phụ trợ cũng có thể tạo tail latency. Cần đối chiếu metric ứng dụng và packet capture.

## 7. Vì sao p95, p99 và jitter quan trọng với UDP?

UDP chuyển datagram độc lập và không tự truyền lại, sắp xếp thứ tự hay điều khiển tắc nghẽn. Vì vậy, độ trễ của một datagram đến đích có thể thấp, nhưng một datagram khác có thể đến muộn, sai thứ tự hoặc không đến.

Khi đo UDP, không nên chỉ tính percentile trên những datagram đã nhận mà bỏ qua datagram bị mất. Cách đó tạo ra thiên lệch: các mẫu mất hoàn toàn không có độ trễ nhận được, trong khi chính mất gói có thể là vấn đề lớn nhất của ứng dụng. Hãy báo cáo riêng:

- Độ trễ của datagram nhận được, gồm p50/p95/p99.
- Tỷ lệ mất datagram trên tổng số datagram gửi.
- Jitter theo định nghĩa đã chọn.
- Tỷ lệ datagram đến sai thứ tự hoặc trùng lặp nếu ứng dụng theo dõi được.
- Tỷ lệ request timeout hoặc không nhận được phản hồi.

Nếu ứng dụng UDP thêm ACK và retransmission ở tầng ứng dụng, hãy đo cả latency của lần gửi đầu và thời gian hoàn tất sau khi retry. Một datagram đến muộn có thể không còn hữu ích nếu đã vượt deadline, dù cuối cùng vẫn được nhận.

## 8. Lấy mẫu đúng: đồng hồ, số mẫu và điều kiện đo

### Dùng đồng hồ monotonic cho khoảng thời gian

Khi đo thời gian trong cùng một máy, nên dùng đồng hồ monotonic có độ phân giải phù hợp, chẳng hạn `time.perf_counter_ns()` trong Python. Đồng hồ monotonic không bị nhảy lùi hoặc tiến do đồng bộ thời gian hệ thống như đồng hồ lịch.

```python
import time

start = time.perf_counter_ns()
send_request()
wait_for_complete_response()
elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
print(f"Request latency: {elapsed_ms:.3f} ms")
```

Ví dụ trên đo thời gian đầu cuối trong tiến trình client, từ trước khi gửi đến khi nhận đủ phản hồi theo định nghĩa của `wait_for_complete_response()`. Nếu hàm chỉ chờ byte đầu tiên, đây là thời gian đến byte đầu tiên chứ không phải thời gian hoàn tất response.

Đo one-way delay bằng timestamp ở hai máy cần đồng bộ đồng hồ đủ chính xác. Sai lệch clock giữa hai máy có thể lớn hơn chính độ trễ cần đo. Nếu không có đồng bộ đáng tin cậy, đo RTT bằng một đồng hồ monotonic ở cùng máy thường dễ diễn giải hơn.

### Thu thập đủ mẫu và giữ điều kiện nhất quán

Một phép đo có ý nghĩa cần xác định:

1. **Số mẫu:** p99 cần nhiều mẫu hơn mean để ước lượng phần đuôi; vài chục request không đủ để kết luận ổn định về p99.
2. **Thời gian warm-up:** bỏ qua hoặc đánh dấu giai đoạn khởi động nếu cache, kết nối, JIT hoặc pool chưa ổn định; không loại bỏ mẫu chậm tùy tiện sau khi đã bắt đầu đo.
3. **Tải thử:** ghi rõ số client đồng thời, tốc độ request, kích thước payload và thời gian chạy.
4. **Kết nối:** phân biệt đo kết nối mới với kết nối TCP đã tái sử dụng; ghi rõ TLS có nằm trong khoảng đo hay không.
5. **Đường mạng:** ghi lại hai đầu đo, tuyến, Wi-Fi/Ethernet/VPN và điều kiện tải nền.
6. **Lỗi và timeout:** ghi nhận riêng; không âm thầm bỏ các request thất bại khỏi báo cáo latency.
7. **Phân nhóm:** tách theo endpoint, giao thức, vùng địa lý, loại request và kích thước payload khi các nhóm có hành vi khác nhau.

### Chọn cửa sổ đo phù hợp

Percentile tính trên một cửa sổ dài có thể che mất đợt chậm ngắn. Ngược lại, cửa sổ quá ngắn có quá ít mẫu và làm p99 dao động mạnh. Nên theo dõi cả cửa sổ ngắn để phát hiện sự cố tức thời và cửa sổ dài hơn để thấy xu hướng. Luôn hiển thị số lượng mẫu đi kèm percentile.

## 9. Histogram và cách tổng hợp nhiều máy

Histogram chia độ trễ thành các bucket, ví dụ `0–10 ms`, `10–20 ms`, `20–50 ms`, `50–100 ms`, `100–250 ms` và `trên 250 ms`. Nó cho thấy phân phối thay đổi theo thời gian và cho phép ước lượng percentile mà không cần lưu mọi mẫu riêng lẻ, nếu bucket có độ phân giải phù hợp.

Khi tổng hợp nhiều worker hoặc instance, không nên lấy trung bình các p95 hoặc p99 riêng lẻ để coi đó là percentile toàn hệ thống. Percentile không có tính cộng gộp tuyến tính. Hãy hợp nhất dữ liệu mẫu hoặc histogram có bucket tương thích rồi tính percentile trên phân phối kết hợp.

Ví dụ:

| Instance | Số request | p95 riêng |
|---|---:|---:|
| A | 10.000 | 40 ms |
| B | 1.000 | 200 ms |

Trung bình đơn giản của hai p95 là 120 ms, nhưng đây không phải p95 của toàn bộ 11.000 request. Phân phối kết hợp phụ thuộc số lượng và giá trị của tất cả mẫu ở từng instance. Cần merge histogram hoặc dữ liệu gốc để tính đúng.

Bucket histogram phải đủ chi tiết ở vùng quan tâm. Nếu bucket cuối là `100 ms trở lên`, không thể phân biệt p99 là 110 ms hay 2 giây chỉ từ bucket đó. Với hệ thống có yêu cầu tail latency chặt, hãy chọn bucket hoặc cấu trúc histogram có độ phân giải đủ cao ở phần đuôi.

## 10. Đọc các chỉ số cùng nhau

Không có một chỉ số duy nhất mô tả đầy đủ hiệu năng. Một dashboard nên kết hợp latency distribution, throughput, lỗi và mức tải:

| Chỉ số | Điều cần quan sát | Cách diễn giải khi tăng |
|---|---|---|
| Mean latency | Xu hướng thời gian trung bình | Có thể có suy giảm rộng trên nhiều request. |
| p95/p99 | Phần đuôi phân phối | Một nhóm request chậm hơn nhiều; cần tìm queue, retry hoặc tác vụ chậm. |
| Standard deviation/jitter | Mức dao động | Đường truyền hoặc xử lý thiếu ổn định; cần xem thời điểm và phân nhóm. |
| Throughput | Request hoặc byte hữu ích mỗi giây | Có thể giảm do tắc nghẽn, giới hạn tài nguyên hoặc retry. |
| Error/timeout rate | Tỷ lệ yêu cầu không hoàn tất | Latency của các request thành công có thể trông tốt giả tạo nếu lỗi bị loại khỏi phép đo. |
| CPU/memory/queue depth | Tài nguyên và lượng công việc chờ | Có thể chỉ ra server hoặc worker đang quá tải. |
| TCP retransmissions | Dữ liệu TCP phải gửi lại | Có thể là dấu hiệu loss hoặc tắc nghẽn; cần xem cùng RTT và cửa sổ. |

Một ví dụ diễn giải:

- Mean ổn định nhưng p99 tăng: có thể chỉ một nhóm request bị chậm do retry, queue hoặc một backend cụ thể.
- Mean và p95 cùng tăng: suy giảm có thể ảnh hưởng rộng hơn, chẳng hạn tải nền hoặc RTT tăng.
- p99 tăng cùng timeout/loss: cần kiểm tra mạng, retransmission và deadline.
- Jitter tăng nhưng mean gần như không đổi: độ trễ dao động mạnh hơn dù mức trung bình chưa thay đổi.
- Throughput giảm trong khi p99 tăng: có thể có tắc nghẽn, giới hạn xử lý hoặc queueing delay.

Đây là các giả thuyết điều tra, không phải bằng chứng nguyên nhân. Cần phân tích theo thời gian và đối chiếu log, trace cùng packet capture.

## 11. Đo TCP và UDP một cách công bằng

Khi so sánh TCP và UDP, phải so sánh cùng một công việc ở tầng ứng dụng. Một bài đo TCP request/response có ACK, trong khi UDP chỉ đo thời gian gửi datagram một chiều, không phải hai phép đo tương đương.

Hãy thống nhất:

- Cùng hai đầu đo, tuyến mạng và thời điểm hoặc điều kiện tải tương đương.
- Cùng kích thước payload và cùng ý nghĩa của một request hoàn tất.
- Cùng cách tính từ lúc bắt đầu gửi đến khi ứng dụng nhận được kết quả.
- Với UDP, xác định có ACK, retry, sequence number và deadline hay không.
- Với TCP, ghi rõ kết nối mới hay tái sử dụng kết nối; có tính TCP handshake và TLS handshake hay không.
- Ghi cả mất gói, timeout, lỗi và dữ liệu không đến nơi, không chỉ latency của mẫu thành công.

Nếu UDP không có ACK, phép đo một chiều có thể cho thấy thời gian gửi rất thấp nhưng không cho biết datagram có đến ứng dụng đích hay không. Nếu ứng dụng UDP cần giao nhận tin cậy, đo đến khi nhận ACK hoặc hoàn tất tác vụ, và tính cả thời gian retry.

TCP có thể chịu chi phí handshake ở lần kết nối đầu, nhưng kết nối lâu dài có thể phục vụ nhiều request mà không lặp lại handshake. Một benchmark tạo kết nối mới cho mọi request sẽ đo một kiểu tải khác với ứng dụng thực tế có connection pooling hoặc keep-alive.

## 12. Công cụ quan sát và chẩn đoán

### ping và mtr

`ping` cung cấp RTT của ICMP echo nếu thiết bị và firewall cho phép. Nó hữu ích để quan sát biến động và mất gói ở mức cơ bản, nhưng không đại diện đầy đủ cho TCP/UDP hoặc xử lý ứng dụng. `mtr` kết hợp traceroute và ping để theo dõi tuyến cùng thống kê phản hồi từng hop; một hop không trả ICMP không nhất thiết có nghĩa là nó đang làm mất lưu lượng ứng dụng.

### iperf3

`iperf3` chủ yếu dùng để đo throughput TCP hoặc tải UDP, đồng thời cung cấp một số thông tin về loss và jitter cho bài đo UDP. Nó giúp kiểm tra năng lực đường truyền nhưng không thay thế phép đo latency của request ứng dụng.

Ví dụ:

```bash
# Server
iperf3 -s

# TCP throughput
iperf3 -c 192.0.2.20 -t 30

# UDP ở tốc độ mục tiêu 10 Mbit/s, payload 1200 byte
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30
```

Thay địa chỉ ví dụ bằng địa chỉ máy thử. Với UDP, xem bitrate nhận, jitter và số datagram mất. Tăng tốc độ gửi quá khả năng mạng có thể làm loss tăng và không có nghĩa ứng dụng đạt throughput hữu ích cao hơn.

### Wireshark và tcpdump

Wireshark giúp quan sát handshake, retransmission, RTT ước lượng và lưu lượng theo từng luồng. Một số display filter hữu ích:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
udp
```

Trên Linux, có thể bắt gói theo cổng ứng dụng:

```bash
sudo tcpdump -ni any 'tcp port 443 or udp port 443'
```

Packet capture cho biết điều gì xuất hiện tại điểm bắt gói. Nó không trực tiếp cho biết lúc ứng dụng xử lý xong request; cần đối chiếu timestamp của capture với log hoặc distributed trace.

### Kiểm tra trạng thái TCP trên Linux

```bash
# Thông tin TCP chi tiết, có thể gồm RTT, RTO, congestion window và retransmission
ss -ti

# Các kết nối TCP đã thiết lập
ss -nt state established
```

Các trường hiển thị phụ thuộc kernel và trạng thái socket. Dùng chúng như dữ liệu chẩn đoán bổ sung, không thay thế số đo end-to-end từ ứng dụng.

## 13. Quy trình điều tra khi p99 tăng đột biến

Giả sử dashboard cho thấy mean vẫn khoảng 35 ms nhưng p99 tăng từ 120 ms lên 900 ms. Hãy điều tra theo trình tự:

1. **Xác nhận phép đo:** kiểm tra điểm bắt đầu/kết thúc, đơn vị, cửa sổ thời gian, số mẫu và thuật toán percentile có thay đổi không.
2. **Phân nhóm request:** tách theo endpoint, vùng, instance, loại payload, giao thức và trạng thái kết nối để xem nhóm nào tạo đuôi chậm.
3. **Kiểm tra lỗi và timeout:** xác định có request thất bại bị loại khỏi latency histogram hay không; đối chiếu tỷ lệ timeout và retry.
4. **Kiểm tra tài nguyên server:** CPU, bộ nhớ, garbage collection, thread pool, event loop lag, queue depth, lock và thời gian truy vấn database.
5. **Kiểm tra TCP:** xem RTT, retransmission, duplicate ACK, RTO, receive window và thời điểm tạo kết nối mới.
6. **Kiểm tra UDP:** xem loss, jitter, datagram đến sai thứ tự, timeout và retransmission do ứng dụng tự triển khai.
7. **Đối chiếu trace và packet capture:** ghép thời gian client gửi, server nhận, server xử lý và client nhận phản hồi để tìm đoạn thời gian tăng.
8. **Thử tải có kiểm soát:** tái tạo tải, thay đổi một yếu tố mỗi lần và xác minh p95/p99 cùng throughput, loss và lỗi.

Ví dụ: nếu p99 tăng cùng retransmission TCP và RTT, có thể tuyến mạng đang mất gói hoặc tắc nghẽn. Nếu packet capture cho thấy dữ liệu đến server đúng lúc nhưng thời gian từ lúc server nhận đến lúc gửi response tăng, cần tập trung vào hàng đợi hoặc xử lý ứng dụng. Nếu UDP có jitter cao nhưng server xử lý nhanh, có thể biến động nằm trên đường truyền hoặc ở lịch gửi/nhận.

## 14. Các lỗi diễn giải thường gặp

| Cách hiểu sai | Cách hiểu đúng |
|---|---|
| Mean thấp nghĩa là mọi người dùng đều có trải nghiệm nhanh. | Mean có thể che khuất một nhóm request rất chậm; xem thêm p95, p99 và timeout. |
| p99 là độ trễ tối đa. | p99 là ngưỡng mà khoảng 99% mẫu không vượt qua; một phần nhỏ vẫn có thể chậm hơn. |
| p95 của hai instance lấy trung bình là p95 toàn hệ thống. | Cần hợp nhất mẫu hoặc histogram tương thích rồi tính percentile trên phân phối chung. |
| p99 từ vài chục request đủ đại diện. | Phần đuôi cần số mẫu đủ lớn; hiển thị sample count và tránh kết luận từ cửa sổ quá nhỏ. |
| Jitter luôn có một công thức duy nhất. | Định nghĩa phụ thuộc công cụ và giao thức; phải ghi rõ cách tính. |
| Ping RTT bằng latency của HTTP request. | ICMP RTT không bao gồm đầy đủ thiết lập, xử lý ứng dụng và response HTTP. |
| Chỉ tính request thành công để latency đẹp hơn. | Cần báo cáo timeout/lỗi riêng; bỏ mẫu thất bại có thể làm kết quả thiên lệch. |
| UDP gửi nhanh là UDP giao hàng nhanh. | Thời gian gửi không chứng minh datagram đã đến; cần đo nhận hoặc ACK theo yêu cầu ứng dụng. |
| Retransmission TCP luôn là nguyên nhân p99 cao. | Queue, server, database, scheduler và các yếu tố khác cũng có thể làm tail latency tăng. |

## 15. Ghi nhớ

- Mean là trung bình số học và có thể che khuất phần đuôi chậm.
- p50 là trung vị; p95 và p99 mô tả các ngưỡng ở phần đuôi của phân phối độ trễ.
- Percentile không phải giá trị tối đa; luôn xem số mẫu, timeout, tỷ lệ lỗi và max.
- Variance và standard deviation mô tả độ phân tán; jitter mô tả biến động độ trễ hoặc thời gian đến theo định nghĩa cụ thể.
- Đo one-way delay cần đồng bộ đồng hồ; RTT và thời gian đầu cuối có thể đo bằng đồng hồ monotonic ở một máy.
- TCP retransmission, RTT, congestion control, receive window và head-of-line blocking có thể làm tail latency tăng.
- Với UDP, báo cáo latency cùng loss, jitter, reorder và timeout; không bỏ qua datagram mất.
- Không lấy trung bình các p95/p99 riêng lẻ để tạo percentile tổng; hãy hợp nhất dữ liệu mẫu hoặc histogram.
- So sánh TCP/UDP phải cùng định nghĩa request hoàn tất và cùng điều kiện đo, bao gồm ACK/retry nếu có.
- Dùng ping, iperf3, Wireshark, tcpdump, `ss -ti`, log và trace như các nguồn bằng chứng bổ sung.

Đo mean, p95, p99 và độ biến thiên cùng nhau giúp nhìn thấy cả tốc độ điển hình lẫn những request nằm ở phần đuôi chậm. Khi xác định rõ ranh giới đo, giữ lại lỗi/timeout và đối chiếu metric với packet capture cùng trace ứng dụng, ta có thể tìm nguyên nhân hiệu năng TCP/UDP thay vì chỉ thấy một con số trung bình.
