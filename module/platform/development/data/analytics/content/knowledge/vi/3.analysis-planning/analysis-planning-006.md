# Thiết kế baseline, nhóm so sánh và mốc thời gian tham chiếu

Trong **kế hoạch phân tích dữ liệu (Data Analytics)**, một kết quả như “tỷ lệ hoàn tất thanh toán đạt 23%” chỉ thực sự hữu ích khi biết **23% so với mức nào, của ai, ở thời điểm nào và trong điều kiện nào**. Đó là lý do phải thiết kế **baseline (mốc nền)**, **nhóm so sánh** và **mốc thời gian tham chiếu** trước khi bắt đầu phân tích.

Ba yếu tố này giúp chuyển câu hỏi kinh doanh thành một thiết kế có thể kiểm tra: thay đổi được đo bằng chỉ số nào, so với trạng thái đối chứng nào, và điều gì có thể khiến kết quả chênh lệch ngoài tác động đang quan tâm. Python hoặc R có thể tính tỷ lệ, kiểm định, phân khúc và dự báo; nhưng **nếu chọn nền hoặc nhóm so sánh không phù hợp, phép tính chính xác vẫn dẫn đến khuyến nghị sai**.

> **Phạm vi bài học:** thiết kế các điểm tham chiếu cho phân tích mô tả, đánh giá thay đổi vận hành và đo hiệu quả thử nghiệm. Ví dụ số liệu trong bài là **giả định nhằm minh họa phương pháp**, không phản ánh hoạt động của một doanh nghiệp cụ thể.

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt baseline lịch sử, baseline dự báo và nhóm đối chứng cùng thời điểm; chọn loại phù hợp với câu hỏi.
2. Định nghĩa đơn vị quan sát, chỉ số, mẫu số, nhóm đủ điều kiện và **mức thay đổi cần ước lượng** trước khi lấy dữ liệu.
3. Thiết kế nhóm thử nghiệm/đối chứng trong A/B test; nhận diện giới hạn của nhóm so sánh không được chọn ngẫu nhiên.
4. Chọn kỳ trước, thời điểm triển khai, kỳ sau, thời gian ổn định hệ thống và độ trễ ghi nhận sao cho so sánh hợp lý.
5. Tính và diễn giải thay đổi trước–sau, chênh lệch giữa nhóm và sai biệt-trong-sai biệt (difference-in-differences, DiD).
6. Viết một kế hoạch phân tích thể hiện giả định, rủi ro sai lệch và tiêu chí ra quyết định.

## 2. Baseline là gì và cần thiết kế để trả lời câu hỏi nào?

**Baseline** là mức tham chiếu được xác định rõ ràng cho một chỉ số, dùng để giải thích quy mô hoặc mức thay đổi. Nó không mặc nhiên là “số của tháng trước” hay “trung bình của toàn công ty”. Baseline chỉ có ý nghĩa khi thống nhất **đối tượng, chỉ số, cách đo và thời gian** với kết quả cần so sánh.

### 2.1. Ba kiểu tham chiếu thường gặp

| Kiểu tham chiếu | Ví dụ | Trả lời tốt câu hỏi | Điểm yếu cần kiểm soát |
| --- | --- | --- | --- |
| **Baseline lịch sử** | Tỷ lệ chuyển đổi của chính nhóm triển khai trong 28 ngày trước thay đổi. | “Kết quả hiện tại khác quá khứ bao nhiêu?” | Mùa vụ, thay đổi khách hàng, chiến dịch và xu hướng chung có thể làm khác biệt dù sản phẩm không đổi. |
| **Baseline đồng thời** | Nhóm chưa nhận thay đổi, được đo cùng kỳ với nhóm đã nhận. | “Nhóm triển khai khác nhóm không triển khai bao nhiêu tại cùng thời điểm?” | Hai nhóm có thể khác nhau từ đầu; nếu phân nhóm không ngẫu nhiên, chưa thể quy chênh lệch cho thay đổi. |
| **Baseline dự báo/chuẩn kỳ vọng** | Dự báo tỷ lệ chuyển đổi theo xu hướng, ngày trong tuần và mùa vụ trong kịch bản không thay đổi. | “Kết quả có vượt mức dự kiến không?” | Dự báo phụ thuộc giả định, chất lượng mô hình và khả năng giữ ổn định của mối quan hệ trong lịch sử. |

