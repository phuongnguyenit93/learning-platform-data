# Lựa chọn phương pháp theo câu hỏi thay vì theo công cụ sẵn có

> **Nguyên tắc cốt lõi:** Bắt đầu bằng quyết định kinh doanh cần hỗ trợ, xác định loại bằng chứng cần có, rồi mới chọn thiết kế phân tích, phương pháp thống kê và công cụ thực hiện.

Trong module **DATA_ANALYTICS**, người học cần biết chuyển câu hỏi kinh doanh thành một kế hoạch phân tích dữ liệu có thể kiểm chứng. Python, R, SQL, bảng tính, công cụ trực quan hóa và các thuật toán là phương tiện. Chúng chỉ hữu ích khi được dùng để **khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo** phù hợp với câu hỏi ban đầu, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao phải bắt đầu từ câu hỏi?

Hãy xét bốn yêu cầu cùng liên quan đến tỷ lệ đặt chỗ trên một nền tảng cho thuê:

1. **“Tỷ lệ đặt chỗ tuần qua là bao nhiêu?”** — Cần định nghĩa chỉ số, đếm và tổng hợp dữ liệu.
2. **“Vì sao tỷ lệ đặt chỗ giảm?”** — Cần phân rã chỉ số theo nhóm, thời gian và các bước của phễu; kiểm tra các cách giải thích cạnh tranh.
3. **“Đổi giao diện thanh toán có làm tăng tỷ lệ đặt chỗ không?”** — Cần bằng chứng **nhân quả**, lý tưởng là thử nghiệm A/B được phân nhóm ngẫu nhiên.
4. **“Tám tuần tới sẽ có bao nhiêu lượt đặt chỗ?”** — Cần **dự báo** được kiểm tra bằng dữ liệu quá khứ theo đúng thứ tự thời gian.

Cả bốn đều dùng dữ liệu đặt chỗ, nhưng câu trả lời cần tạo ra rất khác nhau. Nếu chọn trước một công cụ quen thuộc, chẳng hạn hồi quy hay machine learning, rồi cố áp dụng vào mọi yêu cầu, nhóm có thể xây một mô hình phức tạp nhưng vẫn không trả lời đúng điều người ra quyết định muốn biết.

Một bản phân tích hữu ích phải chỉ ra **điều gì được biết, điều gì còn chưa chắc chắn và hành động nào được hỗ trợ bởi bằng chứng**. Biểu đồ đẹp, mô hình có độ chính xác cao hoặc giá trị `p` nhỏ không tự động tạo ra quyết định tốt.

## 2. Chuyển câu hỏi kinh doanh thành câu hỏi phân tích

Trước khi mở công cụ, hãy làm rõ sáu thành phần:

| Thành phần | Câu hỏi cần chốt | Ví dụ cụ thể |
|---|---|---|
| Quyết định | Ai sẽ làm gì khi có kết quả? | Nhóm sản phẩm quyết định có triển khai giao diện thanh toán mới hay không. |
| Đối tượng và phạm vi | Phân tích ai, ở đâu, trong thời gian nào? | Người dùng mới đủ điều kiện đặt chỗ tại Việt Nam trong giai đoạn thử nghiệm. |
| Đơn vị phân tích | Mỗi quan sát là người dùng, phiên truy cập, đơn hàng hay tuần? | Một người dùng được gán vào đúng một biến thể thử nghiệm. |
| Biến kết quả | Chỉ số và mẫu số được định nghĩa thế nào? | Tỷ lệ người dùng hoàn tất ít nhất một đặt chỗ trong 7 ngày sau lần tiếp xúc đầu tiên. |
| Loại kết luận | Muốn mô tả, giải thích, dự báo hay ước lượng tác động? | Ước lượng tác động nhân quả của giao diện mới lên tỷ lệ hoàn tất. |
| Ngưỡng ra quyết định | Mức thay đổi nào đủ quan trọng, cần theo dõi rủi ro gì? | Ưu tiên cải thiện chuyển đổi nhưng không tăng tỷ lệ hủy đặt chỗ. |

**Cách diễn đạt chưa đủ rõ:** “Dùng Python phân tích xem trang thanh toán có tốt hơn không.”

