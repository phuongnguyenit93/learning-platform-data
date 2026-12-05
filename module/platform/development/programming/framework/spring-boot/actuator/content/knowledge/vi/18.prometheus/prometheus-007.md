# Tính tốc độ yêu cầu và tỷ lệ lỗi từ counter theo cửa sổ thời gian

Một counter tăng từ `10.000` lên `11.200` chỉ cho biết đã có thêm các sự kiện được ghi nhận giữa hai thời điểm. Để đánh giá ứng dụng đang phục vụ bao nhiêu request mỗi giây hoặc bao nhiêu phần trăm request bị lỗi trong năm phút gần nhất, cần tính tốc độ tăng theo một cửa sổ thời gian.

Trong Spring Boot Actuator, timer HTTP thường xuất thành phần `http_server_requests_seconds_count` qua registry Prometheus. Dù thuộc một timer, thành phần count này có ngữ nghĩa counter: đếm số request được ghi nhận và tăng tích lũy trong vòng đời instance. Nó là nguồn phù hợp để tính lưu lượng và tỷ lệ lỗi khi các nhãn cần thiết được xuất đầy đủ.

Bài học dùng tên và nhãn phổ biến để minh họa. Khi áp dụng, luôn đối chiếu output thật của `/actuator/prometheus`, vì cấu hình instrumentation và quy ước quan sát có thể thay đổi tên hoặc bộ nhãn.

## 1. Chọn đúng đại lượng trước khi viết truy vấn

Một số dòng minh họa:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 12000
http_server_requests_seconds_count{method="GET",status="500",uri="/orders"} 30
```

Mỗi bộ nhãn xác định một series riêng. Prometheus còn có thể bổ sung nhãn target như `job` và `instance` khi scrape.

Phân biệt các câu hỏi:

| Câu hỏi | Đại lượng cần tính |
|---|---|
| Ứng dụng đã xử lý bao nhiêu request từ lúc meter được tạo? | Giá trị count tích lũy theo phạm vi đã chọn |
| Trong thời gian gần đây có bao nhiêu request mỗi giây? | `rate` của count |
| Trong năm phút có khoảng bao nhiêu request? | `increase` của count |
| Gần đây có bao nhiêu lỗi mỗi giây? | `rate` của count sau khi lọc lỗi |
| Bao nhiêu phần trăm request là lỗi? | Tốc độ lỗi chia tốc độ tổng |

Không dùng `_sum` của timer làm số request: `_sum` là tổng thời lượng. Không lấy `_count` hiện tại chia cho uptime để thay thế tốc độ gần đây; cách đó chỉ cho một trung bình dài hạn và che khuất biến động mới.

Timer HTTP thường ghi nhận request khi hoạt động được quan sát hoàn tất. Do đó RPS suy ra từ count chủ yếu phản ánh tốc độ hoàn tất các request được ghi nhận, không nhất thiết là số request vừa tới socket và cũng không phải số request đang xử lý.

## 2. Counter là tích lũy và có thể reset

Trong một instance, counter thường chỉ tăng, nhưng khi tiến trình khởi động lại, giá trị có thể trở về gần `0`:

| Thời điểm | Count của một instance |
|---|---:|
| 10:00:00 | 1.000 |
| 10:00:15 | 1.300 |
| 10:00:30 | 10 sau khi restart |
| 10:00:45 | 310 |

Trừ thủ công hai điểm quanh restart cho ra một số âm lớn, dù ứng dụng không xử lý số request âm.

Prometheus `rate` và `increase` xử lý các lần giảm được nhận diện là reset theo từng series. Tuy nhiên, chúng không khôi phục mọi sự kiện mà hệ thống chưa kịp scrape. Nếu nhiều lần restart xảy ra giữa hai lần thu thập, dữ liệu bị mất không thể được tái tạo chỉ từ counter đã quan sát.

Vì vậy các hàm này phù hợp để giám sát và phân tích vận hành, nhưng không thay thế một sổ giao dịch chính xác dùng cho đối soát hoặc thanh toán.

## 3. Tính tốc độ request bằng rate

Ví dụ cho toàn bộ target thuộc job `checkout-service`:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

`rate(...[5m])` ước lượng tốc độ tăng trung bình mỗi giây trong cửa sổ năm phút. `sum` cộng tốc độ của các series thuộc phạm vi cần xem.

Đơn vị kết quả là request/giây, thường gọi là RPS. Nếu kết quả là `25`, ứng dụng hoàn tất trung bình khoảng `25` request được ghi nhận mỗi giây trong cửa sổ đó.

Ví dụ trực quan, khi count tăng đều `300` sau mỗi `15 s`, tốc độ là:

```text
300 request / 15 s = 20 request/s
```

Để hiển thị request/phút theo tốc độ:

```promql
60 * sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Đây là tốc độ quy đổi theo phút từ cửa sổ năm phút. Nó khác với số request ước lượng đã xảy ra trong một phút gần nhất.

