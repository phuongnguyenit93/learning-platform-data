# Các sản phẩm phân tích: notebook, báo cáo, dashboard và bản đề xuất

## 1. Vì sao một kết quả phân tích có thể cần nhiều sản phẩm?

Trong **phân tích dữ liệu (Data Analytics)**, công việc không dừng lại ở truy vấn dữ liệu hay chạy mô hình. Người phân tích cần chuyển **câu hỏi kinh doanh** thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc hoặc dự báo, rồi truyền đạt bằng chứng để người có trách nhiệm đưa ra quyết định.

Bốn sản phẩm thường gặp phục vụ những nhu cầu khác nhau:

- **Notebook** lưu quá trình khám phá, tính toán và kiểm chứng để người khác có thể tái lập kết quả.
- **Báo cáo** tổng hợp phát hiện, giải thích bối cảnh và trả lời một nhóm câu hỏi đã xác định.
- **Dashboard** cho phép theo dõi chỉ số thường xuyên, phát hiện biến động và tự khám phá theo bộ lọc.
- **Bản đề xuất** biến bằng chứng thành các phương án hành động, điều kiện ra quyết định và kế hoạch kiểm chứng tác động.

Đây không phải bốn tên gọi thay thế nhau. Cùng một phép tính tỷ lệ chuyển đổi có thể xuất hiện trong cả bốn sản phẩm, nhưng câu hỏi người đọc muốn giải quyết, độ chi tiết và cách cập nhật rất khác nhau.

**Mục tiêu học tập:** sau bài này, bạn có thể chọn đúng sản phẩm theo nhu cầu, thiết kế cấu trúc tối thiểu cho từng loại, hiểu cách liên kết chúng và nhận diện các lỗi làm cho kết quả phân tích khó kiểm chứng hoặc khó hành động.

## 2. Phân biệt bốn sản phẩm theo quyết định cần hỗ trợ

| Sản phẩm | Câu hỏi chính | Người dùng điển hình | Hình thức và nhịp cập nhật | Tiêu chí thành công |
| --- | --- | --- | --- | --- |
| **Notebook** | “Số liệu và kết luận này được tạo ra như thế nào?” | Data analyst, data scientist, người rà soát kỹ thuật | Mã Python/R xen với diễn giải; cập nhật theo lần phân tích | Chạy lại được, nguồn và giả định rõ, phép tính kiểm tra được |
| **Báo cáo** | “Điều gì đã xảy ra, vì sao cần quan tâm?” | Quản lý, đối tác nghiệp vụ, nhóm liên chức năng | Tài liệu/PDF/slides theo kỳ hoặc theo một nghiên cứu | Đọc độc lập được, luận điểm gắn bằng chứng và giới hạn |
| **Dashboard** | “Chỉ số đang diễn biến thế nào, cần chú ý chỗ nào?” | Người vận hành, trưởng nhóm, người quản lý KPI | Giao diện tương tác, thường làm mới theo lịch | Định nghĩa KPI nhất quán, dữ liệu đủ mới, điều hướng nhanh đến bất thường |
| **Bản đề xuất** | “Nên làm gì, đổi lấy lợi ích và rủi ro nào?” | Người quyết định, chủ dự án, lãnh đạo | Memo hoặc tài liệu quyết định tại một thời điểm | Có phương án, căn cứ, ưu tiên, người chịu trách nhiệm và cách đo kết quả |

Ví dụ: nếu cần thử một giả thuyết mới về người dùng thiết bị di động, bắt đầu bằng **notebook**. Nếu cần giải thích kết quả cho nhóm sản phẩm, viết **báo cáo**. Nếu nhóm vận hành phải kiểm tra chỉ số mỗi sáng, xây **dashboard**. Nếu muốn được phê duyệt thay đổi luồng thanh toán, soạn **bản đề xuất** dựa trên những bằng chứng đã kiểm chứng.

Không phải dự án nào cũng cần cả bốn. Chọn sản phẩm theo **quyết định và nhịp sử dụng**, tránh duy trì nhiều đầu ra trùng lặp không có người dùng rõ ràng.

## 3. Hợp đồng thông tin chung trước khi bắt đầu

Trước khi mở notebook hay vẽ biểu đồ, hãy ghi rõ:

1. **Quyết định cần hỗ trợ:** người nhận sẽ chọn, kiểm tra hoặc thay đổi điều gì sau khi xem kết quả?
2. **Phạm vi phân tích:** đối tượng, thị trường, nền tảng, khoảng thời gian, múi giờ và phạm vi loại trừ.
3. **Định nghĩa chỉ số:** tử số, mẫu số, đơn vị đếm, thời điểm ghi nhận, cửa sổ quan sát và quy tắc khử trùng lặp.
4. **Nguồn và chất lượng dữ liệu:** bảng/sự kiện, thời điểm trích xuất, độ trễ cập nhật, tỷ lệ thiếu và kiểm tra bất thường.
5. **Phương pháp:** mô tả, so sánh, phân khúc, kiểm định, phân tích thử nghiệm hay dự báo; giả định và biến gây nhiễu có thể có.
6. **Độ tin cậy:** cỡ mẫu, mức biến động, khoảng bất định, các trường hợp không đủ dữ liệu; phân biệt tương quan với quan hệ nhân quả.
7. **Người sở hữu và phiên bản:** ai chịu trách nhiệm cho metric và sản phẩm, cập nhật khi nào, tìm mã hoặc dữ liệu nguồn ở đâu.

Một chỉ số tưởng đơn giản như “tỷ lệ hoàn tất đặt thuê” cần định nghĩa chặt chẽ:

\[
\text{Tỷ lệ hoàn tất} = \frac{\text{Số checkout bắt đầu và đặt thuê thành công trong 24 giờ}}{\text{Tổng số checkout bắt đầu hợp lệ}} \times 100\%
\]

Đếm theo **checkout duy nhất**, gán vào tháng theo thời điểm *bắt đầu checkout* và cho phép quan sát đủ 24 giờ sau mỗi lượt bắt đầu. Nếu một dashboard đếm phiên truy cập còn báo cáo đếm người dùng duy nhất, hai kết quả không thể so sánh trực tiếp dù cùng mang tên “conversion rate”.

## 4. Notebook: bằng chứng có thể tái lập

Notebook phù hợp với việc khám phá phân phối dữ liệu, xem giá trị thiếu và ngoại lệ, xây đặc trưng, kiểm tra các giả thuyết, so sánh phân khúc, phân tích A/B test hoặc kiểm tra độ chính xác của dự báo. Jupyter Notebook với Python hay Quarto/R Markdown với R đều cho phép đặt mã và lời giải thích cạnh nhau.

Một notebook bàn giao được nên có trình tự:

1. **Mục tiêu và giả thuyết:** câu hỏi cần trả lời, biến kết quả, tiêu chí thành công.
2. **Nguồn và phiên bản dữ liệu:** nơi lấy dữ liệu, ngày trích xuất, các bước lọc/ẩn dữ liệu cá nhân.
3. **Kiểm tra chất lượng:** kiểu dữ liệu, khóa trùng lặp, số lượng bản ghi, giá trị thiếu, quy tắc hợp lệ.
4. **Biến đổi và phân tích:** logic tính toán, phân khúc, biểu đồ, kiểm định/mô hình phù hợp.
5. **Kết quả và giới hạn:** số liệu chính, độ bất định, điều chưa thể kết luận.
6. **Hướng dẫn chạy lại:** môi trường và phiên bản thư viện, tham số, thứ tự chạy và nơi tạo đầu ra.

### Ví dụ xuyên suốt: tỷ lệ hoàn tất đặt thuê giảm

Giả sử một nền tảng đặt thuê muốn tìm hiểu tỷ lệ hoàn tất checkout tháng 11/2026 giảm so với tháng 10/2026. Dữ liệu dưới đây **hoàn toàn giả định**, đã tổng hợp theo thiết bị; mỗi checkout hợp lệ được tính một lần và kết quả “thành công” được quan sát trong 24 giờ kể từ lúc bắt đầu.

| Tháng | Thiết bị | Bắt đầu checkout | Đặt thuê thành công | Tỷ lệ hoàn tất |
| --- | --- | ---: | ---: | ---: |
| 10/2026 | Mobile | 6.000 | 1.140 | 19,00% |
| 10/2026 | Desktop | 4.000 | 860 | 21,50% |
| 11/2026 | Mobile | 6.000 | 900 | 15,00% |
| 11/2026 | Desktop | 3.200 | 756 | 23,625% |

Một notebook Python có thể bắt đầu với ví dụ tối giản, chạy độc lập:

```python
import pandas as pd

# Dữ liệu giả định, đã khử trùng lặp theo checkout ở bước chuẩn bị dữ liệu.
df = pd.DataFrame([
    {"thang": "2026-10", "thiet_bi": "mobile", "bat_dau": 6000, "thanh_cong": 1140},
    {"thang": "2026-10", "thiet_bi": "desktop", "bat_dau": 4000, "thanh_cong": 860},
    {"thang": "2026-11", "thiet_bi": "mobile", "bat_dau": 6000, "thanh_cong": 900},
    {"thang": "2026-11", "thiet_bi": "desktop", "bat_dau": 3200, "thanh_cong": 756},
])

assert not df.duplicated(["thang", "thiet_bi"]).any()
assert df[["bat_dau", "thanh_cong"]].ge(0).all().all()
assert (df["bat_dau"] > 0).all()
assert (df["thanh_cong"] <= df["bat_dau"]).all()

theo_thang = df.groupby("thang", as_index=False)[["bat_dau", "thanh_cong"]].sum()
theo_thang["ty_le"] = theo_thang["thanh_cong"] / theo_thang["bat_dau"]

ty_le = theo_thang.set_index("thang")["ty_le"]
chenh_diem_phan_tram = (ty_le["2026-11"] - ty_le["2026-10"]) * 100
thay_doi_tuong_doi = (ty_le["2026-11"] / ty_le["2026-10"] - 1) * 100

print(theo_thang)
print(f"Chênh lệch: {chenh_diem_phan_tram:.1f} điểm phần trăm")
print(f"Thay đổi tương đối: {thay_doi_tuong_doi:.0f}%")
```

Kết quả tổng hợp: tháng 10 có **2.000/10.000 = 20%**, tháng 11 có **1.656/9.200 = 18%**. Chênh lệch là **−2 điểm phần trăm** hoặc **−10% tương đối** so với tháng 10; không nên viết đơn giản “giảm 2%” vì dễ nhầm hai đơn vị. Tỷ lệ theo tháng phải tính bằng *tổng số thành công / tổng số bắt đầu*, không lấy trung bình cộng tỷ lệ mobile và desktop khi quy mô hai nhóm khác nhau.

Kết quả phân khúc cho thấy mobile giảm từ **19% xuống 15%** trong khi desktop tăng từ **21,5% lên 23,625%**. Điều này gợi ý cần điều tra trải nghiệm mobile; **chưa đủ để kết luận** một lỗi giao diện hay bước thanh toán gây ra sự sụt giảm. Tỷ trọng thiết bị, kênh thu hút, tệp khách hàng, sự cố ghi nhận sự kiện hoặc yếu tố mùa vụ vẫn có thể ảnh hưởng.

**Ranh giới của notebook:** notebook chứng minh cách tính và giúp đào sâu nguyên nhân khả dĩ, nhưng người ra quyết định không nên phải chạy từng ô mã để tìm kết luận. Trước khi chia sẻ, hãy chạy lại từ đầu đến cuối trong môi trường sạch, ghi phiên bản thư viện, tránh đường dẫn máy cá nhân, ẩn thông tin định danh và bỏ các kết quả thử nghiệm không còn giá trị.

## 5. Báo cáo: kể câu chuyện có bằng chứng

Báo cáo trả lời một câu hỏi trong một phạm vi thời gian hoặc một nghiên cứu cụ thể. Người đọc cần thấy **kết luận trước, căn cứ sau**, cùng đủ thông tin để đánh giá kết luận có đáng tin và có liên quan đến quyết định hay không.

Với ví dụ đặt thuê, bố cục báo cáo ngắn có thể là:

| Phần | Nội dung cần có |
| --- | --- |
| Tóm tắt điều hành | Tỷ lệ hoàn tất giảm 20% → 18% (−2 điểm phần trăm) trong 10–11/2026; biến động chủ yếu cần điều tra trên mobile. |
| Phạm vi và metric | Checkout hợp lệ theo tháng bắt đầu, thành công trong 24 giờ, phân theo mobile/desktop, múi giờ thống nhất. |
| Phát hiện và minh họa | Biểu đồ xu hướng, quy mô mẫu; bảng phân khúc cho thấy mobile 19% → 15%. |
| Phân tích và độ tin cậy | Kiểm tra chất lượng sự kiện, thay đổi cơ cấu thiết bị/kênh, so sánh cohort; nêu giới hạn dữ liệu tổng hợp. |
| Hàm ý và bước tiếp theo | Ưu tiên kiểm tra luồng mobile, theo dõi lỗi thanh toán, đánh giá một thay đổi bằng thử nghiệm có thiết kế. |