Một **mục tiêu kinh doanh** như “đạt tỷ lệ 25%” là ngưỡng mong muốn, không đương nhiên là baseline. “Đạt mục tiêu” và “cải thiện nhờ thay đổi” là hai kết luận khác nhau. Tương tự, một **giá trị trung bình thị trường** chỉ là tham chiếu bên ngoài nếu định nghĩa và cơ cấu khách hàng có thể so sánh.

### 2.2. Xác định đại lượng cần ước lượng trước

Viết rõ câu hỏi ở dạng có thể đo, chẳng hạn:

> Trong các lượt truy cập đủ điều kiện tại khu vực thí điểm, việc áp dụng giao diện thanh toán mới làm thay đổi **tỷ lệ lượt có ít nhất một giao dịch thành công** bao nhiêu **điểm phần trăm**, so với trạng thái vẫn dùng giao diện cũ, sau khi hệ thống đã ổn định?

Câu hỏi này chứa những thành phần cần cố định:

- **Đối tượng:** lượt truy cập đủ điều kiện tại khu vực thí điểm.
- **Can thiệp:** giao diện thanh toán mới so với giao diện cũ.
- **Kết quả:** tỷ lệ lượt có chuyển đổi; tử số là số lượt có ít nhất một giao dịch thành công, mẫu số là số lượt đủ điều kiện.
- **Đơn vị của hiệu ứng:** **điểm phần trăm** (pp), không nhầm với phần trăm tăng trưởng tương đối.
- **Khoảng thời gian:** sau khi triển khai ổn định, với cùng độ dài quan sát theo lịch.
- **Đối chứng cần suy ra:** kết quả của cùng nhóm nếu **không** nhận giao diện mới — một tình huống không thể đồng thời quan sát trực tiếp.

Nếu chỉ có số liệu trước–sau, ta ước lượng được **thay đổi được ghi nhận**. Muốn quy thay đổi cho can thiệp, thiết kế phải đưa ra cách hợp lý để ước lượng **kết quả phản thực tế** (counterfactual) khi không can thiệp.

## 3. Thiết kế nhóm so sánh: so với ai?

### 3.1. Khi có thể chạy thử nghiệm A/B

Với A/B test ngẫu nhiên, nhóm **treatment** nhận phiên bản mới và nhóm **control** giữ phiên bản cũ trong **cùng khoảng thời gian**. Nếu cơ chế phân bổ được thực hiện đúng và cách đo giữa hai nhóm nhất quán, chênh lệch kết quả hậu kỳ là cơ sở mạnh hơn để ước lượng tác động nhân quả so với so sánh trước–sau.

Một kế hoạch A/B cần nêu rõ:

1. **Đơn vị ngẫu nhiên hóa:** người dùng, tài khoản, cửa hàng hay khu vực? Đơn vị này có thể khác đơn vị đo chỉ số. Nếu phân bổ theo tài khoản nhưng đo theo lượt truy cập, nhiều lượt của cùng tài khoản không phải các quan sát độc lập hoàn toàn.
2. **Quần thể đủ điều kiện:** quy tắc đưa người dùng vào thử nghiệm, tiêu chí loại trừ và cách xử lý người được phân bổ nhưng không mở trang thanh toán.
3. **Tỷ lệ chia nhánh và tính bền vững:** mỗi đơn vị được gán vào một nhánh ổn định, tránh người dùng thấy cả hai phiên bản ngoài chủ đích.
4. **Đo lường giống nhau:** cùng định nghĩa “giao dịch thành công”, cùng múi giờ, thời gian quy đổi và cách xử lý sự kiện thiếu/trùng.
5. **Chỉ số chính và chỉ số bảo vệ:** tỷ lệ chuyển đổi có thể là chính; lỗi thanh toán, hoàn tiền, thời gian tải, lợi nhuận hoặc khiếu nại là chỉ số bảo vệ.
6. **Mức tác động tối thiểu có ý nghĩa kinh doanh, cỡ mẫu và nguyên tắc dừng:** thiết lập trước khi nhìn kết quả, đồng thời giám sát tỷ lệ phân bổ thực tế.

Trong A/B test, **nhóm control cùng kỳ** là tham chiếu chính để ước lượng hiệu ứng. Dữ liệu lịch sử **trước phân bổ** có thể được dùng để kiểm tra cân bằng ngẫu nhiên, hiểu độ biến động hoặc tăng độ chính xác bằng kỹ thuật điều chỉnh được thiết kế trước; không tự động thay thế control cùng kỳ.