**Cách diễn đạt có thể phân tích:** “Ở những người dùng mới đủ điều kiện, việc phân ngẫu nhiên sang giao diện B thay vì A làm thay đổi bao nhiêu *điểm phần trăm* tỷ lệ hoàn tất đặt chỗ trong 7 ngày? Khoảng bất định của thay đổi đó là bao nhiêu và tỷ lệ hủy có xấu đi không?”

Điểm quan trọng là phải thống nhất **đơn vị, cửa sổ đo lường và mẫu số**. “Số đơn hoàn tất / số phiên truy cập” và “số người có ít nhất một đơn hoàn tất / số người được phân nhóm” là hai chỉ số khác nhau, không thể thay thế tùy ý.

### Quy trình tư duy

```mermaid
flowchart TD
    A[Quyết định kinh doanh] --> B[Phát biểu câu hỏi và loại kết luận]
    B --> C[Định nghĩa đối tượng, đơn vị và chỉ số]
    C --> D{Dữ liệu và thiết kế có hỗ trợ kết luận?}
    D -->|Có| E[Chọn phương pháp đơn giản nhất đáp ứng yêu cầu]
    D -->|Chưa| F[Thu thập thêm dữ liệu hoặc thu hẹp câu hỏi]
    F --> C
    E --> G[Kiểm tra giả định và độ bất định]
    G --> H[Diễn giải, khuyến nghị và theo dõi]
```

Không nên coi bước “kiểm tra dữ liệu” là thủ tục cuối cùng. Nếu thiếu biến kết quả, lịch sử không đủ dài, nhóm so sánh không tương đồng hoặc cách thu thập dữ liệu thay đổi giữa các kỳ, cần điều chỉnh câu hỏi hay thiết kế trước khi tính toán.

## 3. Bản đồ chọn phương pháp theo mục đích

| Câu hỏi cần trả lời | Phương pháp khởi đầu phù hợp | Điều kiện và giới hạn cần nhớ |
|---|---|---|
| **Điều gì đã xảy ra?** | Tổng hợp, thống kê mô tả, tỷ lệ, phân phối, xu hướng, dashboard | Kiểm tra định nghĩa, dữ liệu thiếu, trùng lặp và mẫu số. Không suy ra nguyên nhân chỉ từ xu hướng. |
| **Chỉ số thay đổi ở đâu, ở nhóm nào?** | Phân rã chỉ số, phân tích cohort, phân tích phễu, bảng chéo, biểu đồ theo thời gian | Kiểm tra thay đổi cơ cấu mẫu và hiện tượng Simpson; phân rã giúp hình thành giả thuyết chứ chưa chứng minh nhân quả. |
| **Hai hoặc nhiều nhóm có khác nhau không?** | Chênh lệch và khoảng tin cậy; kiểm định tỷ lệ, kiểm định trung bình, phương pháp phi tham số hoặc bootstrap tùy dữ liệu | Chọn kiểm định theo biến kết quả, cách lấy mẫu và tính độc lập; báo cáo độ lớn hiệu ứng thay vì chỉ báo `p < 0,05`. |
| **Thay đổi X có gây ra Y không?** | Thử nghiệm ngẫu nhiên A/B; khi không thể ngẫu nhiên, cân nhắc thiết kế bán thực nghiệm thích hợp | Dữ liệu quan sát thường chứa nhiễu và yếu tố gây nhiễu; hồi quy đơn thuần không tự chứng minh quan hệ nhân quả. |
| **Có những nhóm đối tượng nào cần cách phục vụ khác nhau?** | Phân khúc theo quy tắc nghiệp vụ, RFM, cohort; clustering khi cần khám phá cấu trúc nhóm | Phân khúc phải ổn định, dễ giải thích và dẫn tới hành động được; thuật toán không bảo đảm nhóm có ý nghĩa kinh doanh. |
| **Điều gì có khả năng xảy ra với từng đối tượng?** | Mô hình dự đoán có giám sát, từ hồi quy logistic/linear tới mô hình cây | Phải xác định mục tiêu, thời điểm dự đoán, baseline và cách đánh giá trên dữ liệu chưa dùng để huấn luyện. Dự đoán không đồng nghĩa với nguyên nhân. |
| **Khối lượng công việc hoặc nhu cầu trong tương lai?** | Baseline mùa vụ, mô hình chuỗi thời gian, dự báo có biến ngoại sinh khi dữ liệu cho phép | Chia tập theo thời gian, kiểm tra các giai đoạn khác nhau, tránh dùng thông tin tương lai và báo cáo khoảng dự báo. |
| **Người dùng mất bao lâu để hoàn thành hoặc rời bỏ?** | Phân tích thời gian đến sự kiện, Kaplan–Meier, mô hình sống sót nếu phù hợp | Phải xử lý quan sát chưa phát sinh sự kiện (censoring); trung bình thời gian trên các ca đã hoàn tất có thể sai lệch. |