## 4. Muốn số request trong cửa sổ, dùng increase

Ví dụ số request ước lượng trong năm phút:

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

`increase` dựa trên mức tăng có xử lý reset và ngoại suy theo cửa sổ. Vì vậy kết quả có thể là số thập phân dù từng request là một sự kiện nguyên.

Không vội làm tròn rồi dùng kết quả như một phép kiểm đếm tuyệt đối. Việc scrape rời rạc, vị trí mẫu ở biên cửa sổ và các lần gián đoạn ảnh hưởng đến ước lượng.

| Hàm | Ý nghĩa thường dùng | Lưu ý |
|---|---|---|
| `rate(counter[5m])` | Tốc độ trung bình mỗi giây | Phù hợp dashboard và nhiều loại alert |
| `increase(counter[5m])` | Mức tăng ước lượng trong cửa sổ | Có thể cho số thập phân |
| `irate(counter[5m])` | Tốc độ từ hai mẫu gần nhất trong phạm vi | Nhạy với dao động, không đại diện trung bình cả năm phút |

Không dùng `rate` cho gauge chỉ vì muốn “làm mượt”. Các hàm dành cho counter có giả định về reset; sử dụng chúng trên đại lượng tăng giảm tự nhiên có thể dẫn đến ý nghĩa sai.

## 5. Luôn tính rate trước khi tổng hợp counter

Cách đúng cho tổng RPS:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Mỗi series có thể reset độc lập. Tính rate trên từng series giúp nhận diện reset trước khi cộng.

Nếu cộng các counter thô của nhiều instance trước rồi mới tính tốc độ, một instance reset có thể bị mức tăng của instance khác che lấp. Tổng cộng vẫn tăng nên hàm xử lý counter không còn nhìn thấy reset riêng lẻ đó.

Cũng không thể viết trực tiếp `rate(sum(metric)[5m])` như thể `[5m]` là range selector cho một biểu thức bất kỳ. Subquery có cú pháp riêng, nhưng dù tạo được truy vấn thì tổng hợp counter trước khi xử lý reset vẫn là sai thứ tự cho mục đích này.

Thứ tự cần nhớ:

```text
Chọn series → rate từng counter → cộng theo phạm vi cần xem
```

## 6. Định nghĩa lỗi phải rõ ràng

Trong ví dụ, coi phản hồi HTTP `5xx` là lỗi máy chủ:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service",
    status=~"5[0-9][0-9]"
  }[5m])
)
```

Kết quả là lỗi/giây, chưa phải tỷ lệ lỗi.

Định nghĩa này không tự bao gồm:

- Request bị từ chối trước khi tới ứng dụng.
- Lỗi mạng giữa client và gateway.
- Một timeout chỉ được ghi nhận ở phía client.
- HTTP `200` nhưng có lỗi nghiệp vụ trong nội dung phản hồi.
- `4xx` mà tổ chức có thể xem là lỗi hoặc hành vi hợp lệ tùy tình huống.

Nếu SLO đo trải nghiệm người dùng đầu cuối, metrics ở server ứng dụng có thể chưa đủ. Cần chọn điểm đo như gateway, client hoặc kiểm tra tổng hợp phù hợp với phạm vi SLO.

Kiểm tra các giá trị nhãn thực tế cho exception, status và outcome. Không giả định mọi lỗi đều có một nhãn `error="true"` nếu instrumentation chưa cung cấp nhãn đó.

## 7. Tính tỷ lệ lỗi bằng tỷ số hai tốc độ

Công thức:

```text
Tỷ lệ lỗi = tốc độ request lỗi / tốc độ tất cả request
```

Truy vấn cho từng job:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service",
    status=~"5[0-9][0-9]"
  }[5m])
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Kết quả là tỷ lệ từ `0` đến `1` khi dữ liệu và phạm vi nhất quán. Nhân `100` để hiển thị phần trăm:

```promql
100 * (
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  /
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  )
)
```

Ví dụ trong một cửa sổ có tốc độ tổng `20 request/s` và tốc độ lỗi `0.4 lỗi/s`:

```text
0.4 / 20 = 0.02 = 2%
```

Khi đặt ngưỡng, giữ nhất quán đơn vị: so sánh tỷ lệ với `0.02`, hoặc so sánh giá trị đã nhân `100` với `2`. Nhầm hai cách có thể tạo alert lệch một trăm lần.

## 8. Tử số và mẫu số phải cùng phạm vi

Hai phía phải dùng:

- Cùng cửa sổ thời gian.
- Cùng dịch vụ, môi trường và nhóm target.
- Cùng tập request đủ điều kiện.
- Cùng chiều tổng hợp, ngoại trừ điều kiện phân loại lỗi ở tử số.

Ví dụ muốn tỷ lệ lỗi theo route và phương thức:

```promql
sum by (job, uri, method) (
  rate(http_server_requests_seconds_count{
    job="checkout-service", status=~"5[0-9][0-9]"
  }[5m])
)
/
sum by (job, uri, method) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Nếu chỉ muốn request nghiệp vụ, thêm cùng điều kiện loại trừ health check hoặc endpoint quản trị ở cả hai phía. Ví dụ regex theo `uri` phải phù hợp với giá trị route thực tế của instrumentation, không chỉ với URL mà người dùng nhìn thấy.