### 3.2. Khi không thể phân bổ ngẫu nhiên

Nhiều thay đổi vận hành được triển khai theo khu vực, đối tác, cửa hàng hoặc thời điểm do ràng buộc kinh doanh. Khi đó có thể chọn nhóm chưa triển khai làm **nhóm so sánh quan sát** (observational comparison group). Cần cố gắng làm các nhóm giống nhau **trước khi can thiệp** về:

- Loại khách hàng, nguồn lưu lượng, tỷ lệ khách mới/quay lại, loại thiết bị và giá trị giao dịch.
- Quy mô, xu hướng và độ biến động của chỉ số chính theo tuần hoặc theo ngày.
- Mùa vụ, chính sách giá, phạm vi tiếp thị và vận hành có liên quan.
- Khả năng chịu tác động lan tỏa từ nhóm đã triển khai: khách hàng chuyển khu vực, cùng một chiến dịch quảng cáo hay thay đổi chính sách chung.

**Không được chọn nhóm đối chứng bằng kết quả hậu kỳ** (ví dụ, chỉ giữ lại những khu vực “không bị giảm chuyển đổi” sau khi đã thấy số liệu). Cách làm này thiên lệch lựa chọn và khiến ước lượng quá lạc quan.

Chọn nhóm có tỷ lệ trước can thiệp bằng nhau **chưa đủ**: hai nhóm cũng cần có **xu hướng trước can thiệp** hợp lý và ít chịu các yếu tố mới tác động khác biệt. Nếu thiếu nhóm tương đồng, nên nói rõ giới hạn và cân nhắc phương pháp khác như chuỗi thời gian gián đoạn, nhóm đối chứng tổng hợp hoặc một thiết kế thử nghiệm khả thi.

### 3.3. Đặt cùng thang đo và cùng mẫu số

Với tỷ lệ chuyển đổi, không thể lấy bình quân đơn giản hai tỷ lệ nhóm rồi coi đó là tỷ lệ toàn bộ nếu kích thước nhóm khác nhau:

\[
\text{Tỷ lệ gộp}=\frac{\sum_g \text{số lượt chuyển đổi}_g}{\sum_g \text{số lượt đủ điều kiện}_g}
\]

Khi so sánh các nhóm, cần thống nhất quy tắc hình thành **lượt đủ điều kiện**, cách ghép giao dịch vào lượt và việc tính một lượt có nhiều giao dịch. Nếu tỷ trọng khách, thiết bị hoặc kênh thay đổi giữa các kỳ, số tổng có thể tăng hoặc giảm chỉ vì **cơ cấu mẫu**, ngay cả khi hiệu suất từng phân khúc không đổi. Hãy lên kế hoạch phân tích thêm từng phân khúc và, khi phù hợp, chuẩn hóa về cùng một cơ cấu tham chiếu.

## 4. Thiết kế mốc thời gian tham chiếu: so với khi nào?

Ba chữ “trước”, “triển khai”, “sau” là chưa đủ. Cần quy định **cửa sổ đo lường** trước khi truy vấn dữ liệu.

### 4.1. Phân biệt các mốc trên trục thời gian

Với ví dụ triển khai giao diện mới vào **ngày 01/10/2026**, một lịch phân tích minh họa có thể là:

| Giai đoạn | Khoảng thời gian (bao gồm cả ngày đầu và cuối) | Vai trò |
| --- | --- | --- |
| **Pre-period / baseline lịch sử** | 03/09/2026 – 30/09/2026 (28 ngày) | Đo mức nền và xu hướng khi cả hai nhóm chưa nhận giao diện mới. |
| **Mốc triển khai T0** | 01/10/2026 | Thời điểm bắt đầu áp dụng cho khu vực thí điểm, dùng để đối chiếu log phát hành. |
| **Giai đoạn ổn định / warm-up** | 01/10/2026 – 07/10/2026 (7 ngày) | Theo dõi lỗi và độ ổn định; loại khỏi cửa sổ hiệu ứng chính nếu đã định trước. |
| **Post-period** | 08/10/2026 – 04/11/2026 (28 ngày) | Đo tác động sau ổn định tại nhóm thí điểm và nhóm so sánh cùng kỳ. |
| **Chốt dữ liệu** | Sau khi đủ thời gian ghi nhận chuyển đổi | Tránh đánh giá ngày cuối quá sớm khi giao dịch còn được ghi nhận trễ. |