Ma trận trên là **điểm xuất phát**, không phải quy tắc chọn thuật toán máy móc. Một bài toán có thể cần nhiều phương pháp nối tiếp nhau: thống kê mô tả để xác nhận vấn đề, phân khúc để tìm nơi tập trung hiện tượng, thử nghiệm để kiểm tra giải pháp và dự báo để lập kế hoạch vận hành.

### Ba ranh giới đặc biệt quan trọng

**Mô tả khác với giải thích.** Thấy tỷ lệ chuyển đổi thấp hơn ở thiết bị di động chỉ xác nhận sự khác biệt. Có thể thiết bị, nguồn truy cập, thời gian tải trang hoặc cách đo là những yếu tố liên quan. Muốn kết luận nguyên nhân phải có thiết kế nhận diện tác động phù hợp.

**Dự đoán khác với nhân quả.** Mô hình dự đoán người dùng sắp rời bỏ có thể cho điểm cao nhờ số lần đăng nhập gần đây. Điều đó không có nghĩa tăng số lần đăng nhập bằng một thông báo sẽ giúp họ ở lại. Tác dụng của thông báo cần được đo riêng, chẳng hạn bằng thí nghiệm.

**Ý nghĩa thống kê khác với ý nghĩa thực tiễn.** Chênh lệch rất nhỏ có thể có `p` thấp khi cỡ mẫu lớn; chênh lệch lớn có thể chưa đủ chắc chắn khi cỡ mẫu nhỏ. Quyết định còn phụ thuộc chi phí triển khai, giá trị kinh doanh, độ bất định và chỉ số rủi ro.

## 4. Tình huống 1 — Tỷ lệ chuyển đổi giảm: bắt đầu bằng phân rã, không vội lập mô hình

Một nền tảng cho thuê nhận thấy tỷ lệ đặt chỗ toàn hệ thống giảm. Giả sử dữ liệu đã được làm sạch, mỗi phiên được phân đúng một kênh và một phiên chỉ được tính là chuyển đổi nếu có ít nhất một đặt chỗ hoàn tất.

| Kỳ | Kênh | Số phiên | Phiên có đặt chỗ | Tỷ lệ chuyển đổi |
|---|---|---:|---:|---:|
| A | Tìm kiếm tự nhiên | 8.000 | 800 | 10% |
| A | Quảng cáo trả phí | 2.000 | 80 | 4% |
| **A — Tổng** | | **10.000** | **880** | **8,8%** |
| B | Tìm kiếm tự nhiên | 2.000 | 200 | 10% |
| B | Quảng cáo trả phí | 8.000 | 320 | 4% |
| **B — Tổng** | | **10.000** | **520** | **5,2%** |

Tỷ lệ tổng giảm **3,6 điểm phần trăm**, nhưng tỷ lệ trong **từng kênh không đổi**. Trong tình huống minh họa này, sự thay đổi tỷ trọng phiên từ kênh chuyển đổi cao sang kênh chuyển đổi thấp giải thích toàn bộ mức giảm của tỷ lệ gộp. Nếu chỉ xem biểu đồ tổng, nhóm có thể vội kết luận rằng luồng đặt chỗ mới bị lỗi.

Phương pháp đúng ở vòng đầu là:

1. Xác thực sự kiện đo lường, phạm vi kỳ A/B, cách loại bot và bản ghi trùng.
2. Tính tỷ lệ theo kênh, thiết bị, cohort người dùng mới/cũ và bước phễu, với mẫu số nhất quán.
3. So sánh **thay đổi trong nhóm** với **thay đổi cơ cấu nhóm**; theo dõi lượng phiên để tránh đọc nhầm biến động của các nhóm quá nhỏ.
4. Nếu còn sự sụt giảm trong các nhóm tương đồng, mới hình thành và kiểm tra các giả thuyết cụ thể như lỗi thanh toán, tốc độ tải hoặc thay đổi giá.