Không dùng nhãn URI chứa mã đơn hàng tùy ý để phân tích từng request. Ưu tiên route đã chuẩn hóa như `/orders/{id}` để giữ cardinality hữu hạn.

Nếu numerator nhóm theo `status` còn denominator không có `status`, phép chia có thể không ghép được các vector như dự định. Với tỷ lệ lỗi toàn nhóm, thường cần tổng hợp bỏ `status` ở cả hai phía và giữ cùng các nhãn phân nhóm.

## 9. Không lấy trung bình tỷ lệ lỗi của các instance

Giả sử trong một khoảng thời gian:

| Instance | Tổng request | Request lỗi | Tỷ lệ lỗi |
|---|---:|---:|---:|
| A | 1.000 | 10 | 1% |
| B | 100 | 10 | 10% |

Tỷ lệ lỗi toàn cụm:

```text
(10 + 10) / (1.000 + 100)
= 20 / 1.100
≈ 1.82%
```

Trung bình đơn giản `(1% + 10%) / 2 = 5.5%` là sai vì lượng request của hai instance khác nhau.

Cộng tốc độ lỗi trước, cộng tốc độ tổng trước, rồi chia sẽ giữ trọng số lưu lượng. Chỉ tính tỷ lệ riêng từng instance khi mục tiêu là phát hiện instance bất thường; đó là một góc nhìn khác với tỷ lệ chung của dịch vụ.

## 10. Phân biệt không có lỗi, thiếu series và không có lưu lượng

Có ba trạng thái cần tách biệt:

1. Có request, có series lỗi và tốc độ lỗi bằng `0`.
2. Có request nhưng series `5xx` chưa từng được tạo, nên tử số có thể không có phần tử.
3. Không có request hoặc không có đủ mẫu scrape, nên tỷ lệ không xác định hoặc thiếu dữ liệu.

Trong trạng thái thứ hai, phép chia thông thường có thể không trả một series thay vì trả `0%`. Nếu dashboard cần hiển thị zero cho nhóm đang có dữ liệu tổng nhưng chưa có series lỗi, có thể tạo zero dựa trên chính các nhóm của mẫu số:

```promql
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_server_requests_seconds_count{
        job="checkout-service"
      }[5m])
    )
  )
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Phần `0 * ...` tạo zero với đúng các nhãn job đang có dữ liệu mẫu số. Khi nhóm theo `job, uri, method`, phải đổi cả phần nhóm lẫn điều kiện ghép cho phù hợp.

Cách này không biến một target mất scrape thành khỏe mạnh. Nếu không có dữ liệu tổng, nó không tự tạo ra một tỷ lệ tốt cho target đó. Nếu lưu lượng bằng `0`, phép chia `0/0` vẫn không có ý nghĩa tỷ lệ lỗi.

Không nên dùng một hằng số `vector(0)` rồi cho rằng nó thay thế đúng mọi nhóm nhãn. Cũng không nên tăng mẫu số bằng một số tùy ý chỉ để tránh chia cho zero, vì điều đó làm thay đổi tỷ lệ, đặc biệt ở lưu lượng thấp.

## 11. Chọn cửa sổ thời gian theo mục đích

Với scrape interval `15 s`, cửa sổ `5m` có khoảng hai mươi mẫu khi thu thập ổn định. Một cửa sổ chỉ dài bằng scrape interval có thể không chứa đủ mẫu để tính rate.

| Cửa sổ minh họa | Ưu điểm | Hạn chế |
|---|---|---|
| `1m` | Phản ứng nhanh với thay đổi | Dao động mạnh hơn, nhạy với thiếu mẫu và tải thấp |
| `5m` | Cân bằng phản ứng và ổn định trong nhiều dashboard | Có thể làm dịu một đợt lỗi rất ngắn |
| `30m` | Dễ thấy xu hướng và tỷ lệ trên nhiều request hơn | Phản ứng chậm, che bớt sự cố mới xảy ra |

Các giá trị trên là lựa chọn minh họa, không phải chuẩn cố định cho mọi dịch vụ. Cần xét scrape interval, tốc độ request và mục tiêu phát hiện sự cố.

`rate(...[5m])` là cửa sổ trượt tại mỗi thời điểm đánh giá, không phải các khối năm phút rời nhau. Hai điểm gần nhau trên biểu đồ có thể chia sẻ phần lớn các mẫu đầu vào.

Nếu dashboard chọn cửa sổ động, phải kiểm tra giá trị nhỏ nhất của cửa sổ có đủ mẫu scrape. Không đổi cửa sổ tử số và mẫu số độc lập khi vẫn muốn tính cùng một tỷ lệ lỗi.

`irate` dùng hai mẫu gần nhất nên hữu ích khi cần nhìn dao động tức thời của counter có lưu lượng cao. Với cảnh báo tỷ lệ lỗi, tốc độ quá nhạy có thể làm điều kiện bật/tắt liên tục; lựa chọn `rate` và cửa sổ ổn định thường dễ diễn giải hơn.

## 12. Lưu lượng thấp cần ngưỡng đủ dữ liệu

Một lỗi trong một request cho tỷ lệ `100%`. Một lỗi trong một triệu request cho tỷ lệ rất nhỏ. Phần trăm không diễn tả đầy đủ quy mô ảnh hưởng khi đứng một mình.

Nên xem song song:

- Tổng request/s.
- Lỗi/s hoặc số lỗi ước lượng trong cửa sổ.
- Tỷ lệ lỗi.
- Trạng thái scrape và số target.

Nếu alert tỷ lệ được thiết kế cho dịch vụ có lưu lượng đủ lớn, thêm điều kiện tổng lưu lượng tối thiểu. Với dịch vụ tải thấp, có thể cần cửa sổ dài hơn, ngưỡng số lỗi hoặc một phép kiểm tra tổng hợp thay vì chỉ dùng tỷ lệ ngắn hạn.

Ví dụ alert minh họa: lỗi `5xx` vượt `2%`, tổng lưu lượng tối thiểu `1 request/s`, điều kiện duy trì qua các lần đánh giá trong `10m`:

```yaml
groups:
  - name: checkout-http
    rules:
      - alert: CheckoutHttpErrorRatioHigh
        expr: |
          (
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service", status=~"5[0-9][0-9]"
              }[5m])
            )
            /
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service"
              }[5m])
            )
            > 0.02
          )
          and on (job)
          (
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service"
              }[5m])
            ) >= 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout vượt ngưỡng"