Hai cửa sổ 28 ngày đều chứa bốn chu kỳ 7 ngày, giúp cân bằng số lần xuất hiện các thứ trong tuần. **Điều đó không loại bỏ được** chênh lệch do mùa vụ, ngày nhận lương, ngày lễ hoặc chiến dịch riêng từng kỳ.

Nếu định nghĩa chuyển đổi cho phép giao dịch xảy ra **trong vòng 7 ngày kể từ lượt truy cập**, cần đợi ít nhất tới sau **11/11/2026** để quan sát đủ kết quả của các lượt ngày 04/11 (và tính thêm độ trễ đồng bộ nếu hệ thống có). Quy tắc này khác với chỉ số “giao dịch ngay trong lượt”; phải chọn một định nghĩa nhất quán từ đầu.

### 4.2. Quy tắc lựa chọn cửa sổ

- **Đủ dài để có thông tin:** một ngày thường nhiễu mạnh; thời gian nên phản ánh chu kỳ hành vi, cỡ mẫu và tốc độ tạo sự kiện.
- **Đủ gần để còn so sánh được:** lấy mốc quá xa có thể khiến mô hình kinh doanh, cấu trúc khách hoặc hệ thống ghi nhận khác đáng kể.
- **Cùng điều kiện lịch khi có thể:** xem xét thứ trong tuần, ngày lễ, chu kỳ trả lương, mùa cao/thấp điểm và thời gian chạy khuyến mại.
- **Loại giai đoạn chuyển tiếp có căn cứ trước:** triển khai theo đợt, lỗi theo dõi sự kiện, chiến dịch ra mắt hay thời gian khách làm quen có thể khiến tác động ban đầu khác tác động ổn định.
- **Cố định ngày theo múi giờ và nguồn dữ liệu:** ví dụ ngày nghiệp vụ theo Asia/Ho_Chi_Minh; không kết hợp ngày UTC ở một hệ thống với ngày địa phương ở hệ thống khác mà chưa xử lý.
- **Cố định thời điểm khóa dữ liệu:** đặc biệt nếu có hoàn tiền, hủy giao dịch, đồng bộ chậm hoặc chỉ số cần cửa sổ quy đổi.

Không nên chọn “28 ngày nào có kết quả đẹp nhất” sau khi đã xem biểu đồ. Cách chọn hậu nghiệm có thể tạo hiệu ứng giả do ngẫu nhiên. Nếu cần kiểm tra thêm cửa sổ khác, hãy gọi đó là **phân tích độ nhạy** và trình bày đầy đủ.

### 4.3. Trước–sau và cùng kỳ có thể trả lời những điều khác nhau

**So sánh trước–sau** kiểm tra mức thay đổi của chính nhóm triển khai, nhưng bao gồm cả xu hướng thời gian. **So sánh cùng kỳ** loại bớt những biến động chung nếu nhóm so sánh phản ánh được bối cảnh không can thiệp. Kết hợp cả hai tạo thành cơ sở của **difference-in-differences (DiD)**, với giả định quan trọng là các nhóm sẽ có **xu hướng song song trong kịch bản không can thiệp**.

Khi có thể, kiểm tra nhiều thời điểm trước T0 bằng biểu đồ và phân tích xu hướng, thay vì chỉ nhìn một giá trị trung bình pre-period. Xu hướng trước T0 trông tương tự giúp củng cố độ tin cậy, nhưng **không chứng minh** giả định xu hướng song song cho thời kỳ sau.

## 5. Ví dụ có số liệu: ước lượng phần tăng thêm so với biến động chung

Giả sử một nền tảng có các khu vực triển khai giao diện thanh toán mới (nhóm **Thí điểm**) và khu vực tiếp tục dùng giao diện cũ (nhóm **So sánh**). Việc chọn khu vực **không ngẫu nhiên**. Cả hai nhóm được đo cùng hai cửa sổ thời gian ở mục 4; các lượt truy cập của ví dụ được tính nhất quán, và một lượt có tối đa một chuyển đổi.

**Dữ liệu giả định:**