Ví dụ Python sau chỉ dùng khi bảng `sessions` đã có **một dòng cho mỗi phiên**, các cột `session_id`, `period`, `channel` và biến nhị phân `booked` (0/1):

```python
import pandas as pd

assert sessions["session_id"].is_unique
assert sessions["booked"].isin([0, 1]).all()

by_channel = (
    sessions.groupby(["period", "channel"], as_index=False)
    .agg(
        sessions=("session_id", "size"),
        booked_sessions=("booked", "sum"),
    )
)
by_channel["conversion_rate"] = (
    by_channel["booked_sessions"] / by_channel["sessions"]
)
print(by_channel)
```

Python giúp thực hiện phép tổng hợp, nhưng **phân rã theo kênh** mới là lựa chọn phương pháp quan trọng. Có thể làm phép tính tương đương bằng SQL, R hoặc bảng tính. Nếu mục tiêu là tác động thực sự của quảng cáo tới số lượt đặt chỗ tăng thêm, cần thiết kế đánh giá nhân quả khác; bảng này chưa trả lời được.

## 5. Tình huống 2 — Giao diện mới có tạo thêm lượt đặt chỗ?

Giả sử nhóm sản phẩm muốn quyết định có triển khai giao diện thanh toán B thay cho A. Một thử nghiệm ngẫu nhiên phân người dùng đủ điều kiện vào hai nhóm độc lập, giữ nguyên định nghĩa kết quả: **mỗi người dùng có ít nhất một đặt chỗ hoàn tất trong 7 ngày sau lần tiếp xúc đầu tiên**.

| Biến thể | Người dùng đủ cửa sổ theo dõi | Người dùng chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|
| A — Đối chứng | 2.000 | 240 | 12% |
| B — Giao diện mới | 2.000 | 300 | 15% |

Trong **số liệu giả định** này, chênh lệch tuyệt đối là `15% - 12% = +3 điểm phần trăm`; mức tăng tương đối so với A là `3% / 12% = 25%`. Hai cách biểu đạt không được đánh đồng: “tăng 25 điểm phần trăm” sẽ là sai.

Nếu giả định các đơn vị được phân ngẫu nhiên độc lập và chỉ xét một chỉ số chính được định trước, khoảng tin cậy 95% xấp xỉ cho chênh lệch hai tỷ lệ là **+0,9 đến +5,1 điểm phần trăm** (theo công thức chuẩn thông thường). Kết quả minh họa gợi ý giao diện B có thể tốt hơn A; quyết định thực tế vẫn cần xét chất lượng ngẫu nhiên hóa, chỉ số bảo vệ và chi phí triển khai.

Trước khi kết luận, hãy kiểm tra:

- Phân nhóm bằng một định danh ổn định; mỗi người dùng chỉ nhận một biến thể, tránh lây nhiễm giữa nhóm.
- Có theo dõi đủ 7 ngày cho tất cả người dùng được tính vào phân tích; ghi nhận sai sự kiện hoặc mất dữ liệu giữa hai nhóm hay không.
- Cỡ mẫu, giả thuyết, chỉ số chính và ngưỡng dừng đã được định trước; tránh “nhìn kết quả liên tục rồi dừng khi vừa có ý nghĩa”.
- Sự cân bằng phân nhóm và các chỉ số bảo vệ như tỷ lệ hủy, lỗi thanh toán, doanh thu thuần, khiếu nại.
- Độ lớn tác động và khoảng bất định có đủ để bù chi phí, rủi ro và công sức triển khai hay không.

**Khi không được phép chạy A/B:** Có thể cân nhắc so sánh trước–sau có nhóm đối chứng, *difference-in-differences* hoặc một thiết kế bán thực nghiệm khác nếu dữ liệu và các giả định nhận diện tác động đáp ứng yêu cầu. Chẳng hạn, difference-in-differences cần xem xét tính hợp lý của xu hướng song song giữa nhóm tác động và nhóm đối chứng. So sánh trước–sau đơn thuần thường lẫn mùa vụ, chiến dịch tiếp thị và các thay đổi đồng thời; không nên gọi nó là “bằng chứng giao diện gây tăng chuyển đổi”.

