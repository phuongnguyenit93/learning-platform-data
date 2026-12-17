# Đánh giá khi nào streaming tạo đủ giá trị so với batch

Một dashboard cập nhật mỗi giây không tự tạo giá trị nếu người dùng chỉ quyết định vào sáng hôm sau. Ngược lại, một bảng dữ liệu rất nhỏ vẫn có thể cần cập nhật nhanh nếu sau vài phút cơ hội hành động đã mất. Quy mô dữ liệu và tốc độ xử lý không phải hai tiêu chí duy nhất để chọn streaming.

Câu hỏi kỹ thuật cần nối với câu hỏi sản phẩm: **kết quả sớm hơn sẽ thay đổi hành động nào, trong thời hạn nào và với mức cải thiện nào?** Sau đó mới đánh giá pipeline nào đạt thời hạn ấy với độ đúng và chi phí vận hành phù hợp.

Bài học hướng dẫn so sánh streaming, batch và các phương án trung gian trong thiết kế kho dữ liệu/lakehouse. Các con số kinh tế trong ví dụ đều là giả định học tập, không phải giá dịch vụ hay kết quả benchmark thực tế.

Sau bài học, bạn có thể:

- Chuyển yêu cầu “real-time” thành SLO đo được.
- Đánh giá độ trễ từ sự kiện tới hành động, không chỉ thời gian engine xử lý.
- So streaming với một phương án batch đã được tối ưu hợp lý.
- Định lượng lợi ích tăng thêm và chi phí toàn vòng đời.
- Phân biệt kết quả nhanh tạm thời với dữ liệu đã đủ để hành động.
- Thiết kế PoC kiểm tra cả tính đúng, giá trị sử dụng và khả năng vận hành.

## 1. Batch và streaming không phải hai nhãn cho toàn hệ thống

Batch thường xử lý một phạm vi đầu vào hữu hạn: tập file đã chốt, snapshot hoặc khoảng dữ liệu được xác định. Streaming xử lý dữ liệu tiếp tục tới và duy trì kết quả theo thời gian.

Một hệ thống có thể kết hợp:

```text
CDC / event ingestion liên tục
    → vùng raw có thể replay
    → mô hình phân tích cập nhật mỗi 5 phút
    → báo cáo đối soát cuối ngày
```

Ở đây ingestion là streaming, nhưng không phải mọi model hoặc báo cáo đều phải streaming.

Cũng có thể nhận file theo sự kiện rồi chạy một job hữu hạn cho từng file. Tần suất cao không tự biến mọi bước thành một thuật toán stateful trên stream vô hạn.