| Nhóm | Giai đoạn | Lượt truy cập hợp lệ | Lượt có giao dịch thành công | Tỷ lệ chuyển đổi |
| --- | --- | ---: | ---: | ---: |
| Thí điểm | Trước (pre) | 10.000 | 2.000 | 20% |
| So sánh | Trước (pre) | 8.000 | 1.680 | 21% |
| Thí điểm | Sau (post) | 12.000 | 2.760 | 23% |
| So sánh | Sau (post) | 10.000 | 2.300 | 23% |

### 5.1. Nếu chỉ dùng baseline lịch sử

Tỷ lệ nhóm Thí điểm tăng từ **20% lên 23%**:

\[
\Delta_{\text{thí điểm}}=23\%-20\%=+3\text{ điểm phần trăm}
\]

Ta có thể phát biểu **“tỷ lệ ghi nhận của nhóm Thí điểm tăng 3 điểm phần trăm”**. Chưa thể phát biểu **“giao diện mới làm tỷ lệ tăng 3 điểm phần trăm”**, vì cùng lúc toàn thị trường có thể thuận lợi hơn hoặc chiến dịch đã thay đổi.

### 5.2. Nếu chỉ so hai nhóm ở post-period

Sau triển khai, cả hai nhóm đều đạt **23%**, nên chênh lệch post-period bằng **0 điểm phần trăm**. Nhưng ngay từ đầu, nhóm Thí điểm chỉ đạt 20% trong khi nhóm So sánh đạt 21%. Chênh lệch cuối kỳ bằng 0 không nhất thiết có nghĩa thay đổi không có đóng góp.

### 5.3. Kết hợp hai đối chiếu bằng DiD

Nhóm So sánh cũng tăng từ **21% lên 23%**, tức **+2 điểm phần trăm**. DiD lấy mức thay đổi của Thí điểm **trừ đi** mức thay đổi của So sánh:

\[
\widehat{\text{DiD}}
= (23\%-20\%)-(23\%-21\%)
= 3\text{ pp}-2\text{ pp}
= \boxed{+1\text{ điểm phần trăm}}
\]

| Phép đối chiếu | Kết quả | Có thể kết luận |
| --- | ---: | --- |
| Thí điểm sau − Thí điểm trước | +3 pp | Nhóm triển khai đã tăng 3 pp. |
| So sánh sau − So sánh trước | +2 pp | Nhóm không triển khai cũng tăng 2 pp. |
| Thí điểm sau − So sánh sau | 0 pp | Hai nhóm ngang nhau ở post-period. |
| **DiD: chênh lệch hai mức thay đổi** | **+1 pp** | Ước lượng phần cải thiện vượt biến động chung **nếu các giả định DiD hợp lý**. |

Phần chênh lệch **+1 điểm phần trăm** tương đương **5% tương đối so với baseline lịch sử 20% của Thí điểm** khi dùng baseline ấy làm mẫu số, nhưng phải nói rõ hai cách diễn đạt khác nhau. Nếu giả định xu hướng đối chứng áp dụng được, tỷ lệ post-period không can thiệp của Thí điểm được ước lượng là **20% + 2 pp = 22%**; chênh lệch giữa tỷ lệ quan sát 23% và mức ước lượng 22% là **1 pp**. Phép nhân minh họa \(12.000\times1\%=120\) lượt chuyển đổi chênh lệch dưới cùng mẫu số; **không** phải một ước lượng tác động kinh tế chắc chắn hay chứng cứ về ý nghĩa thống kê.

**Điều kiện để đọc DiD như tác động nhân quả:** trong kịch bản không triển khai, xu hướng chuyển đổi của các nhóm phải đủ tương đồng; không có can thiệp đồng thời ảnh hưởng riêng nhóm Thí điểm; cách đo và định nghĩa nhóm ổn định; không có tác động trước T0 hay lan tỏa đáng kể từ Thí điểm sang So sánh. Những điều kiện này phải được kiểm tra bằng dữ liệu và hiểu biết nghiệp vụ, chứ bảng gộp trên **không thể tự xác nhận**.

### 5.4. Tái tạo phép tính bằng Python

Ví dụ dưới đây dùng đúng dữ liệu giả định đã trình bày. Mã phục vụ việc học và **chưa** tính sai số chuẩn, khoảng tin cậy hoặc kiểm định:

~~~python
import pandas as pd