```

`for: 10m` không đổi cửa sổ `rate` thành mười phút. Nó yêu cầu điều kiện trên cửa sổ trượt năm phút tiếp tục đúng qua các lần đánh giá trong khoảng chờ tương ứng.

Ngưỡng `1 request/s`, `2%` và `10m` chỉ để minh họa cấu trúc. Chọn ngưỡng từ SLO, mức ảnh hưởng, lưu lượng và thời gian phản ứng của dịch vụ.

## 13. Theo dõi riêng chất lượng thu thập

Không có điểm trên biểu đồ tỷ lệ lỗi có thể do target không được scrape, không đủ mẫu, chưa có series hoặc không có lưu lượng. Nó không tự chứng minh tỷ lệ lỗi bằng zero.

Kiểm tra:

```promql
up{job="checkout-service"}
```

`up = 1` cho biết lần scrape tương ứng thành công, không chứng minh mọi chức năng nghiệp vụ khỏe mạnh. `up = 0` cho thấy scrape thất bại với target vẫn đang được theo dõi.

Nếu target biến mất khỏi service discovery, nó có thể không còn xuất hiện như một series `up = 0`. Phát hiện thiếu toàn bộ job hoặc thiếu một instance dự kiến cần chính sách riêng dựa trên số target kỳ vọng, service discovery và inventory triển khai.

Trước khi chẩn đoán truy vấn, cũng xác nhận Prometheus đang scrape `/actuator/prometheus`, không phải JSON của `/actuator/metrics`. Kiểm tra quyền truy cập endpoint, DNS, cổng và TLS từ vị trí mạng của Prometheus.

## 14. Những lỗi truy vấn thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng counter thô làm RPS | Biểu đồ chỉ tăng theo vòng đời instance | Dùng `rate` theo cửa sổ |
| Dùng `_sum` làm số request | Nhầm tổng thời gian thành số sự kiện | Dùng `_count` |
| Tổng hợp counter trước rồi tính rate | Reset riêng của instance có thể bị che | Tính rate từng series trước khi sum |
| Trung bình tỷ lệ lỗi từng instance | Sai trọng số lưu lượng | Tổng tốc độ lỗi chia tổng tốc độ request |
| Tử số `1m`, mẫu số `5m` | Tỷ lệ không còn cùng phạm vi thời gian | Dùng cùng cửa sổ |
| Lọc endpoint quản trị chỉ ở một phía | Tỷ lệ có tử số/mẫu số không nhất quán | Dùng cùng điều kiện request đủ tiêu chuẩn |
| Coi series lỗi chưa tồn tại là scrape hỏng | Chẩn đoán nhầm trạng thái | Đối chiếu dữ liệu tổng và `up` |
| Biến mọi thiếu dữ liệu thành `0%` | Che mất sự cố thu thập | Tách trạng thái no data và scrape failure |
| Ngưỡng `2` cho tỷ lệ chưa nhân `100` | Alert sai đơn vị | Dùng `0.02` hoặc nhân `100` nhất quán |
| Dùng tỷ lệ server để khẳng định trải nghiệm toàn bộ client | Bỏ sót lỗi trước ứng dụng hoặc trên mạng | Chọn điểm đo phù hợp với SLO |

## 15. Bài thực hành

Dùng một ứng dụng Spring Boot đã xuất HTTP metrics qua Prometheus:

1. Xác nhận tên count và các nhãn `status`, `method`, `uri` thực tế.
2. Tạo một luồng request thành công đều đặn và ghi nhận RPS qua cửa sổ `1m`, `5m`.
3. Tạo một phần request trả `5xx` trong môi trường thử nghiệm có kiểm soát.
4. Tính lỗi/s, tổng request/s và tỷ lệ lỗi từ cùng một cửa sổ.
5. So sánh tỷ lệ toàn dịch vụ với tỷ lệ theo route.
6. Dừng phát sinh request và quan sát cách biểu đồ xử lý mẫu số bằng zero.
7. Khởi động lại một instance, đối chiếu counter thô với truy vấn rate.
8. Kiểm tra một route chưa từng có lỗi để thấy sự khác biệt giữa series lỗi vắng mặt và một series có giá trị zero.
9. Đánh giá ngưỡng alert khi lưu lượng cao và khi chỉ có một vài request.

Ghi lại phạm vi target, bộ lọc, cửa sổ, đơn vị, định nghĩa lỗi và chính sách no data. Khi kiểm thử, tránh dùng dịch vụ hoặc tài khoản vận hành thật để cố tình tạo lỗi ngoài kế hoạch.

## 16. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Chọn đúng counter đếm request và hiểu thời điểm sự kiện được ghi nhận.
- Dùng `rate` cho RPS và `increase` cho mức tăng ước lượng trong cửa sổ.
- Tính rate trước khi tổng hợp và giải thích ảnh hưởng của reset.
- Tính tỷ lệ lỗi có trọng số với tử số/mẫu số cùng phạm vi.
- Phân biệt tỷ lệ, phần trăm, lỗi/s và tổng số lỗi.
- Chọn cửa sổ phù hợp, xử lý lưu lượng thấp và thiếu series có chủ đích.
- Theo dõi riêng chất lượng scrape để không nhầm mất dữ liệu với không có lỗi.

Một biểu đồ tỷ lệ lỗi có ý nghĩa cần đi cùng định nghĩa lỗi, cửa sổ thời gian và tổng lưu lượng. Khi ba yếu tố này rõ ràng, counter tích lũy trở thành tín hiệu hữu ích để phát hiện thay đổi và đánh giá ảnh hưởng của sự cố.