Apache Beam phân biệt tập dữ liệu hữu hạn và không hữu hạn trong mô hình xử lý. Phân biệt đó liên quan cách xác định phạm vi hoàn tất, không phải một ngưỡng dung lượng mà vượt qua thì bắt buộc dùng streaming. [Apache Beam: Size and boundedness](https://beam.apache.org/documentation/programming-guide/)

### Micro-batch là một phương án cần xét

Một engine streaming có thể thực thi thành các micro-batch. Ví dụ Structured Streaming của Spark mặc định dùng mô hình này. Vì vậy, “streaming” không nhất thiết có nghĩa mỗi event đều đi qua một hàm xử lý độc lập ngay khi tới. [Spark Structured Streaming: Overview](https://spark.apache.org/docs/latest/streaming/index.html)

Khi ra quyết định, mô tả cụ thể:

- Bao lâu phát hiện dữ liệu mới.
- Đầu vào của một lần xử lý được chốt thế nào.
- Có state duy trì giữa các lần chạy không.
- Bao lâu kết quả được commit và nhìn thấy.
- Phục hồi, replay và xử lý dữ liệu muộn ra sao.

Các thuộc tính này có ích hơn việc chỉ gắn nhãn “batch” hay “real-time”.

## 2. Bắt đầu từ hành động cần hỗ trợ

Một yêu cầu tốt phải có người hoặc hệ thống sử dụng kết quả.

| Câu hỏi | Ví dụ câu trả lời có thể kiểm tra |
|---|---|
| Sự kiện nào tạo cơ hội? | Một thay đổi tồn kho hoặc dấu hiệu máy hoạt động bất thường |
| Ai sẽ hành động? | Dịch vụ điều phối, nhân viên trực hoặc quy trình nghiệp vụ |
| Hành động cụ thể? | Chuyển tuyến, tạo tác vụ kiểm tra hoặc điều chỉnh mức hiển thị |
| Sau bao lâu giá trị giảm? | Phải thực hiện trong 3 phút kể từ thời điểm đã xác định |
| Kết quả cần độ đúng nào? | Không được bỏ delete, không kích hoạt hai lần khi replay |
| Có chấp nhận sửa kết quả sau không? | Cảnh báo có thể cập nhật nhưng một số hành động cần xác nhận |
| Đo giá trị bằng gì? | Tỷ lệ hành động kịp, kết quả nghiệp vụ và chi phí tác dụng sai |

“Muốn dữ liệu mới hơn” chưa xác định được mức trễ cần thiết. Nếu không có hành động thay đổi theo độ mới, trước hết cần làm rõ nhu cầu quan sát hoặc trải nghiệm của người đọc.

### Mỗi use case có một đường giá trị theo thời gian

Có thể hình dung ba dạng:

1. **Thời hạn cứng:** Sau một deadline, hành động gần như không còn tác dụng.
2. **Giảm dần:** Mỗi phút chậm làm giảm một phần giá trị.
3. **Theo lịch quyết định:** Dữ liệu cần sẵn sàng trước một mốc, sớm hơn nhiều không tạo thêm lợi ích đáng kể.

Một chỉ số cung cấp cho cuộc họp lúc 09:00 có thể chỉ cần hoàn tất trước 08:45. Một sự kiện phải điều phối trong ba phút có đường giá trị khác hẳn.

Không lấy thời hạn của một use case áp cho toàn bộ platform. Có thể cần một nhánh nhanh nhỏ, còn phần phân tích tổng thể vẫn batch.

## 3. Phân rã độ trễ từ sự kiện tới hành động

Một mô hình hữu ích:

```text
L_total
    = L_source_available
    + L_ingest_or_schedule_wait
    + L_processing
    + L_validation_and_publication
    + L_serving_and_refresh
    + L_decision_and_action
```

Các phần phải tránh tính trùng nếu thực tế chồng lấn; mô hình cộng dùng khi chúng là các đoạn tuần tự của cùng lần xử lý.

| Thành phần | Ví dụ độ trễ |
|---|---|
| Nguồn khả dụng | Ứng dụng ghi trễ, export theo giờ, thiết bị mất kết nối |
| Chờ thu thập/lịch | Polling, trigger, hàng đợi hoặc batch interval |
| Xử lý | Parse, join, aggregation, model inference |
| Kiểm tra/công bố | Quality gate, commit file/table, barrier |
| Serving | Cache, refresh API/dashboard, replication đọc |
| Hành động | Người xem, hệ tự động nhận quyết định và thực hiện |

Giảm engine processing từ 30 giây xuống 2 giây không giúp vượt deadline 3 phút nếu dữ liệu nguồn chỉ được cung cấp sau 10 phút.

Nếu dashboard cache 15 phút, việc cập nhật bảng mỗi giây chưa chắc làm người xem có thông tin sớm hơn. Nếu nhân viên chỉ xử lý cảnh báo mỗi giờ, cần xem thay đổi workflow có tạo giá trị nhiều hơn đổi engine không.

### Không cộng p95 từng tầng để khẳng định p95 toàn chuỗi

Tổng độ trễ của từng sự kiện có thể đo từ các mốc của chính sự kiện đó. Nhưng p95 của tổng không mặc nhiên bằng tổng p95 của các tầng, vì các phân phối và tương quan khác nhau.

Có thể phân bổ ngân sách độ trễ theo tầng để thiết kế, sau đó đo p50/p95/p99 end-to-end bằng identity và timestamp có ý nghĩa. Ghi rõ event time, source commit time và thời gian ingest nếu chúng khác nhau.

Độ trễ âm hoặc bất thường có thể do lệch đồng hồ, timestamp sai hoặc dữ liệu đến không theo thứ tự. Không tự cắt về 0 rồi coi phép đo đã sạch.

## 4. Chuyển “real-time” thành SLO và điều kiện đúng dữ liệu

Một SLO cần nói rõ:

```text
Phạm vi: loại event, nguồn, sản phẩm dữ liệu
Điểm bắt đầu: sự kiện đã xảy ra/được commit/đã khả dụng ở nguồn
Điểm kết thúc: kết quả đã công bố/đã đọc được/hành động đã hoàn tất
Phân vị và thời gian đánh giá: p95, p99, cửa sổ đo
Mức độ đầy đủ: accepted input, late data, delete, schema
Điều kiện lỗi: restart, sink chậm, nguồn gián đoạn và replay
```

Ví dụ giả định:

> Với các event hợp lệ trong phạm vi, ít nhất 95% hành động phải hoàn tất trong 180 giây kể từ sự kiện được hệ nguồn ghi nhận. Kết quả không được cộng lặp khi replay và các lỗi dữ liệu phải được báo riêng.

SLO này khác “consumer lag dưới 1 giây”. Broker lag có thể thấp trong khi sink chưa commit hoặc hành động chưa được thực hiện.

### Độ mới, độ đầy đủ và độ chính xác

Ba thuộc tính cần được đánh giá riêng:

- **Độ mới:** Kết quả phản ánh input gần hiện tại tới đâu.
- **Độ đầy đủ:** Đã có đủ các input cần thiết cho phạm vi chưa.
- **Độ chính xác:** Biến đổi và ý nghĩa dữ liệu có đúng không.

Một kết quả stream rất mới nhưng thiếu nhánh input chậm có thể chưa đủ để ra quyết định. Một batch hoàn chỉnh nhưng quá trễ cũng có thể không còn giá trị cho một hành động gấp.

Cần xác định mức nào được phép hành động với dữ liệu tạm thời và mức nào phải chờ xác nhận.

## 5. Cải thiện phương án batch trước khi so sánh

Đối thủ của streaming không nhất thiết là job full scan chạy mỗi đêm. Những phương án cần cân nhắc gồm:

- Tăng tần suất một job incremental.
- Chạy theo sự kiện file/table sẵn sàng.
- Dùng CDC để giảm độ trễ ingestion nhưng giữ transformation theo batch ngắn.
- Tối ưu truy vấn, phân vùng hoặc model đang chiếm thời gian.
- Thay refresh cache/dashboard hoặc tự động hóa bước hành động.
- Tách một nhánh dữ liệu gấp khỏi pipeline phân tích đầy đủ.

Một job 5 phút chỉ quét phần mới có thể đáp ứng use case mà không cần duy trì state dài hạn. Ngược lại, ép một lịch batch rất ngắn khi job dài hơn interval có thể tạo chồng lấn, queue hoặc lịch chạy không đạt.

Đánh giá trên tải thật, không suy rằng cứ đặt schedule “mỗi phút” là dữ liệu chắc chắn mới trong một phút.

So một pipeline streaming đã tối ưu với batch cố tình full scan và cấu hình yếu sẽ không trả lời được liệu streaming có tạo đủ giá trị tăng thêm so với phương án khả thi tốt nhất.

## 6. Ví dụ định lượng: thời hạn hành động ba phút

Tình huống học tập giả định có 1.000 cơ hội hành động mỗi ngày. Mỗi cơ hội được xử lý đúng trước deadline 180 giây tạo 5 đơn vị lợi ích; quá deadline không tạo lợi ích trong mô hình này.

Ba phương án:

| Phương án | Chu kỳ chờ xử lý | Nguồn khả dụng sau | Xử lý | Các bước còn lại tới hành động |
|---|---:|---:|---:|---:|
| B5: batch 5 phút | 300 giây | 20 giây | 30 giây | 40 giây |
| B1: batch ngắn 1 phút | 60 giây | 20 giây | 30 giây | 40 giây |
| S: xử lý từng đợt/sự kiện không có chờ lịch trong mô hình | 0 giây | 20 giây | 2 giây | 40 giây |

Giả định để tính:

- Event phân bố đều so với chu kỳ, nên thời gian chờ batch phân bố đều từ 0 tới interval.
- Các phần thời gian còn lại cố định như bảng.
- Job không queue, không chồng lấn và đủ capacity.
- Nguồn dữ liệu đúng, hành động đúng, được thực hiện đầy đủ.
- Chưa có lỗi, dữ liệu muộn, false action hoặc khác biệt chất lượng.
- Mọi con số là giả định minh họa, cần đo lại trong PoC thực.

Phần cố định của B5/B1 là `20+30+40=90` giây. Phần cố định của S là `20+2+40=62` giây.

Nếu `W` là thời gian chờ theo lịch:

```text
L_B5 = 90 + W, với W đều trên [0,300)
L_B1 = 90 + W, với W đều trên [0,60)
L_S  = 62
```

Các kết quả:

| Phương án | p95 theo mô hình | Tỷ lệ kịp deadline 180 giây |
|---|---:|---:|
| B5 | 90 + 0,95×300 = 375 giây | 30% |
| B1 | 90 + 0,95×60 = 147 giây | 100% |
| S | 62 giây | 100% |

Với B5, cần `W <= 90`, nên tỷ lệ kịp là `90/300=30%`. B1 có độ trễ tối đa tiệm cận 150 giây trong mô hình nên mọi cơ hội đều kịp 180 giây.

S nhanh hơn B1, nhưng chưa tăng số hành động đúng hạn trong bộ giả định này. Đây là lúc cần tính giá trị tăng thêm thay vì chỉ so latency thấp nhất.

## 7. Tính giá trị tăng thêm trên cùng thời hạn

Tiếp tục tình huống phần 6. Giả sử chi phí tăng thêm mỗi ngày so với B5 là:

- B1: 600 đơn vị chi phí/ngày.
- S: 1.500 đơn vị chi phí/ngày.

Đơn vị lợi ích và chi phí trong ví dụ được giả định quy đổi cùng thang để so sánh. Chúng không phải báo giá hạ tầng hay tỷ lệ sinh lời thực tế.

```text
Lợi ích ngày theo mô hình = số cơ hội × tỷ lệ kịp × giá trị mỗi cơ hội

Giá trị tăng thêm so B5
    = lợi ích phương án - lợi ích B5
      - chi phí tăng thêm so B5
```

| Phương án | Lợi ích/ngày | Chi phí tăng thêm/ngày | Giá trị tăng thêm ròng so B5 |
|---|---:|---:|---:|
| B5 | 1.000×0,3×5 = 1.500 | 0 | 0 |
| B1 | 1.000×1×5 = 5.000 | 600 | 2.900 |
| S | 1.000×1×5 = 5.000 | 1.500 | 2.000 |

Cả B1 và S có thể tạo thêm giá trị so với hệ cũ B5. Nhưng so **S với phương án khả thi B1**:

```text
Lợi ích tăng thêm = 0
Chi phí tăng thêm = 1.500 - 600 = 900
Giá trị ròng tăng thêm = -900 đơn vị/ngày
```

Trong mô hình này, B1 là lựa chọn tốt hơn. So streaming chỉ với hệ cũ có thể khiến ta bỏ qua một phương án trung gian mang giá trị cao hơn.

### Một mô hình tính ngắn bằng Python

Đoạn mã sau tính đúng các giả định phân bố đều và thời gian cố định, không mô phỏng queue hay độ trễ thực. Nó có thể dùng làm bài tự kiểm tra:

```python
from fractions import Fraction


def timely_share(deadline_s, fixed_s, interval_s):
    if interval_s < 0:
        raise ValueError("interval_s must be nonnegative")
    if interval_s == 0:
        return Fraction(int(fixed_s <= deadline_s), 1)
    return min(
        Fraction(1),
        max(Fraction(0), Fraction(deadline_s - fixed_s, interval_s)),
    )


options = [
    # name, fixed latency, scheduling interval, extra daily cost vs B5
    ("B5", 90, 300, 0),
    ("B1", 90, 60, 600),
    ("S", 62, 0, 1500),
]
deadline_s = 180
opportunities = 1000
value_per_timely_action = 5
baseline_benefit = (
    opportunities
    * timely_share(deadline_s, 90, 300)
    * value_per_timely_action
)

for name, fixed_s, interval_s, extra_cost in options:
    timely = timely_share(deadline_s, fixed_s, interval_s)
    p95_s = fixed_s + Fraction(95, 100) * interval_s
    benefit = opportunities * timely * value_per_timely_action
    incremental_net = benefit - baseline_benefit - extra_cost

    print(
        name,
        "timely=", float(timely),
        "p95_s=", float(p95_s),
        "incremental_net=", float(incremental_net),
    )
```

Không dùng output của mô hình này như số đo sản xuất. Nó giúp tách giả định và kiểm tra phép tính, sau đó chỉ ra cần thu dữ liệu thực ở đâu.

### Lợi ích có thể là thứ không nên quy đổi vội

Một số yêu cầu là điều kiện bắt buộc của sản phẩm hoặc một cam kết vận hành, chưa có cách quy đổi đáng tin cậy sang tiền. Khi đó có thể:

1. Loại các phương án không đáp ứng yêu cầu.
2. So chi phí và rủi ro giữa những phương án đủ điều kiện.
3. Ghi rõ phần lợi ích chưa định lượng được, không tự gán một con số đẹp.

Một lợi ích mới như mở ra tính năng chưa từng có không giống một khoản tiết kiệm đã đo. Cần thử xem người dùng có dùng và hành động có hiệu quả không.

## 8. Phân tích độ nhạy trước khi chốt quyết định

Một lựa chọn chỉ đúng dưới các giả định của nó. Đổi giả định quan trọng có thể đổi thứ tự ưu tiên.

### Deadline giảm còn 90 giây

Vẫn giữ các thời gian và chi phí phần 6–7:

- B5/B1 có phần cố định 90 giây và thời gian chờ không âm.
- Trong mô hình thời gian chờ liên tục phân bố đều, xác suất chờ đúng 0 là 0.
- Vì vậy, tỷ lệ kịp 90 giây của cả hai gần như bằng 0 trong mô hình.
- S vẫn có độ trễ 62 giây và kịp 100%.

So S với B1:

```text
Lợi ích tăng thêm = 1.000 × (1 - 0) × 5 = 5.000
Chi phí tăng thêm = 900
Giá trị ròng tăng thêm = 4.100 đơn vị/ngày
```

Kết luận giờ khác: S có thể tạo đủ giá trị hơn B1. Điều làm thay đổi quyết định là thời hạn sử dụng, không phải một niềm tin chung rằng streaming luôn tốt hoặc luôn đắt.

### Nguồn chỉ khả dụng sau 240 giây

Nếu deadline vẫn là 180 giây và event chỉ có thể được nguồn cung cấp sau 240 giây, không phương án downstream nào đạt deadline từ thời điểm sự kiện ban đầu.

Trong S, độ trễ tối thiểu theo các phần còn lại là `240+2+40=282` giây. Tăng worker hoặc giảm schedule không xử lý được giới hạn upstream.

Cần thay đường lấy dữ liệu/ghi nguồn, thay hợp đồng thời gian hoặc xác nhận use case không thể đạt với nguồn hiện có.

### Tần suất cơ hội và độ tin cậy của hành động

Lợi ích phụ thuộc không chỉ vào latency:

- Có bao nhiêu cơ hội thực sự cần phản ứng nhanh?
- Bao nhiêu kết quả được người/hệ thống sử dụng?
- Có bao nhiêu hành động đúng và hiệu quả?
- False action có gây công việc hoặc thiệt hại không?
- Hành động sớm hơn có làm một cơ hội khác bị mất không?

Nếu chỉ 10% cơ hội thực sự được xử lý, mô hình giả định hành động 100% sẽ phóng đại lợi ích. Nếu dữ liệu nhanh hơn nhưng kém đầy đủ tạo thêm cảnh báo sai, phải tính tác động đó.

Không cộng nhiều khoản lợi ích cùng mô tả một kết quả. Chẳng hạn giảm thời gian thủ công và tăng số tác vụ hoàn tất có thể chồng nhau nếu cùng xuất phát từ một nhóm giờ làm việc.

## 9. Khi nào streaming thường có cơ sở để đi tiếp?

Những tín hiệu đáng thử:

| Tín hiệu | Lý do cần xem xét streaming |
|---|---|
| Cơ hội hết nhanh hơn phương án batch tốt nhất đạt được | Giảm độ trễ có thể thay đổi hành động |
| Downstream hành động liên tục hoặc tự động | Kết quả mới có nơi sử dụng ngay |
| Cần duy trì state/quan hệ khi event tới | Thuật toán incremental có thể phù hợp |
| Cần phản ứng theo mỗi thay đổi quan trọng | Chờ gom lô làm bỏ lỡ giá trị |
| Sự kiện tới liên tục và nguồn đã sẵn sàng | Không bị giới hạn bởi export chậm phía trước |
| Có thể quan sát, replay và phục hồi | Đủ điều kiện vận hành sản phẩm nhanh một cách đáng tin |

Đây là tín hiệu, không phải kết luận tự động. Cần xác nhận sink, phục hồi, chất lượng và chi phí.

Các use case có thể gồm điều phối vận hành, cập nhật trạng thái phục vụ trực tuyến hoặc cảnh báo cần xử lý trong thời hạn ngắn. Từng use case phải có SLA và hành động cụ thể; không lấy một nhãn như “IoT” hoặc “thương mại điện tử” làm bằng chứng đủ.

Dữ liệu nhỏ nhưng gấp vẫn có thể cần streaming. Dữ liệu lớn nhưng chỉ cần quyết định theo ngày vẫn có thể phù hợp batch.

## 10. Khi nào batch hoặc batch ngắn thường đã đủ?

Những dấu hiệu cần ưu tiên một phương án đơn giản hơn để so:

- Người dùng có lịch quyết định rõ, không dùng cập nhật liên tục.
- Nguồn chỉ cung cấp dữ liệu theo kỳ hoặc event thường đến rất muộn.
- Phép tính cần một tập dữ liệu đã chốt và sửa nhiều trước khi dùng.
- Batch incremental đã đạt thời hạn có ích.
- Tải thưa, giá trị không yêu cầu phản hồi giữa các lần chạy.
- Nhóm chưa có khả năng vận hành state, replay và lỗi dài hạn theo yêu cầu.
- Một bottleneck nằm ở cache, ứng dụng hoặc người xử lý thay vì engine.

Batch không tự động miễn các vấn đề duplicate, schema, late data hoặc commit. Nó chỉ có thể cho một đơn vị đầu vào hữu hạn thuận tiện để kiểm tra và công bố theo phạm vi.

Nếu nguồn đến liên tục nhưng báo cáo chỉ cần mỗi giờ, vẫn có thể lưu raw liên tục để tránh phụ thuộc một lần trích xuất lớn, rồi tính sản phẩm theo giờ. Đây là lựa chọn từng tầng thay vì ép toàn hệ thống theo một chế độ.

### Tải thưa không tự loại streaming

Một ứng dụng có ít event nhưng mỗi event rất giá trị có thể xứng đáng dùng streaming. Đồng thời, một dịch vụ có khả năng giảm tài nguyên khi idle có mô hình chi phí khác một cụm tối thiểu luôn chạy.

Vì thế cần đo TCO của cấu hình dự kiến, không gán cho mọi công cụ cùng chi phí nhàn rỗi hoặc cùng độ trễ khởi động.

## 11. Kết quả nhanh có thể chưa phải kết quả đủ

Tổng hợp trên stream không hữu hạn cần quy tắc về window, watermark, trigger và dữ liệu muộn. Những quy tắc đó xác định khi nào phát kết quả và có thể sửa nó ra sao; chúng không làm mọi dữ liệu tự tới đúng giờ. [Google Dataflow: Streaming pipelines, watermarks and triggers](https://docs.cloud.google.com/dataflow/docs/concepts/streaming-pipelines)

Có thể chia sản phẩm thành:

| Loại output | Mục đích | Điều cần nói với consumer |
|---|---|---|
| Tạm thời/gần thời gian thực | Hỗ trợ hành động nhanh | Có thể thiếu/muộn, version và cách sửa |
| Đã đạt mức hoàn tất quy định | Quyết định cần phạm vi chắc chắn hơn | Ranh giới dữ liệu, quy tắc late event |
| Đối soát cuối kỳ | Kiểm tra, sửa và tổng hợp đầy đủ hơn | Mốc chốt và quan hệ với output trước |

Ví dụ một tỷ lệ vận hành có thể được cập nhật sớm, còn số liệu cuối ngày phải được đối soát. Không gọi hai sản phẩm khác nhau về độ đầy đủ là cùng một metric chỉ khác tốc độ.

### Giá trị của việc chờ

Chờ thêm có thể tăng độ đầy đủ của join, giảm cảnh báo sai hoặc cho phép kiểm tra chất lượng. Nếu hành động không thể đảo ngược, một kết quả nhanh nhưng thiếu dữ kiện có thể tạo chi phí lớn hơn lợi ích độ trễ.

Ngược lại, với một hành động có thể sửa, output tạm thời cùng correction protocol có thể phù hợp. Cần làm rõ consumer có xử lý update/retraction hay chỉ append mọi kết quả.

### Exactly once không thay thế đúng nghiệp vụ

Một event có thể chỉ tác động một lần nhưng công thức sai, timestamp sai hoặc dữ liệu tham chiếu lỗi thời. Một streaming engine có checkpoint không tự bảo đảm việc gọi API bên ngoài không lặp.

Nếu tăng độ mới dẫn tới hành động thường xuyên hơn, cần kiểm thử duplicate, ordering, version và khả năng hủy/sửa hành động. Đây là phần của giá trị thực tế của phương án, không chỉ kiểm tra hạ tầng.

## 12. Tính đủ chi phí toàn vòng đời

So sánh trên cùng thời hạn, phạm vi dữ liệu và mức chất lượng. TCO có thể gồm:

```text
Compute và tài nguyên tối thiểu
+ broker/queue, mạng và truyền dữ liệu
+ state store, checkpoint, journal và raw retention
+ tải tăng thêm lên hệ nguồn
+ sink, index, merge/compaction và serving
+ triển khai, giám sát và trực sự cố
+ schema migration, nâng cấp và kiểm thử
+ backfill, replay và đối soát
+ công phát triển/di chuyển được phân bổ trong kỳ đánh giá
```

Không trộn một chi phí triển khai một lần với lợi ích một ngày mà không quy đổi cùng kỳ. Cũng không bỏ công vận hành chỉ vì hạ tầng được tính theo request.

### Các chi phí khác nhau theo phương án

Streaming có thể giảm full scan lặp và cung cấp kết quả incrementally, nhưng có thể cần state và hoạt động liên tục. Batch có thể tận dụng chạy theo lịch hoặc dữ liệu đã chốt, nhưng cũng có thể tạo burst tài nguyên, quét lại hoặc backlog.

Đó là các khả năng cần đo, không phải quy luật rằng một chế độ luôn rẻ hơn chế độ kia.

Chi phí sink đặc biệt dễ bị bỏ qua. Nhiều file nhỏ, nhiều upsert hoặc refresh thường xuyên có thể làm chi phí đọc/ghi phía sau tăng, ngay cả khi engine stream rất nhanh.

### Chi phí sự cố và giới hạn năng lực

Xem khả năng trực vận hành, thời gian khôi phục state, replay sau downtime và việc nguồn/sink chịu được catch-up. Một hệ thống chạy rẻ lúc bình thường nhưng thường cần dựng lại toàn bộ có thể có TCO khác hẳn số compute trung bình.

Ghi rõ những rủi ro chưa được định lượng thay vì tự cho chúng bằng 0. Kế hoạch giảm rủi ro có thể là điều kiện để phương án được triển khai, không nhất thiết là một con số tiền thiếu căn cứ.

## 13. Thiết kế kết hợp khi chỉ một phần cần nhanh

Một phương án có thể dùng chung nguồn raw, rồi phục vụ các nhu cầu khác nhau:

```text
Nguồn
  → ingestion + raw có thể replay
       ├→ nhánh nhanh cho chỉ số/hành động cần thời hạn ngắn
       └→ xử lý theo lô cho lịch sử, làm sạch và đối soát
                ↓
       các sản phẩm có contract/version rõ
```

Nhánh nhanh chỉ cần những trường và phép tính phục vụ hành động. Không mặc định toàn bộ warehouse phải cập nhật từng event chỉ vì một use case cần dữ liệu sớm.

### Giữ định nghĩa chung để tránh hai kết quả không giải thích được

Nếu nhánh stream và batch cùng tính một metric, cần thống nhất:

- Identity và chính sách dedup.
- Schema, đơn vị, null và dữ liệu tham chiếu.
- Event time, biên cửa sổ và timezone.
- Phạm vi accepted input và late data.
- Phiên bản công thức.
- Cách so/sửa output tạm thời với output đối soát.

Nếu có khác biệt có chủ đích, đặt tên hoặc trạng thái để consumer hiểu. Ví dụ “tạm tính đến frontier H” khác “đã đối soát đến ngày D”.

Tái sử dụng logic và bộ fixture khi phù hợp giúp giảm lệch giữa hai nhánh. Nhưng dùng cùng một ngôn ngữ hoặc một engine không tự chứng minh semantics hai chế độ giống nhau.

### Replay và correction vẫn cần được thiết kế

Batch đối soát có thể sửa bảng phân tích, nhưng không tự đảo ngược một hành động ngoài hệ thống đã diễn ra từ dữ liệu tạm thời. Cần contract cho hành động, idempotency/version và cơ chế bù nếu cần.

Output correction có thể được công bố như một phiên bản mới, upsert hoặc changelog. Người đọc không được cộng mọi phiên bản như các bản ghi nghiệp vụ độc lập.

Giá trị của kiến trúc kết hợp đến từ việc đáp ứng đúng từng sản phẩm dữ liệu. Nó cũng thêm chi phí điều phối và đối soát, nên phải được tính trong phép so chứ không coi là miễn phí.

## 14. PoC phải đo cả dữ liệu tới sớm và hành động tốt hơn

Một kế hoạch PoC có thể thực hiện theo ba bước.

### Bước 1 — Đo hệ hiện tại

Ghi timeline theo event/opportunity ID:

```text
event_occurred_at
source_committed_or_available_at
ingested_at
processing_completed_at
published_at
served_or_observed_at
action_completed_at
```

Không nhất thiết mọi hệ đều cung cấp đủ mốc chính xác; cần ghi rõ proxy và độ bất định. Đo để biết độ trễ đang tập trung ở đâu.

Ghi cả event thiếu output, lỗi và backlog. Chỉ tính p95 trên những request đã thành công nhanh có thể làm một pipeline bị kẹt trông tốt hơn thực tế.

### Bước 2 — So với phương án thay thế khả thi

Chạy batch tối ưu/batch ngắn và phương án streaming trên cùng phạm vi input, schema, định nghĩa metric và endpoint hành động.

Có thể dùng shadow mode: pipeline mới tính kết quả nhưng chưa điều khiển hành động thật. Nó giúp so latency và tính đúng, phát hiện duplicate/correction mà không tạo hai hành động cho cùng cơ hội.

Shadow mode chưa chứng minh người dùng thật sẽ phản ứng hoặc giá trị nghiệp vụ đã tăng. Nó chỉ cung cấp bằng chứng kỹ thuật và dữ liệu để đánh giá khả năng hành động kịp.

### Bước 3 — Kiểm chứng tác động sử dụng

Nếu phù hợp với sản phẩm và phạm vi triển khai, thiết kế thử nghiệm có nhóm đối chứng hoặc cách so được giải thích để đo kết quả hành động. Cần phân biệt:

- Kết quả đã sẵn sàng sớm.
- Người/hệ thống đã nhận và hiểu kết quả.
- Hành động đã hoàn tất trước deadline.
- Hành động tạo ra kết quả tốt hơn.

Không quy mọi thay đổi kết quả cho streaming nếu đồng thời đổi rule, nhóm khách hàng, quy trình nhân sự hoặc dữ liệu nguồn. Ghi các yếu tố thay đổi và giới hạn suy luận.

### Bộ số đo PoC

| Nhóm | Số đo |
|---|---|
| Tính đúng | Khóa/giá trị thiếu, thừa, sai; delete; schema; replay |
| Độ trễ | p50/p95/p99 theo các mốc rõ, tỷ lệ đạt deadline |
| Giá trị sử dụng | Cơ hội được nhận, hành động kịp, tỷ lệ sử dụng |
| Tác dụng sai | False action, duplicate action, số lần sửa/hủy |
| Nguồn | CPU/I/O/lock/log hoặc chi phí API |
| Xử lý | Throughput, backlog, state, checkpoint và catch-up |
| Đích/serving | Commit latency, file/upsert/merge, refresh và query |
| Vận hành | Phục hồi sau dừng, công can thiệp, số sự cố |
| Chi phí | Cùng phạm vi và cùng kỳ đánh giá |

Thử cả tải thường, tải đỉnh, source outage, sink chậm, schema đổi và backfill. Một phương án chỉ đạt deadline khi mọi tầng đều khỏe chưa đủ mô tả giá trị theo thời gian vận hành thực.

### Giữ tính đúng như một điều kiện, không phải điểm có thể bù

Nếu stream cộng tiền hai lần hoặc bỏ delete, latency thấp không bù được vi phạm hợp đồng. Tương tự, batch đúng nhưng không đáp ứng thời hạn bắt buộc cũng không đủ điều kiện cho use case đó.

So sánh giá trị giữa những phương án có khả năng đáp ứng hợp đồng, hoặc chỉ ra rõ phương án nào cần thay đổi trước khi tiếp tục.

## 15. Từ ngân sách latency tới cấu hình tối thiểu cần thử

Trong mô hình phần 6, độ trễ batch là:

```text
L = F + W
F = 90 giây
W đều trên [0,T)
```

Muốn p95 không vượt D=180 giây:

```text
F + 0,95T <= D

T <= (180 - 90) / 0,95
  ≈ 94,74 giây
```

Điều này gợi ý một batch interval một phút đáng được thử trước khi xây một hệ phản ứng nhanh hơn nhiều. Nó không bảo đảm job thật sẽ đạt, vì còn queue, phân phối tải và các phần latency không cố định.

Nếu yêu cầu mọi event trong mô hình phải kịp, cần xét giới hạn trên của thời gian chờ thay vì p95. Deadline áp cho 95% khác yêu cầu không event nào được trễ.

Một cấu hình chỉ có ý nghĩa nếu runtime đủ ổn định ở interval đó. Khi processing lâu hơn interval, cần xem cơ chế queue/chồng lấn và capacity, không lấy công thức đơn giản để bỏ qua tắc nghẽn.

### Một chuỗi câu hỏi ra quyết định

1. Có hành động cụ thể hưởng lợi từ độ mới hơn không?
2. Deadline có được xác định và đo từ đúng mốc không?
3. Nguồn và downstream có thể đáp ứng deadline không?
4. Batch tối ưu/batch ngắn có đạt được không?
5. Streaming tăng bao nhiêu cơ hội đúng hạn hoặc mở tính năng nào?
6. Chất lượng tạm thời có đủ cho hành động không?
7. TCO, tác dụng sai và năng lực vận hành có làm giá trị tăng thêm còn dương không?
8. PoC đã xác nhận những giả định quan trọng nào, còn thiếu gì?

Không phải câu trả lời nào cũng dẫn tới “có” hoặc “không” cho toàn hệ thống. Kết luận có thể là giữ batch cho báo cáo, stream raw ingestion, thử nhánh nhanh cho một use case hoặc cải thiện upstream trước.

## 16. Viết quyết định có thể được xem xét lại

Một decision record nên ghi ngắn gọn nhưng đủ căn cứ:

```text
Use case và người/hệ thống sử dụng
Hành động, deadline và định nghĩa SLO
Phạm vi dữ liệu, mức đầy đủ và khả năng sửa
Các phương án: batch hiện tại, batch tối ưu, stream, kết hợp
Giả định quan trọng
Bằng chứng latency và đúng dữ liệu
Lợi ích tăng thêm và TCO cùng kỳ
Kết luận theo phạm vi
Rủi ro/chưa kiểm tra và điều kiện triển khai
Mốc hoặc tín hiệu cần đánh giá lại
```

Ví dụ theo tình huống giả định:

> Chọn B1 để thử triển khai cho hành động có deadline 180 giây: mô hình cho p95 147 giây và tỷ lệ kịp tương đương S, trong khi chi phí tăng thêm thấp hơn. Cần PoC xác nhận queue, tail latency, tính đúng và tỷ lệ hành động thực tế. Đánh giá lại nếu deadline giảm, tải tăng hoặc dữ liệu nguồn thay đổi.

Một kết luận khác cũng có thể đúng:

> Chưa chuyển engine vì source availability hiện vượt deadline; ưu tiên xử lý đường lấy dữ liệu và đo lại độ trễ toàn chuỗi.

Cả hai đều cụ thể hơn “streaming hiện đại hơn” hoặc “batch đơn giản nên cứ dùng”.

### Dấu hiệu cần xem lại quyết định

- Deadline của sản phẩm thay đổi.
- Hành động được tự động hóa, giảm độ trễ downstream.
- Nguồn cung cấp CDC/event thay cho export chậm.
- Batch interval không còn ổn định khi lưu lượng tăng.
- Nhu cầu state/join/correction thay đổi.
- Đường chi phí hoặc năng lực vận hành thay đổi.
- Tỷ lệ sử dụng kết quả thấp hơn hoặc cao hơn giả định.
- Chất lượng/false action không đạt.

Đánh giá lại theo tín hiệu không có nghĩa liên tục đổi kiến trúc. Nó giúp biết khi nào cơ sở của quyết định cũ không còn đúng.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao chưa đủ căn cứ |
|---|---|
| Dữ liệu lớn nên bắt buộc streaming | Khối lượng không xác định deadline hoặc giá trị hành động |
| Dữ liệu nhỏ không cần streaming | Một event ít nhưng gấp vẫn có thể rất quan trọng |
| Streaming ingestion nghĩa là mọi model phải streaming | Các tầng có hợp đồng và cadence khác nhau |
| Engine xử lý dưới một giây nghĩa là dữ liệu real-time | Nguồn, publication, cache và hành động có thể chiếm phần lớn độ trễ |
| Batch mỗi phút luôn trễ tối đa một phút | Runtime, queue và serving vẫn cộng vào |
| Watermark qua rồi thì dữ liệu tuyệt đối đủ | Event muộn và chính sách loại/sửa vẫn tồn tại |
| Exactly once nghĩa là metric đúng | Nó không sửa công thức, đơn vị, schema hoặc input thiếu |
| Dịch vụ managed không có công vận hành | Vẫn cần hợp đồng, cảnh báo, replay, schema và đối soát |
| Streaming luôn đắt hơn/rẻ hơn | Phải xét cùng workload, chất lượng và cấu hình TCO |
| PoC latency tốt chứng minh lợi ích kinh doanh | Cần kiểm tra người/hệ thống có hành động hiệu quả hơn không |
| Chỉ so stream với batch cũ | Bỏ qua phương án incremental hoặc lịch ngắn hiệu quả hơn |
| Output tạm thời và cuối kỳ là cùng một số | Phạm vi đầy đủ và correction có thể khác |

Điểm cốt lõi là giữ mối liên hệ giữa dữ liệu, hành động và bằng chứng. Chọn kỹ thuật đúng khi nó phục vụ thời hạn và hợp đồng thực sự cần thiết.

## 18. Bài tập thực hành

### Bài 1 — Mô hình deadline ba phút

Dùng các giả định B5, B1, S của phần 6. Tính p95, tỷ lệ kịp deadline 180 giây và lợi ích/ngày.

Dùng chi phí tăng thêm 600 cho B1, 1.500 cho S so với B5 để tính giá trị tăng thêm ròng. Phương án nào tốt nhất trong mô hình và vì sao so riêng S với B5 chưa đủ?

### Bài 2 — Deadline và bottleneck thay đổi

Xét hai ca độc lập:

1. Deadline giảm từ 180 xuống 90 giây, các phần thời gian khác giữ nguyên.
2. Deadline vẫn 180 giây, nhưng nguồn chỉ khả dụng sau 240 giây.

Tính ảnh hưởng chính và nêu bước kỹ thuật cần ưu tiên. Không cộng hai ca thành một tình huống mới.

### Bài 3 — Tính interval cần thử

Giữ F=90 giây và giả định thời gian chờ đều trên [0,T). Tìm interval lớn nhất theo mô hình để p95 không vượt 180 giây.

Nêu vì sao việc đặt cron theo interval ấy chưa phải bằng chứng đạt SLO, và khác biệt giữa SLO 95% với một deadline bắt buộc cho mọi event.

### Bài 4 — Streaming chưa được sử dụng

Một bảng cập nhật sau event 2 giây. Dashboard refresh 15 phút một lần và nhân viên xem theo ca. Nhóm phát triển đề nghị giảm engine processing còn 200 ms.

Hãy xác định điều cần đo trước, các phương án thay thế và bằng chứng phải có để khẳng định 1,8 giây tiết kiệm tạo đủ giá trị.

### Bài 5 — Kết quả nhanh và số liệu cuối kỳ

Một use case cần cảnh báo trong hai phút nhưng nguồn thường có correction sau vài giờ. Một báo cáo cuối ngày cần đủ các correction.

Thiết kế sản phẩm/nhánh xử lý phù hợp, nêu contract cho dữ liệu tạm thời, output sửa và đối soát. Vì sao một pipeline stream chỉ có append output có thể chưa đủ?

### Bài 6 — Thiết kế PoC giá trị

Đề xuất PoC so batch ngắn với streaming cho một hành động vận hành. Xác định:

- Điểm đầu/cuối của latency.
- Phạm vi và điều kiện đúng dữ liệu.
- Các số đo hành động và tác dụng sai.
- Các chi phí cần ghi cùng kỳ.
- Những gì shadow mode chứng minh và chưa chứng minh.

Không tự gán lợi ích thực tế khi chưa có dữ liệu quan sát.

## 19. Gợi ý tự đối chiếu

### Bài 1

B5 có p95 375 giây, tỷ lệ kịp 30%, lợi ích 1.500/ngày. B1 có p95 147 giây, tỷ lệ kịp 100%, lợi ích 5.000/ngày. S có độ trễ 62 giây trong mô hình, tỷ lệ kịp 100%, lợi ích 5.000/ngày.

Giá trị tăng thêm so B5: B1 là 2.900, S là 2.000 đơn vị/ngày. B1 tốt hơn theo các giả định. S so với B1 không thêm cơ hội đúng hạn nhưng thêm 900 chi phí/ngày.

So S chỉ với baseline yếu B5 bỏ qua phương án B1 có cùng lợi ích và chi phí thấp hơn.

### Bài 2

Ca 1: B5/B1 có phần cố định 90 giây nên xác suất kịp 90 gần như bằng 0 trong mô hình chờ liên tục. S vẫn kịp 100%; so S với B1 có giá trị tăng thêm 4.100/ngày theo giả định lợi ích/chi phí.

Ca 2: nguồn đã trễ 240 giây nên không thể đạt deadline 180 từ event ban đầu. S cũng cần tối thiểu 282 giây theo các phần còn lại. Ưu tiên xử lý source availability hoặc điều chỉnh hợp đồng được xác nhận; chỉ đổi engine không giải quyết được.

### Bài 3

`T <= (180-90)/0,95 ≈ 94,74 giây`. Interval một phút là một phương án đáng thử.

Phải đo runtime, queue, source, serving và hành động thật. Các giả định phân bố đều/thời gian cố định có thể không đúng. Một deadline áp cho mọi event yêu cầu xem giới hạn/tail khác với việc chỉ 95% đạt; không dùng p95 để hứa không có event trễ.

### Bài 4

Cần timeline end-to-end và hành vi sử dụng. Cache 15 phút và lịch xem theo ca có thể chiếm phần lớn thời gian tới hành động, nên giảm 1,8 giây engine chưa chắc được người dùng nhận thấy.

Có thể xem refresh/notification, tự động hóa hành động, thay workflow hoặc giữ batch ngắn. Chỉ khẳng định giá trị khi xác nhận hành động cần thời gian ngắn đó, đường phục vụ truyền được kết quả và kết quả hành động thực sự cải thiện.

### Bài 5

Có thể cung cấp một output nhanh có trạng thái tạm thời cho cảnh báo và một output đã đối soát cho cuối kỳ. Giữ raw/correction, identity, version và quy tắc dedup chung; ghi rõ khi nào cảnh báo có thể sửa/hủy.

Nhánh nhanh cần sink/consumer hiểu upsert, version hoặc changelog nếu kết quả được sửa. Append mọi bản sửa như dữ liệu mới có thể gây cộng lặp hoặc hành động lặp. Batch cuối ngày giúp đối soát nhưng không tự đảo một hành động ngoài hệ thống đã thực hiện.

### Bài 6

Một PoC hợp lý đo từ mốc nguồn có nghĩa tới lúc kết quả được đọc/hành động hoàn tất, cùng p95/p99, tỷ lệ đạt deadline, lỗi và backlog. Đối soát khóa/giá trị, delete, replay và schema trên cùng input phạm vi.

Đo cơ hội được sử dụng, hành động kịp, kết quả, false/duplicate action. Tính compute, state, nguồn, sink, serving, công vận hành và triển khai theo cùng kỳ.

Shadow mode chứng minh một phần tính đúng và thời gian kết quả có thể sẵn sàng; nó chưa chứng minh hành vi sử dụng, tác động nhân quả hoặc lợi ích thực tế của hành động. Giữ những phần chưa có bằng chứng trong hồ sơ quyết định thay vì coi bằng 0 hoặc tự điền lợi ích.