df = pd.DataFrame(
    [
        ("thi_diem", "pre", 10000, 2000),
        ("so_sanh", "pre", 8000, 1680),
        ("thi_diem", "post", 12000, 2760),
        ("so_sanh", "post", 10000, 2300),
    ],
    columns=["nhom", "ky", "luot_hop_le", "luot_chuyen_doi"],
)

assert (df["luot_hop_le"] > 0).all()
assert (df["luot_chuyen_doi"] >= 0).all()
assert (df["luot_chuyen_doi"] <= df["luot_hop_le"]).all()
assert not df.duplicated(["nhom", "ky"]).any()

df["ty_le"] = df["luot_chuyen_doi"] / df["luot_hop_le"]
ty_le = df.pivot(index="nhom", columns="ky", values="ty_le")

thay_doi_thi_diem = ty_le.loc["thi_diem", "post"] - ty_le.loc["thi_diem", "pre"]
thay_doi_so_sanh = ty_le.loc["so_sanh", "post"] - ty_le.loc["so_sanh", "pre"]
did = thay_doi_thi_diem - thay_doi_so_sanh

print(f"Thí điểm trước-sau: {thay_doi_thi_diem * 100:+.1f} pp")
print(f"So sánh trước-sau: {thay_doi_so_sanh * 100:+.1f} pp")
print(f"DiD mô tả: {did * 100:+.1f} pp")
# Lần lượt: +3.0 pp; +2.0 pp; +1.0 pp.
~~~

**Cảnh báo về suy luận thống kê:** các dòng trong bảng là **số liệu gộp**; không đủ thông tin về số lượng khu vực, ngày, người dùng lặp lại và cách phân bổ để xác định sai số chuẩn đáng tin. Nếu can thiệp ở cấp **khu vực**, phép suy luận cần xét sự phụ thuộc trong khu vực (chẳng hạn sai số chuẩn cụm theo khu vực, khi có đủ cụm). Không được coi hàng nghìn lượt trong cùng vài khu vực là hàng nghìn đơn vị điều trị độc lập. Để đánh giá độ tin cậy cần dữ liệu ở cấp phù hợp và thiết kế suy luận tương ứng.

## 6. Kiểm tra độ tin cậy của baseline và nhóm so sánh

Trước khi báo cáo, người phân tích nên lập một **bảng kiểm tra thiết kế**:

| Rủi ro | Dấu hiệu cần phát hiện | Kiểm tra hoặc cách xử lý |
| --- | --- | --- |
| **Sai lệch chọn nhóm** | Khu vực Thí điểm có đặc điểm, xu hướng hoặc chiến dịch khác từ trước. | So sánh đặc điểm và nhiều điểm pre-period; điều chỉnh đặc điểm trước can thiệp khi hợp lý; nêu sai lệch chưa thể loại bỏ. |
| **Xu hướng không song song** | Trước T0, một nhóm đã tăng liên tục còn nhóm kia giảm. | Vẽ đường thời gian theo nhóm; thử thời điểm can thiệp giả trong quá khứ (placebo) khi phù hợp; tránh khẳng định nhân quả nếu giả định yếu. |
| **Mùa vụ/biến cố đồng thời** | Lễ, trả lương, chiến dịch hoặc thay đổi giá xảy ra lệch giữa nhóm/kỳ. | Ghi lịch sự kiện, phân tích theo ngày/tuần, xem xét đối chứng cùng kỳ hoặc điều chỉnh hợp lý. |
| **Thay đổi cơ cấu khách** | Tỷ lệ khách mới, thiết bị hoặc kênh chênh nhiều giữa các kỳ. | Phân tích theo phân khúc và chuẩn hóa trọng số khi cần; thống nhất quần thể mục tiêu. |
| **Sai lệch ghi nhận** | Sự kiện giao dịch thiếu, trùng hoặc bị đổi định nghĩa sau triển khai. | Đối chiếu log với giao dịch thực; kiểm tra thay đổi schema, version, thời gian và múi giờ. |
| **Tác động lan tỏa** | Người dùng So sánh gặp giao diện mới hoặc khách tự dịch chuyển sang Thí điểm. | Kiểm tra mức độ tiếp xúc thực tế, định nghĩa vùng và cách phân bổ; thiết kế cụm khi cần. |
| **Độ trễ quan sát** | Lượt cuối kỳ chưa có đủ thời gian phát sinh giao dịch. | Khóa dữ liệu sau cửa sổ ghi nhận và độ trễ đồng bộ; dùng cohort theo ngày lượt truy cập. |
| **Chọn mốc hậu nghiệm** | Cửa sổ thời gian bị thay sau khi xem kết quả. | Công bố trước thiết kế chính, công khai mọi phân tích độ nhạy và lý do thay đổi. |