## 6. Tình huống 3 — Lập kế hoạch nhu cầu tám tuần tiếp theo

Đội vận hành cần biết **số lượt đặt chỗ mỗi tuần trong tám tuần tới, theo thành phố**, để chuẩn bị nhân sự hỗ trợ. Đây là câu hỏi về **dự báo chuỗi thời gian**, không phải kiểm định sự khác biệt giữa hai nhóm.

Một kế hoạch khả thi:

1. Thống nhất đại lượng cần dự báo: số đặt chỗ tạo mới hay hoàn tất; tuần bắt đầu ngày nào; hủy và hoàn tiền được xử lý ra sao.
2. Vẽ chuỗi lịch sử theo tuần và thành phố; rà soát ngày lễ, chiến dịch, giai đoạn thiếu dữ liệu và thay đổi cách ghi nhận.
3. Dựng **baseline đơn giản** như dự báo bằng tuần trước hoặc cùng tuần của chu kỳ mùa vụ phù hợp; chỉ thử mô hình phức tạp hơn khi có cơ sở cải thiện.
4. Đánh giá bằng các đợt kiểm tra cuốn chiếu (*rolling-origin backtesting*): tại mỗi mốc, chỉ huấn luyện từ quá khứ và dự báo các tuần chưa quan sát lúc đó.
5. Đo sai số bằng MAE hoặc thước đo phù hợp với chi phí vận hành; nếu cần lập kế hoạch năng lực, cung cấp thêm khoảng dự báo và các kịch bản nhu cầu cao/thấp.
6. Dùng kết quả để đề xuất lịch nhân sự, rồi theo dõi sai số sau mỗi tuần để hiệu chỉnh.

Không chia ngẫu nhiên các tuần vào tập huấn luyện và kiểm tra: cách đó có thể cho mô hình “nhìn thấy tương lai”. Tương tự, không dùng dữ liệu chỉ biết **sau thời điểm dự báo** làm biến đầu vào của một dự báo được coi là thực hiện tại thời điểm trước đó.

Nếu mỗi thành phố chỉ có vài tuần dữ liệu hoặc số lượt đặt chỗ rất ít, mô hình nhiều tham số có thể thiếu ổn định. Khi ấy một baseline theo tuần, dự báo gộp ở cấp cao hơn hoặc bổ sung dữ liệu có thể đáng tin cậy hơn một mô hình phức tạp.

## 7. Khi nào phân khúc hoặc học máy thực sự giúp ích?

Một câu hỏi như “Khách hàng nào có hành vi đủ khác nhau để xây chính sách chăm sóc riêng?” có thể được giải bằng **quy tắc nghiệp vụ** trước: người dùng mới, người dùng đặt thường xuyên, người dùng đã lâu không quay lại. Nếu các nhóm đó đã đủ dễ hiểu và dẫn đến hành động rõ ràng, không nhất thiết cần clustering.

Chỉ nên thử clustering khi có nhu cầu khám phá những cấu trúc chưa biết và có các đặc trưng phù hợp. Khi đó cần kiểm tra cách chuẩn hóa biến, độ ổn định của cụm giữa các mẫu, kích thước từng nhóm, khả năng mô tả bằng ngôn ngữ nghiệp vụ và khả năng triển khai chính sách khác nhau cho mỗi nhóm.

Tương tự, “Dự đoán ai sẽ hủy đặt chỗ?” phù hợp với bài toán **phân loại có giám sát**, miễn là định nghĩa rõ thời điểm chấm điểm và cửa sổ quan sát sau đó. Cần so sánh với baseline, đánh giá trên tập kiểm tra phù hợp theo thời gian và xem cả precision/recall, calibration hoặc chi phí sai lầm tùy quyết định. Một mô hình nhận diện tốt người có nguy cơ cao **chưa chứng minh** rằng việc can thiệp vào nhóm này sẽ làm giảm hủy; hiệu quả can thiệp cần được đánh giá riêng.

Quy tắc lựa chọn mức phức tạp: **phương pháp đơn giản nhất đáp ứng được loại kết luận, độ tin cậy và yêu cầu hành động là lựa chọn tốt để bắt đầu**. Chỉ tăng độ phức tạp khi chứng minh được lợi ích đủ lớn so với chi phí thu thập dữ liệu, kiểm tra, vận hành và giải thích.