Biểu đồ tốt cần ghi **đơn vị, mốc thời gian, mẫu số, nguồn dữ liệu** và làm rõ điều gì là quan sát, điều gì là giả thuyết. Khi diễn giải kết quả một kiểm định giả thuyết, hãy bổ sung cỡ mẫu, độ lớn hiệu ứng, khoảng tin cậy và giả định kiểm định; giá trị *p* riêng lẻ không nói lên mức ảnh hưởng kinh doanh. Với dự báo, trình bày cả khoảng bất định, thời điểm đào tạo và cách đánh giá sai số trên dữ liệu chưa dùng để huấn luyện.

**Khác với notebook**, báo cáo không cần hiển thị toàn bộ mã xử lý; hãy liên kết đến notebook và định nghĩa chỉ số để người kiểm tra có thể truy vết. Báo cáo theo kỳ cần đóng dấu ngày dữ liệu, vì một kết luận đúng cho tháng trước có thể không còn đúng ở tháng này.

## 6. Dashboard: quan sát liên tục và điều tra nhanh

Dashboard là một giao diện được duy trì, phục vụ những câu hỏi lặp lại. Nhu cầu chính không phải đọc một lập luận dài mà là biết **điều gì đang đổi, ở đâu, kể từ khi nào** và có cần can thiệp hay không.

Một dashboard theo dõi phễu checkout có thể được bố trí theo tầng:

1. **Tổng quan:** số checkout hợp lệ, số đặt thuê thành công, tỷ lệ hoàn tất, mức thay đổi so với kỳ so sánh được chọn.
2. **Xu hướng:** tỷ lệ theo ngày/tuần cùng quy mô mẫu; chú thích thời điểm phát hành sản phẩm hoặc sự cố dữ liệu.
3. **Phân rã:** bộ lọc thời gian, thiết bị, kênh thu hút, thị trường; so sánh các nhóm có cùng định nghĩa metric.
4. **Chẩn đoán:** các bước phễu, tỷ lệ lỗi thanh toán, tải trang hoặc trạng thái dịch vụ nếu có dữ liệu đáng tin.
5. **Độ tin cậy:** cập nhật dữ liệu gần nhất, độ trễ, số bản ghi, cảnh báo thiếu dữ liệu và liên kết định nghĩa chỉ số.

**Nguyên tắc thiết kế quan trọng:**

- Ưu tiên một tập KPI ít nhưng có thể hành động; mọi thẻ KPI phải có tên, đơn vị, thời gian và so sánh phù hợp.
- Dùng **cùng cách tính** ở tổng quan và các bộ lọc. Đặc biệt, tổng tỷ lệ của nhiều nhóm là tổng tử số chia tổng mẫu số, không phải trung bình đơn giản của các phần trăm.
- Hiển thị **mẫu số** cạnh tỷ lệ để tránh phản ứng quá mức với biến động từ nhóm chỉ có vài lượt checkout.
- Nêu rõ lịch làm mới và thời điểm dữ liệu cuối; nếu 24 giờ quan sát chưa kết thúc, đánh dấu các cohort chưa hoàn tất hoặc loại chúng khỏi metric chính.
- Chỉ đặt ngưỡng cảnh báo sau khi đã thống nhất với người phụ trách KPI và hiểu biến động tự nhiên; màu sắc chỉ là tín hiệu bổ trợ, phải có nhãn văn bản.
- Giới hạn quyền xem theo vai trò, ưu tiên dữ liệu tổng hợp và không để bộ lọc làm lộ nhóm quá nhỏ hoặc dữ liệu cá nhân.

Dashboard chỉ cho thấy **tín hiệu**. Việc đường tỷ lệ giảm ngay sau một lần phát hành là lý do để điều tra, không tự động chứng minh phát hành đó gây ra thay đổi. Những câu hỏi mới xuất hiện từ dashboard thường quay về notebook hoặc một phân tích riêng, rồi được tóm tắt thành báo cáo.

## 7. Bản đề xuất: biến phân tích thành quyết định

Một bản đề xuất hiệu quả nêu rõ **hành động yêu cầu phê duyệt** và đặt bằng chứng bên cạnh chi phí, rủi ro, sự phụ thuộc và kế hoạch đo lường. Không nên biến bản đề xuất thành một báo cáo dài chỉ có thêm câu “đề nghị cải thiện”.

Ví dụ, sau khi thấy mobile giảm từ 19% xuống 15%, nhóm có thể đề xuất:

| Thành phần | Ví dụ minh họa |
| --- | --- |
| Quyết định đề nghị | Cho phép nhóm sản phẩm và kỹ thuật điều tra điểm rơi checkout trên mobile, rồi thử nghiệm một thay đổi có kiểm soát nếu tìm thấy nguyên nhân có thể xử lý. |
| Bằng chứng | Mobile giảm 4 điểm phần trăm trong dữ liệu giả định; tỷ lệ chung giảm 2 điểm phần trăm. |
| Giả thuyết | Một bước nhập thông tin hoặc lỗi thanh toán trên mobile có thể làm tăng tỷ lệ bỏ dở; cần kiểm chứng bằng log/sự kiện và nghiên cứu người dùng. |
| Phương án | (A) Chỉ theo dõi thêm; (B) chẩn đoán và sửa lỗi đã xác nhận; (C) thử nghiệm thiết kế luồng mới khi chưa có lỗi cụ thể. |
| Đánh đổi | Chi phí kỹ thuật và thời gian điều tra; nguy cơ làm tăng hoàn tiền hoặc lỗi thanh toán nếu thay đổi vội. |
| Đo kết quả | Metric chính: tỷ lệ checkout → đặt thuê thành công trong 24 giờ; theo dõi lỗi thanh toán, hoàn tiền và độ trễ làm chỉ số bảo vệ. |
| Điều kiện thực hiện | Chỉ triển khai rộng sau khi đạt tiêu chí thử nghiệm đã đăng ký trước, kiểm tra dữ liệu và đánh giá ảnh hưởng ngoài mong đợi. |
| Chủ sở hữu | Chỉ định người quyết định, người triển khai, người phân tích và thời điểm xem lại. |

Nếu một thay đổi được đánh giá bằng A/B test, hãy xác định **đơn vị ngẫu nhiên hóa** (ví dụ người dùng), cách tránh người dùng xuất hiện ở nhiều nhánh, tiêu chí chọn mẫu, metric chính và chỉ số bảo vệ **trước khi chạy**. Tính cỡ mẫu theo mức hiệu ứng tối thiểu có ý nghĩa kinh doanh, độ mạnh kiểm định và mức sai lầm chấp nhận được; quy định thời hạn hoặc quy tắc dừng từ trước. Khi báo cáo, thể hiện chênh lệch và khoảng tin cậy, kiểm tra chất lượng phân nhóm, không lựa chọn một lát cắt đẹp nhất sau khi xem dữ liệu rồi diễn giải như kết quả xác nhận.

Trong dữ liệu minh họa, mobile có 6.000 checkout trong mỗi tháng; khoảng cách 19% và 15% tương đương **240 lượt thành công** nếu áp cùng quy mô. Đây chỉ là **quy đổi chênh lệch quan sát được**, không phải dự báo một thay đổi giao diện chắc chắn tạo thêm 240 đơn thành công. Bản đề xuất phải nói rõ điểm này.

## 8. Liên kết sản phẩm trong một quy trình phân tích

```mermaid
flowchart LR
    A["Câu hỏi và quyết định kinh doanh"] --> B["Định nghĩa metric và kiểm tra dữ liệu"]
    B --> C["Notebook: phân tích và kiểm chứng"]
    C --> D["Báo cáo: giải thích phát hiện"]
    C --> E["Dashboard: theo dõi KPI"]
    D --> F["Bản đề xuất: chọn hành động"]
    E --> F
    F --> G["Thực hiện và đo kết quả"]
    G --> E
    G --> C
```

Các mũi tên biểu diễn luồng thường gặp, **không phải thứ tự cứng**. Một dashboard có thể có trước nghiên cứu mới; một báo cáo theo yêu cầu có thể không cần dashboard; một đề xuất có thể yêu cầu kiểm định thêm trước khi quyết định. Điểm chung là mỗi kết quả quan trọng phải truy được về **định nghĩa metric, nguồn dữ liệu, phương pháp và phiên bản phân tích**.

### Cách bàn giao để bốn sản phẩm không mâu thuẫn