Một kiểm tra rất quan trọng là **biểu đồ xu hướng trước T0** theo ngày hoặc tuần với cùng cách tính chỉ số. Bảng gộp pre/post chỉ chứa bốn giá trị không cho thấy liệu các nhóm có trượt xa nhau trước khi triển khai hay không. Với dự báo baseline, còn cần đánh giá bằng các giai đoạn giữ lại theo thời gian, so sánh dự báo với phương án nền đơn giản và xem xét mức bất định.

Không dùng chỉ số hoặc đặc điểm **chỉ xuất hiện sau can thiệp** để chọn người vào nhóm hay điều chỉnh mô hình mà không có lý do nhân quả rõ ràng. Điều này có thể loại bỏ chính một phần tác động cần đo hoặc tạo thiên lệch.

## 7. Mẫu kế hoạch phân tích có thể áp dụng

Trước khi bắt đầu khám phá dữ liệu, hãy ghi thành văn bản những quyết định thiết kế sau:

| Thành phần | Câu cần trả lời | Minh họa với thay đổi giao diện |
| --- | --- | --- |
| **Quyết định kinh doanh** | Giữ, mở rộng, sửa hay hoàn tác điều gì? | Có mở rộng giao diện mới sang khu vực khác không? |
| **Đại lượng cần ước lượng** | Tác động lên chỉ số nào, ở quần thể nào, đơn vị nào? | Chênh lệch tỷ lệ lượt có giao dịch thành công, đo theo pp, của lượt đủ điều kiện. |
| **Baseline** | Lấy mức nền nào và vì sao? | Tỷ lệ trước triển khai của cùng khu vực; đối chứng cùng kỳ để ước lượng xu hướng chung. |
| **Nhóm so sánh** | Được chọn/được phân bổ thế nào? | Khu vực chưa triển khai, đánh giá mức tương đồng trước T0. |
| **Mốc thời gian** | T0, pre, warm-up, post và ngày khóa dữ liệu? | Pre 03/09–30/09; T0 01/10; warm-up 01/10–07/10; post 08/10–04/11/2026. |
| **Phương pháp chính** | Cách tính hoặc mô hình nào trả lời câu hỏi? | So sánh thay đổi hai nhóm bằng DiD, nếu có căn cứ cho giả định. |
| **Các kiểm tra bắt buộc** | Điều gì có thể làm hiệu ứng không đáng tin? | Pre-trends, thay đổi cơ cấu khách, sự kiện đồng thời, sai lệch đo và lan tỏa. |
| **Bất định và đơn vị suy luận** | Quan sát nào độc lập, cần sai số chuẩn/thiết kế gì? | Nếu phân bổ theo khu vực, đánh giá theo khu vực; chưa suy luận từ dữ liệu gộp. |
| **Tiêu chí hành động** | Hiệu ứng tối thiểu, chi phí và chỉ số an toàn là gì? | Mở rộng nếu hiệu quả đủ lớn và lỗi thanh toán không vượt ngưỡng đã định. |
| **Trách nhiệm và tái lập** | Ai trích xuất, ai rà soát, phiên bản dữ liệu nào? | Lưu truy vấn, ngày trích xuất, phiên bản định nghĩa chỉ số và người duyệt. |

Nếu làm A/B test ngẫu nhiên, thay phương pháp chính bằng **chênh lệch giữa các nhóm được phân bổ ngẫu nhiên trong cùng kỳ**, đồng thời định nghĩa trước cỡ mẫu và kế hoạch suy luận. Nếu không có nhóm so sánh, nên giới hạn phát biểu ở **biến động so với baseline lịch sử hoặc dự báo**, trừ khi có một thiết kế nhân quả khác đủ điều kiện.

### Trình tự làm việc đề xuất