## 8. Công cụ được chọn sau thiết kế phân tích

| Nhu cầu đã xác định | Công cụ có thể phù hợp | Lý do chọn |
|---|---|---|
| Đọc dữ liệu, kiểm tra chất lượng, nhóm và tính chỉ số | SQL, bảng tính, Python/pandas, R/dplyr | Kết quả dễ đối soát với định nghĩa nghiệp vụ và nguồn dữ liệu. |
| Trình bày diễn biến và tương tác theo phân khúc | Công cụ BI, SQL và dashboard | Người dùng nghiệp vụ cần theo dõi thường xuyên và tự lọc phạm vi. |
| Ước lượng chênh lệch, khoảng tin cậy, kiểm định giả thuyết | Python (SciPy/statsmodels), R (stats và gói phù hợp) | Cần phương pháp thống kê minh bạch, có thể tái lập và kiểm tra giả định. |
| Phân tích thử nghiệm và đánh giá nhân quả | SQL để xây tập phân tích; Python/R để ước lượng và kiểm tra độ nhạy | Thiết kế phân nhóm và dữ liệu quyết định tính hợp lệ; thư viện chỉ thực hiện phép tính. |
| Dự báo, phân loại, phân khúc ở quy mô lớn | Python/R và thư viện mô hình hóa; hệ thống triển khai nếu cần | Dùng khi đã có dữ liệu, baseline và tiêu chí đánh giá rõ ràng. |

Không có “ngôn ngữ tốt nhất” cho mọi bài toán. Cùng một phép tính có thể viết bằng SQL hoặc Python; lựa chọn còn tùy hệ thống lưu trữ, khả năng tái lập, kỹ năng nhóm, tốc độ xử lý, bảo trì và người sử dụng kết quả.

## 9. Những sai lầm thường gặp và cách sửa

| Cách làm dễ sai | Hậu quả | Cách sửa |
|---|---|---|
| “Có mô hình hồi quy, hãy tìm bài toán để dùng.” | Chọn cách giải trước khi hiểu quyết định. | Viết một câu hỏi định lượng và tiêu chí hành động trước khi chọn phương pháp. |
| Xem tương quan là quan hệ nhân quả. | Can thiệp vào biến đi cùng kết quả nhưng không làm đổi kết quả. | Phân biệt mục tiêu dự báo với ước lượng tác động; ưu tiên thiết kế nhân quả phù hợp. |
| So sánh tỷ lệ gộp mà bỏ qua cơ cấu nhóm. | Có thể diễn giải sai do tỷ trọng các phân khúc thay đổi. | Xem đồng thời tỷ lệ từng nhóm, mẫu số và tỷ trọng nhóm. |
| Dùng sai đơn vị: phiên cho biến phân nhóm theo người dùng. | Ước lượng bất định thiếu chính xác, có thể đếm lặp người dùng. | Thống nhất đơn vị gán thử nghiệm, đơn vị phân tích và xử lý sự phụ thuộc. |
| Chọn mô hình có chỉ số đánh giá cao nhất trên chính dữ liệu huấn luyện. | Tưởng mô hình tốt nhưng dự báo kém trên dữ liệu mới. | Có baseline và tập kiểm tra độc lập, chia theo thời gian khi thích hợp. |
| Chỉ báo `p-value`, không báo hiệu ứng và độ bất định. | Khó xác định mức tác động có đáng hành động không. | Nêu chênh lệch thực tế, khoảng tin cậy, ngưỡng giá trị kinh doanh. |
| Chỉ báo trung bình mà bỏ qua phân phối, mẫu thiếu và ngoại lệ. | Che giấu rủi ro và nhóm chịu tác động bất lợi. | Kiểm tra phân vị, độ phủ dữ liệu và các nhóm quan trọng. |
| Dùng dữ liệu tương lai làm đặc trưng của mô hình dự báo. | Đánh giá sai lệch tích cực, triển khai thực tế thất bại. | Khóa bộ đặc trưng theo thời điểm dự đoán và kiểm tra theo thời gian. |

## 10. Mẫu lập kế hoạch phân tích một trang

Trước khi chạy mã, hãy điền ngắn gọn mẫu sau:

```text
1. Quyết định cần hỗ trợ:
2. Câu hỏi phân tích (đối tượng, thời gian, phạm vi):
3. Loại kết luận: mô tả / chẩn đoán / so sánh /
   nhân quả / phân khúc / dự đoán / dự báo
4. Đơn vị phân tích và định nghĩa chỉ số chính:
5. Dữ liệu sẵn có, dữ liệu thiếu và kiểm tra chất lượng:
6. Thiết kế và phương pháp ưu tiên; lý do chọn:
7. Giả định, nguy cơ sai lệch và cách kiểm tra:
8. Baseline, cách kiểm định hoặc đánh giá ngoài mẫu:
9. Độ lớn hiệu ứng / sai số / độ bất định sẽ báo cáo:
10. Điều kiện ra quyết định, chỉ số bảo vệ và bước tiếp theo:
```

Nếu không trả lời được mục 4–7, việc chọn thuật toán hay vẽ dashboard thường còn quá sớm. Nếu dữ liệu không hỗ trợ kết luận mong muốn, ghi rõ **giới hạn nhận diện** và đề xuất cách thu thập hoặc thử nghiệm tiếp theo thay vì viết kết luận mạnh hơn bằng chứng.

## 11. Tự luyện chọn phương pháp

Hãy xác định **loại câu hỏi**, **phương pháp khởi đầu** và **điều không được kết luận vội** trong ba tình huống sau, rồi đối chiếu với gợi ý.

**Bài tập A.** Trưởng nhóm chăm sóc khách hàng hỏi: “Những nhóm khách nào thường hủy trước ngày nhận chỗ, và mỗi nhóm hủy ở bước nào?” Dữ liệu có lịch sử giao dịch, nguồn khách và các mốc trong hành trình.

**Bài tập B.** Nhóm tiếp thị hỏi: “Gửi thông báo nhắc hoàn tất đặt chỗ có giúp tăng chuyển đổi không?” Họ đang so sánh người đã nhận thông báo với người chưa nhận thông báo; việc gửi hiện phụ thuộc vào mức độ hoạt động trước đó của người dùng.

**Bài tập C.** Đội vận hành hỏi: “Cần bao nhiêu nhân viên hỗ trợ tại mỗi thành phố trong tháng sau?” Họ có hai năm số lượt yêu cầu hỗ trợ theo ngày.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A — Chẩn đoán/phân khúc hành vi:** Dùng cohort, bảng chéo, tỷ lệ hủy theo nguồn và bước phễu. Có thể cần phân tích thời gian đến hủy nếu quan sát chưa hoàn tất. Không kết luận nguồn khách *gây ra* hủy chỉ từ tỷ lệ giữa nhóm.
- **B — Nhân quả:** So sánh nhóm hiện tại dễ sai lệch do thông báo được gửi theo hành vi trước đó. Ưu tiên A/B ngẫu nhiên đủ điều kiện; nếu không thể, đánh giá khả năng dùng thiết kế bán thực nghiệm với giả định rõ ràng. Mô hình dự đoán chuyển đổi không thay thế ước lượng tác động của thông báo.
- **C — Dự báo:** Xác định quan hệ giữa số yêu cầu và nhu cầu nhân sự, xây baseline theo mùa vụ, kiểm tra theo các giai đoạn quá khứ, dự báo số yêu cầu và khoảng bất định. Không chia ngẫu nhiên các ngày để đánh giá tương lai; lượng nhân sự cuối cùng còn phụ thuộc năng suất xử lý và mức phục vụ mong muốn.

</details>

## Ghi nhớ

- **Câu hỏi quyết định loại bằng chứng; loại bằng chứng quyết định thiết kế và phương pháp; phương pháp mới quyết định công cụ.**
- Trước khi so sánh hay xây mô hình, hãy kiểm tra định nghĩa chỉ số, đơn vị quan sát, phạm vi và chất lượng dữ liệu.
- Khi mục tiêu là “tác động của một thay đổi”, bằng chứng nhân quả cần thiết kế phù hợp; tương quan hoặc độ chính xác dự đoán không đủ.
- Báo cáo một kết quả có thể hành động phải có độ lớn, độ bất định, giới hạn diễn giải và đề xuất bước tiếp theo.