| Hạng mục | Quy ước bàn giao nên có |
| --- | --- |
| Metric | Một định nghĩa được duyệt cho tử số, mẫu số, bộ lọc mặc định, cohort và timezone; có người sở hữu. |
| Dữ liệu | Nguồn có phiên bản hoặc ngày trích xuất, kiểm tra chất lượng, độ trễ cập nhật và chính sách quyền truy cập. |
| Notebook | Chạy lại từ đầu được; lưu mã, tham số, môi trường và kết luận có điều kiện. |
| Báo cáo | Ghi kỳ dữ liệu, nguồn, phương pháp, giới hạn và liên kết bằng chứng. |
| Dashboard | Có lịch làm mới, thông báo lỗi dữ liệu, kiểm thử KPI tổng/phân nhóm và người xử lý cảnh báo. |
| Đề xuất | Ghi phương án chọn, phương án thay thế, lý do, rủi ro, chủ sở hữu, mốc đánh giá và tiêu chí thành công. |

Khi số liệu không khớp giữa các sản phẩm, kiểm tra theo thứ tự: **định nghĩa metric → thời gian/cohort → bộ lọc → nguồn và độ trễ → phép tổng hợp → phiên bản**. Đừng sửa thủ công giá trị trên slide hoặc dashboard chỉ để chúng trông giống nhau.

## 9. Sai lầm thường gặp và cách tự kiểm tra

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Notebook đầy mã nhưng không có kết luận | Người đọc không biết kết quả hỗ trợ quyết định nào | Mở đầu bằng câu hỏi; kết thúc bằng phát hiện, giới hạn và hướng tiếp theo. |
| Báo cáo dùng nhiều biểu đồ nhưng thiếu mẫu số | Chỉ số tăng giảm có thể do thay đổi quy mô hoặc cấu trúc | Ghi số lượng, kỳ so sánh, định nghĩa và phân khúc liên quan. |
| Dashboard đo cùng tên KPI bằng logic khác báo cáo | Mất niềm tin và gây tranh luận về con số | Dùng cùng nguồn định nghĩa/chuyển đổi đã kiểm tra và so khớp định kỳ. |
| Đề xuất khẳng định nguyên nhân chỉ từ tương quan | Dễ phê duyệt hành động tốn kém nhưng sai mục tiêu | Phân biệt dữ kiện, giả thuyết, kết quả kiểm định và điều cần xác minh. |
| Chỉ hiển thị một dự báo điểm hoặc giá trị *p* | Che mất độ bất định và mức ảnh hưởng thực tế | Trình bày khoảng bất định, cỡ hiệu ứng, điều kiện và sai số đánh giá. |
| Không quản lý phiên bản và quyền truy cập | Khó tái lập, dễ dùng nhầm dữ liệu cũ hoặc lộ dữ liệu | Ghi nguồn, phiên bản, thời điểm cập nhật; phân quyền và tổng hợp khi chia sẻ. |

Trước khi phát hành bất kỳ sản phẩm nào, thử trả lời bốn câu: **Người đọc sẽ quyết định gì? Con số được tính như thế nào? Kết luận chắc đến đâu? Ai làm gì tiếp theo?** Nếu một câu chưa có đáp án rõ ràng, sản phẩm có thể chưa sẵn sàng để sử dụng.

## 10. Áp dụng khi nhận một yêu cầu phân tích mới

Giả sử người quản lý nói: “Tôi muốn biết vì sao chuyển đổi mobile giảm và cần làm gì trong tháng tới.” Cách triển khai hợp lý là:

1. **Làm rõ quyết định:** cần xác định vấn đề hay phê duyệt thay đổi? Chốt metric checkout 24 giờ và kỳ so sánh.
2. **Dựng notebook:** kiểm tra sự kiện, độ đầy đủ, phân khúc theo thiết bị và kênh, thay đổi mẫu người dùng, thời điểm phát hành và lỗi thanh toán; ghi nhận giả thuyết chưa xác minh.
3. **Viết báo cáo ngắn:** công bố mức giảm, quy mô, nhóm bị ảnh hưởng, bằng chứng ủng hộ hoặc bác bỏ từng giả thuyết và giới hạn suy luận.
4. **Tạo hoặc cập nhật dashboard nếu cần theo dõi lặp lại:** theo dõi conversion, mẫu số, các bước phễu, cảnh báo chất lượng dữ liệu và tiến triển sau can thiệp.
5. **Soạn bản đề xuất khi có lựa chọn thực tế:** đưa các phương án, tác động tiềm năng, rủi ro, nguồn lực, thiết kế kiểm chứng và người quyết định.

Một nhóm phân tích có thể dùng Python hoặc R để tính toán chính xác, nhưng giá trị cuối cùng đến từ việc **gửi đúng bằng chứng cho đúng người, theo đúng nhịp quyết định**, và giữ được đường truy vết từ đề xuất hành động quay về dữ liệu ban đầu.