1. **Viết mục tiêu và kết quả cần quyết định** trước khi xem chỉ số.
2. **Chốt định nghĩa đo lường**: đơn vị, tử số, mẫu số, quy tắc loại trừ, phân khúc và độ trễ dữ liệu.
3. **Chọn baseline và nhóm so sánh** dựa trên cơ chế triển khai, tính tương đồng và nguy cơ nhiễu.
4. **Khóa mốc thời gian** với T0, pre, warm-up, post, múi giờ và thời điểm khóa dữ liệu.
5. **Chỉ định phép phân tích chính** và các kiểm tra độ bền trước khi khám phá sâu bằng Python hoặc R.
6. **Đối chiếu dữ liệu và diễn giải** kết quả theo đúng giới hạn thiết kế, kèm bất định và hệ quả kinh doanh.

## 8. Bài tập vận dụng

Dựa trên **bảng giả định ở mục 5**, hãy tự trả lời trước khi xem phần gợi ý:

1. Viết tỷ lệ chuyển đổi baseline lịch sử của mỗi nhóm và chênh lệch giữa hai nhóm trước triển khai.
2. Nếu chỉ báo cáo nhóm Thí điểm tăng 3 điểm phần trăm, điều gì bị bỏ sót?
3. Hãy tính chênh lệch giữa hai nhóm ở post-period và ước lượng DiD. Hai giá trị khác nhau phản ánh điều gì?
4. Nếu chỉ chọn nhóm So sánh vì nó đạt đúng 23% sau triển khai, thiết kế có vấn đề gì?
5. Giao diện mới được bật ngày 01/10 nhưng dữ liệu chuyển đổi cho phép ghi nhận trong 7 ngày. Vì sao không nên khóa dữ liệu ngay ngày 04/11?
6. Hãy đề xuất ít nhất **hai** dữ liệu bổ sung và **hai** kiểm tra trước khi khuyến nghị mở rộng tính năng. Kết luận nào bạn có thể đưa ra ngay từ bảng và kết luận nào chưa thể đưa ra?

### Tự đối chiếu

1. Thí điểm pre = 2.000/10.000 = **20%**; So sánh pre = 1.680/8.000 = **21%**; chênh lệch Thí điểm − So sánh = **−1 pp**.
2. Bỏ sót biến động chung theo thời gian: nhóm So sánh không nhận thay đổi vẫn tăng **2 pp**. Tăng trước–sau không tự chứng minh nhân quả.
3. Post: 23% − 23% = **0 pp**; DiD = (23% − 20%) − (23% − 21%) = **+1 pp**. Chênh lệch ở một thời điểm không tính tới xuất phát điểm; DiD so sánh **mức thay đổi** giữa nhóm.
4. Đây là **chọn nhóm hậu nghiệm** theo kết quả muốn nhìn thấy; dễ gây thiên lệch lựa chọn. Nhóm So sánh phải được chọn dựa trên tiêu chí tiền can thiệp và hiểu biết về cơ chế triển khai.
5. Các lượt ngày cuối kỳ vẫn có thể hoàn tất giao dịch tới bảy ngày sau đó. Khóa sớm tạo **thiếu dữ liệu có hệ thống ở cuối cửa sổ**, thường làm giảm tỷ lệ quan sát của những ngày muộn.
6. Có thể bổ sung chuỗi tỷ lệ từng tuần trước triển khai, nguồn lưu lượng/thiết bị, lịch khuyến mại, log phát hành và log giao dịch. Cần kiểm tra **xu hướng trước**, **mẫu số/định nghĩa chỉ số**, **can thiệp đồng thời** và **sự lan tỏa**. Có thể kết luận DiD mô tả bằng **+1 pp** trên số giả định; chưa thể khẳng định nhân quả, mức ý nghĩa thống kê hay hiệu quả kinh tế nếu chỉ có bảng gộp.

## Ghi nhớ

Thiết kế phân tích bắt đầu bằng việc hỏi **“so với cái gì, so với ai và so với khi nào?”** Baseline cho mốc nền, nhóm so sánh giúp nhận biết biến động có thể xảy ra dù không can thiệp, còn mốc thời gian giữ phép đối chiếu nhất quán. Một kết quả đáng tin không chỉ cần phép tính đúng mà còn cần **định nghĩa rõ ràng, đối chứng hợp lý, giả định được kiểm tra và giới hạn kết luận được công bố**. Đó là nền tảng để chuyển kết quả khám phá, kiểm định, thử nghiệm, phân khúc và dự báo thành khuyến nghị kinh doanh có căn cứ.
