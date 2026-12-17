# Vai trò của dữ liệu, kiến thức nghiệp vụ và tư duy phản biện

Trong **Data Analytics (phân tích dữ liệu)**, một bảng số liệu chính xác vẫn có thể dẫn đến quyết định sai nếu người phân tích hiểu sai hoạt động kinh doanh hoặc diễn giải kết quả thiếu thận trọng. Ngược lại, kinh nghiệm nghiệp vụ rất hữu ích nhưng dễ trở thành phỏng đoán nếu không được kiểm tra bằng bằng chứng. Phân tích tốt kết hợp **dữ liệu**, **kiến thức nghiệp vụ** và **tư duy phản biện** để chuyển một câu hỏi kinh doanh thành kế hoạch phân tích, kiểm chứng giả thuyết và khuyến nghị có căn cứ.

Ví dụ, khi tỷ lệ chuyển đổi của một ứng dụng giảm, câu trả lời vội vàng là “trang thanh toán đang có vấn đề”. Nhưng tỷ lệ tổng có thể giảm vì ứng dụng vừa thu hút nhiều người dùng mới, vốn có xác suất mua thấp hơn người dùng quay lại. Muốn biết cần sửa sản phẩm, thay đổi chiến dịch hay tiếp tục theo dõi, ta phải xét cả **con số**, **bối cảnh tạo ra con số** và **những cách giải thích cạnh tranh**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đóng góp và giới hạn của dữ liệu, kiến thức nghiệp vụ và tư duy phản biện.
2. Chuyển câu hỏi kinh doanh thành quyết định cần hỗ trợ, chỉ số đo lường, giả thuyết và kế hoạch kiểm tra.
3. Nhận biết trường hợp số liệu tổng hợp che khuất sự khác biệt giữa các nhóm; tránh kết luận quan hệ nhân quả từ tương quan.
4. Sử dụng Python hoặc R đúng vai trò trong quy trình khám phá dữ liệu, kiểm định, phân khúc, dự báo và trình bày khuyến nghị.
5. Viết kết luận tách bạch **điều đã quan sát**, **điều chưa biết** và **hành động đề xuất**.

## 1. Ba trụ cột của một phân tích hữu ích

### 1.1. Dữ liệu: bằng chứng về điều đã được ghi nhận

Dữ liệu có thể là giao dịch, lượt truy cập, sự kiện trong ứng dụng, phản hồi khách hàng, chi phí quảng cáo, thời gian xử lý đơn hoặc số liệu thị trường. Dữ liệu giúp đo quy mô, phát hiện biến động, so sánh nhóm và kiểm tra dự đoán. Tuy nhiên, **dữ liệu không tự nói lên nguyên nhân**.

Trước khi tính toán, cần xác định:

- **Đơn vị quan sát:** mỗi dòng là một khách hàng, lượt truy cập, đơn hàng hay ngày? Một khách có thể xuất hiện nhiều lần hay không?
- **Nguồn gốc và cách thu thập:** sự kiện do ứng dụng phát ra, hệ thống giao dịch ghi nhận hay khảo sát tự khai? Quy tắc ghi nhận có thay đổi theo thời gian không?
- **Phạm vi bao phủ:** dữ liệu chỉ có người đã mua, hay cả người chưa mua? Có loại trừ người dùng không cho phép theo dõi, khách ngoại tuyến, giao dịch hoàn tiền hay không?
- **Thời gian và tính nhất quán:** múi giờ, cửa sổ đo lường, độ trễ ghi nhận và định nghĩa chỉ số có thống nhất giữa các kỳ?
- **Chất lượng:** khóa định danh thiếu, bản ghi trùng, giá trị bất thường, sự kiện bị mất, số âm không hợp lệ hay thay đổi hệ thống đo lường có thể làm lệch kết quả.

Ví dụ: nếu chỉ lưu dữ liệu của khách đã đặt hàng, ta có thể phân tích giá trị đơn hàng nhưng **không thể** tính tỷ lệ chuyển đổi của toàn bộ khách truy cập, vì thiếu mẫu số là những lượt không mua. Không có phép thống kê nào tự bổ sung được nhóm chưa được quan sát.

### 1.2. Kiến thức nghiệp vụ: biết con số có ý nghĩa gì đối với quyết định

Kiến thức nghiệp vụ là hiểu sản phẩm, hành trình khách hàng, quy trình vận hành, mô hình doanh thu, chính sách giá, mùa vụ, kênh phân phối và ràng buộc thực tế. Nó giúp người phân tích đặt câu hỏi đúng, chọn chỉ số phù hợp và nhận ra một biến động có thể đến từ thay đổi vận hành.

Ví dụ:

- Doanh thu tăng nhưng lợi nhuận giảm khi chiết khấu hoặc chi phí phục vụ tăng.
- Số đơn giảm sau khi doanh nghiệp chủ động dừng chiến dịch giảm giá chưa chắc là tín hiệu xấu nếu biên lợi nhuận cải thiện.
- Tỷ lệ khách quay lại có thể thay đổi khi hệ thống định danh khách được cập nhật; thay đổi ấy không nhất thiết phản ánh hành vi khách hàng.
- Dự báo nhu cầu phải xét ngày lễ, chương trình khuyến mại, giới hạn công suất và sự kiện bất thường; ngoại suy một đường xu hướng đơn giản có thể thiếu thực tế.

Kiến thức nghiệp vụ cũng giúp xác định **ngưỡng hành động**. Một thay đổi 0,5 điểm phần trăm có thể rất quan trọng với sản phẩm có hàng triệu người dùng, nhưng không đáng triển khai nếu chi phí thay đổi vượt lợi ích kỳ vọng.

Tuy nhiên, hiểu biết nghiệp vụ vẫn là **nguồn giả thuyết cần kiểm chứng**, không phải quyền miễn trừ bằng chứng. “Khách mới thường khó chuyển đổi” là nhận định đáng xem xét; mức chênh lệch cụ thể phải được đo trên đúng dữ liệu.

### 1.3. Tư duy phản biện: kiểm tra cách ta đi từ số liệu đến kết luận

Tư duy phản biện là thói quen hỏi: *Ta đang nhìn thấy điều gì? Có lời giải thích khác không? Cần bằng chứng nào để phân biệt chúng? Kết quả có đủ chắc để ra quyết định không?*

Nó bao gồm các thực hành cụ thể:

1. **Tách quan sát và diễn giải.** “Tỷ lệ chuyển đổi giảm” là quan sát; “vì giao diện mới khó dùng” là giả thuyết.
2. **Tìm lời giải thích cạnh tranh.** Có thể do thay đổi cơ cấu khách, hiệu suất trang, nguồn lưu lượng, mức giá hoặc cách đo.
3. **Kiểm tra mẫu số và nhóm so sánh.** Tỷ lệ có thể đổi chỉ vì thành phần mẫu thay đổi; mẫu thiếu tính đại diện có thể dẫn đến thiên lệch chọn mẫu.
4. **Làm rõ độ bất định.** Chênh lệch có đủ lớn so với dao động ngẫu nhiên không? Khoảng tin cậy, kích thước mẫu và sai số đo nói lên điều gì?
5. **Kiểm tra sức bền của kết luận.** Kết quả còn giữ khi chia theo kênh, thiết bị, nhóm khách, khoảng thời gian, hoặc bỏ các điểm bất thường hợp lý?
6. **Tránh khẳng định nhân quả quá mức.** Hai chỉ số cùng tăng hoặc giảm không chứng minh một chỉ số gây ra chỉ số kia.

| Trụ cột | Câu hỏi chính | Nếu thiếu trụ cột này |
| --- | --- | --- |
| **Dữ liệu** | Bằng chứng đo được là gì, có đáng tin không? | Quyết định chủ yếu dựa trên cảm giác hoặc giai thoại. |
| **Kiến thức nghiệp vụ** | Chỉ số phản ánh hoạt động nào và phục vụ quyết định gì? | Có thể tối ưu một chỉ số đẹp nhưng không mang lại giá trị. |
| **Tư duy phản biện** | Có cách giải thích khác, sai lệch hoặc bất định nào? | Dễ nhầm tương quan với nhân quả, nhầm biến động ngẫu nhiên với tác động thực. |

Ba trụ cột cần vận hành **cùng lúc**. Người phân tích dùng nghiệp vụ để hình thành giả thuyết, dữ liệu để kiểm tra giả thuyết, và tư duy phản biện để đánh giá liệu cách kiểm tra đã hợp lý hay chưa.

## 2. Từ câu hỏi kinh doanh đến kế hoạch phân tích

Giả sử quản lý sản phẩm hỏi: **“Tỷ lệ chuyển đổi tháng này giảm, có nên hoàn tác thay đổi giao diện không?”** Đây mới là điểm xuất phát, chưa phải một bài toán thống kê hoàn chỉnh.

### Bước 1: Xác định quyết định cần hỗ trợ

Hỏi rõ: người ra quyết định có những lựa chọn nào, cần quyết định vào lúc nào, hệ quả sai lầm là gì?

Trong ví dụ, các lựa chọn có thể là giữ giao diện, hoàn tác, chạy thử nghiệm có kiểm soát hoặc thu thập thêm dữ liệu. **Mục tiêu** là chọn hành động cải thiện kết quả kinh doanh, không chỉ giải thích một biểu đồ.

### Bước 2: Định nghĩa chỉ số và phạm vi

Một cách định nghĩa minh họa:

**Tỷ lệ chuyển đổi theo lượt truy cập = Số lượt truy cập có ít nhất một giao dịch thành công / Tổng lượt truy cập hợp lệ.**

Cần nói rõ “lượt truy cập” bắt đầu và kết thúc khi nào, giao dịch thành công có loại trừ giao dịch bị hủy không, tính ngày theo múi giờ nào, có lọc bot không, và khách mới/khách quay lại được gắn nhãn thế nào. Nếu bài toán cần đo tỷ lệ **người dùng mua**, mẫu số phải đổi thành số người dùng đủ điều kiện, không được trộn hai định nghĩa.

Chọn thêm các chỉ số kiểm soát phù hợp: doanh thu trên lượt truy cập, tỷ lệ hoàn tiền, thời gian tải trang, lỗi thanh toán, biên lợi nhuận hoặc khiếu nại. Một cải thiện về tỷ lệ mua không có giá trị nếu đồng thời làm tỷ lệ hoàn tiền tăng quá mạnh.

### Bước 3: Viết các giả thuyết có thể phân biệt bằng bằng chứng

Ví dụ:

- **H1 — Sự thay đổi cơ cấu người truy cập:** tỷ trọng khách mới tăng khiến tỷ lệ tổng giảm dù hiệu suất từng nhóm không giảm.
- **H2 — Trở ngại sản phẩm:** giao diện mới làm giảm khả năng hoàn tất thanh toán, nhất là trên thiết bị di động.
- **H3 — Điều kiện bên ngoài:** thay đổi chiến dịch, giá hoặc mùa vụ ảnh hưởng hành vi mua.
- **H4 — Sai lệch đo lường:** sự kiện mua thành công bị ghi nhận thiếu hoặc quy tắc xác định lượt truy cập đã thay đổi.

Mỗi giả thuyết cần một kiểm tra tương ứng. H1 cần tỷ lệ theo nhóm và trọng số nhóm; H2 cần chỉ số phễu, log lỗi và tốt nhất là thử nghiệm ngẫu nhiên; H3 cần dữ liệu kênh, giá, lịch chiến dịch; H4 cần đối chiếu log hệ thống, giao dịch và lịch phát hành.

### Bước 4: Xác định dữ liệu cần có và kiểm tra chất lượng

Một bảng phân tích tối thiểu có thể cần mã lượt truy cập, mã người dùng (nếu được phép và có sẵn), thời điểm, nhóm khách, thiết bị, nguồn truy cập, phiên bản giao diện, sự kiện mua và kết quả giao dịch. Kiểm tra khóa duy nhất, sự kiện trùng, dữ liệu thiếu, tính hợp lệ của trạng thái giao dịch, thời điểm ghi nhận và tính nhất quán giữa các hệ thống.

Đặc biệt kiểm tra **sự thay đổi của cách đo** trước và sau thời điểm tỷ lệ giảm. Khi mẫu số hoặc cách phát sự kiện đã đổi, so sánh trực tiếp có thể không còn hợp lệ.

### Bước 5: Chọn phương pháp theo câu hỏi

| Câu hỏi cần trả lời | Cách tiếp cận phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Điều gì đã xảy ra? | Thống kê mô tả, phân nhóm, biểu đồ chuỗi thời gian, kiểm tra chất lượng dữ liệu. | Mô tả không tự xác định nguyên nhân. |
| Sự khác biệt có đáng tin? | Khoảng tin cậy, kiểm định giả thuyết hoặc mô hình thống kê phù hợp với thiết kế dữ liệu. | Ý nghĩa thống kê không đồng nghĩa ý nghĩa kinh doanh. |
| Thay đổi sản phẩm có gây ra khác biệt? | A/B test ngẫu nhiên khi khả thi; thiết kế nhân quả quan sát khi không thể thử nghiệm. | Dữ liệu quan sát vẫn có nguy cơ nhiễu và thiên lệch. |
| Nhóm nào cần giải pháp khác nhau? | Phân khúc dựa trên đặc điểm, hành vi và giá trị kinh doanh. | Phải kiểm tra kích thước nhóm, tính ổn định và khả năng hành động. |
| Điều gì có thể xảy ra tiếp theo? | Dự báo theo thời gian, biến giải thích và kịch bản. | Dự báo cần đánh giá trên dữ liệu tương lai chưa dùng để huấn luyện. |

**Python** hoặc **R** hỗ trợ làm sạch, khám phá, trực quan hóa, kiểm định và xây mô hình; chúng không quyết định thay người phân tích câu hỏi nào nên hỏi. Lựa chọn công cụ dựa vào hệ thống hiện có, khả năng tái lập và kỹ năng nhóm.

### Bước 6: Đặt tiêu chí kết luận trước khi xem kết quả

Quy định trước mức thay đổi có ý nghĩa kinh doanh, khoảng thời gian theo dõi, phân khúc cần kiểm tra, các chỉ số an toàn và điều kiện ra quyết định. Việc đổi mục tiêu liên tục sau khi nhìn thấy số liệu dễ tạo ra “phát hiện” do chọn lọc kết quả.

## 3. Tình huống thực hành: khi số liệu tổng đi ngược từng nhóm

**Toàn bộ số liệu dưới đây là dữ liệu giả định để học tập**, không phải kết quả của một doanh nghiệp thực tế. Hai kỳ T1 và T2 có cùng quy tắc tính lượt truy cập; một lượt chỉ được tính là chuyển đổi tối đa một lần.

| Kỳ | Nhóm khách | Lượt truy cập hợp lệ | Lượt có chuyển đổi | Tỷ lệ chuyển đổi |
| --- | --- | ---: | ---: | ---: |
| T1 | Mới | 1.000 | 100 | 10% |
| T1 | Quay lại | 1.000 | 300 | 30% |
| **T1 — Tổng** | | **2.000** | **400** | **20%** |
| T2 | Mới | 1.800 | 216 | 12% |
| T2 | Quay lại | 200 | 70 | 35% |
| **T2 — Tổng** | | **2.000** | **286** | **14,3%** |

Tỷ lệ tổng giảm từ **20% xuống 14,3%**, tức giảm **5,7 điểm phần trăm** (giảm **28,5% tương đối** so với T1). Tuy nhiên, tỷ lệ **khách mới tăng từ 10% lên 12%** và tỷ lệ **khách quay lại tăng từ 30% lên 35%**. Làm sao cả hai nhóm đều tốt hơn nhưng số chung lại xấu đi?

### 3.1. Nhìn vào cơ cấu nhóm và mẫu số

T1 có 50% lượt từ khách mới và 50% từ khách quay lại. Sang T2, cơ cấu là **90% khách mới** và **10% khách quay lại**. Vì nhóm khách mới vốn có tỷ lệ chuyển đổi thấp hơn, tỷ trọng nhóm này tăng mạnh đã kéo tỷ lệ tổng xuống.

Tỷ lệ tổng thực chất là **trung bình có trọng số** của các tỷ lệ nhóm:

> Tỷ lệ tổng = Σ (tỷ trọng lượt của nhóm × tỷ lệ chuyển đổi của nhóm).

Áp dụng cho T2:

> 90% × 12% + 10% × 35% = **14,3%**.

Nếu **giữ cơ cấu 50%–50% của T1** nhưng dùng tỷ lệ chuyển đổi theo nhóm của T2, ta có:

> 50% × 12% + 50% × 35% = **23,5%**.

Trong phép phân rã minh họa này, thay đổi tỷ lệ **bên trong từng nhóm** đóng góp **+3,5 điểm phần trăm** so với T1 khi giữ cơ cấu cũ (23,5% − 20%). Việc thay đổi **tỷ trọng nhóm** đóng góp **−9,2 điểm phần trăm** khi dùng tỷ lệ theo nhóm của T2 (14,3% − 23,5%). Tổng hai phần bằng **−5,7 điểm phần trăm** đã quan sát.

Đây là một ví dụ của **nghịch lý Simpson**: xu hướng trong các nhóm có thể khác với xu hướng của số liệu gộp khi trọng số nhóm thay đổi. Nếu chỉ đọc tỷ lệ tổng, người phân tích có thể khuyến nghị hoàn tác giao diện dù tỷ lệ trong hai nhóm được quan sát đều tăng.

### 3.2. Dữ liệu, nghiệp vụ và phản biện đóng vai trò gì?

**Dữ liệu** cho thấy có sự giảm ở chỉ số tổng, sự tăng ở từng nhóm và thay đổi mạnh về tỷ trọng truy cập. **Nghiệp vụ** gợi ý kiểm tra xem có chiến dịch thu hút khách mới, thay đổi chính sách ghi nhận khách quay lại hoặc luồng phân phối mới hay không. **Tư duy phản biện** nhắc rằng phép phân rã chỉ giải thích về mặt số học; nó **chưa chứng minh** vì sao cơ cấu khách thay đổi hay liệu giao diện mới thực sự cải thiện chuyển đổi.

Các câu hỏi cần làm rõ trước khi ra quyết định:

- Hai kỳ có cùng độ dài, cùng ngày trong tuần, mùa vụ và điều kiện khuyến mại không?
- Nhãn “khách mới” có giữ nguyên định nghĩa và có bị ảnh hưởng bởi việc xóa cookie/đăng nhập không?
- Nhóm khách mới ở T1 và T2 có giống nhau về nguồn quảng cáo, khu vực và thiết bị không?
- Đơn hàng thành công có được ghi nhận đầy đủ từ hệ thống thanh toán không?
- Chênh lệch tỷ lệ theo nhóm có đủ chắc chắn, hay chỉ là dao động mẫu?
- Có tăng tỷ lệ hoàn tiền, chi phí thu hút khách hoặc giảm giá trị mỗi đơn không?

Với bảng trên, kết luận phù hợp là: **“Mức giảm tỷ lệ tổng đi cùng một thay đổi lớn về cơ cấu khách, trong khi tỷ lệ đo được ở từng nhóm tăng.”** Không nên khẳng định “chiến dịch là nguyên nhân duy nhất” hay “giao diện mới tốt hơn” nếu chưa có bằng chứng thêm.

### 3.3. Tái tạo phép tính bằng Python

Mã sau tạo lại **chính bộ số liệu giả định trong bảng**, kiểm tra điều kiện đếm, tính tỷ lệ theo kỳ và chuẩn hóa T2 theo cơ cấu T1.

~~~python
import pandas as pd

df = pd.DataFrame(
    [
        ("T1", "moi", 1000, 100),
        ("T1", "quay_lai", 1000, 300),
        ("T2", "moi", 1800, 216),
        ("T2", "quay_lai", 200, 70),
    ],
    columns=["ky", "nhom", "luot", "luot_chuyen_doi"],
)

# Kiểm tra các ràng buộc cơ bản trước khi tính.
assert (df["luot"] > 0).all()
assert (df["luot_chuyen_doi"] >= 0).all()
assert (df["luot_chuyen_doi"] <= df["luot"]).all()
assert not df.duplicated(["ky", "nhom"]).any()

theo_nhom = df.assign(ty_le=df["luot_chuyen_doi"] / df["luot"])
theo_ky = df.groupby("ky", as_index=True)[
    ["luot", "luot_chuyen_doi"]
].sum()
theo_ky["ty_le"] = theo_ky["luot_chuyen_doi"] / theo_ky["luot"]

t1 = theo_nhom.loc[theo_nhom["ky"] == "T1"].set_index("nhom")
t2 = theo_nhom.loc[theo_nhom["ky"] == "T2"].set_index("nhom")
trong_so_t1 = t1["luot"] / t1["luot"].sum()
ty_le_t2_chuan_hoa = (trong_so_t1 * t2["ty_le"]).sum()

print(f"T1: {theo_ky.loc['T1', 'ty_le']:.1%}")  # 20.0%
print(f"T2: {theo_ky.loc['T2', 'ty_le']:.1%}")  # 14.3%
print(f"T2 theo cơ cấu T1: {ty_le_t2_chuan_hoa:.1%}")  # 23.5%
~~~

Lưu ý: tính tỷ lệ gộp từ **tổng số lượt có chuyển đổi / tổng số lượt**, không lấy trung bình đơn giản của tỷ lệ các nhóm. Để so sánh theo thời gian một cách đáng tin, trong thực tế phải đọc dữ liệu gốc và kiểm tra quy tắc tạo lượt, thay vì mặc định mỗi dòng tổng hợp đều đầy đủ.

## 4. Khi nào có thể nói về nguyên nhân?

Từ bảng T1–T2, ta biết các đại lượng **đồng biến hoặc nghịch biến**; ta chưa biết điều gì sẽ xảy ra nếu giữ nguyên mọi yếu tố và chỉ thay giao diện. Câu hỏi phản thực tế ấy là trọng tâm của suy luận nhân quả.

Giả sử giao diện mới xuất hiện đúng lúc doanh nghiệp đổi chiến dịch marketing. Nếu tỷ lệ chuyển đổi thay đổi, cả **giao diện**, **nguồn khách**, **mùa vụ** và những yếu tố không được đo có thể tham gia tạo ra chênh lệch. So sánh trước–sau thuần túy không tách được chúng.

Khi khả thi, một **thử nghiệm A/B ngẫu nhiên** có thể so sánh phiên bản cũ và mới trên các nhóm người dùng đủ điều kiện, được phân bổ ngẫu nhiên trong cùng giai đoạn. Một thử nghiệm đáng tin cần:

1. Xác định trước **đơn vị ngẫu nhiên** (chẳng hạn người dùng), tiêu chí đủ điều kiện, chỉ số chính, chỉ số an toàn và khoảng thời gian đo.
2. Bảo đảm cách đo giống nhau giữa hai nhánh và hạn chế việc một người chuyển qua lại giữa các phiên bản.
3. Tính cỡ mẫu hoặc khả năng phát hiện mức tác động có ý nghĩa thực tế; theo dõi lỗi phân bổ và chất lượng dữ liệu.
4. Ước lượng **độ lớn tác động** cùng khoảng bất định, thay vì chỉ dựa vào một giá trị p.
5. Không liên tục chọn phân khúc, thay chỉ số hoặc dừng sớm vì vừa nhìn thấy kết quả có lợi mà không dùng phương pháp kiểm soát phù hợp.

Nếu không thể ngẫu nhiên hóa, có thể cân nhắc phương pháp quan sát như so sánh nhóm tương đồng, sai biệt-trong-sai biệt hoặc chuỗi thời gian gián đoạn khi các giả định tương ứng có cơ sở. Cần nêu rõ yếu tố nhiễu chưa quan sát, thay đổi đồng thời và các giả định chưa kiểm chứng. **Một mô hình phức tạp không tự biến dữ liệu quan sát thành bằng chứng nhân quả.**

Tương tự, một kết quả có ý nghĩa thống kê không nhất thiết đáng triển khai: quyết định còn phụ thuộc **mức tăng tuyệt đối**, số người chịu ảnh hưởng, chi phí, lợi nhuận, rủi ro và khả năng duy trì tác động.

## 5. Dùng phân tích đúng mục đích, tránh ngộ nhận phổ biến

### Khám phá dữ liệu

Khám phá bằng bảng tần suất, phân phối, biểu đồ thời gian và phân khúc giúp phát hiện vấn đề và hình thành giả thuyết. Nên ghi lại định nghĩa chỉ số, bộ lọc và thời gian trích xuất để người khác tái lập. Một ngoại lệ cần kiểm tra nguồn gốc trước khi loại bỏ: nó có thể là lỗi đo, nhưng cũng có thể là một nhóm khách thật sự quan trọng.

### Kiểm định giả thuyết

Đặt giả thuyết và mức tác động quan tâm trước khi nhìn kết quả. Chọn phép kiểm định dựa trên đơn vị quan sát, cấu trúc phụ thuộc, phân phối và thiết kế lấy mẫu. Ví dụ, nhiều lượt từ cùng một người dùng thường **không độc lập** như nhiều người dùng khác nhau; bỏ qua sự phụ thuộc có thể làm khoảng tin cậy quá hẹp.

### Phân khúc

Phân tích nhóm khách mới/quay lại, thiết bị, kênh hoặc hành vi giúp phát hiện khác biệt mà số tổng che khuất. Song, phân nhỏ quá nhiều tạo ra nhóm ít quan sát và dễ dẫn đến kết luận tình cờ. Một phân khúc có ích phải đủ rõ để xác định, tương đối ổn định và gắn với hành động kinh doanh khả thi.

### Dự báo

Dự báo giúp lập kế hoạch nguồn lực, ngân sách hoặc hàng tồn kho, nhưng **dự báo đúng trong quá khứ không bảo đảm đúng tương lai**. Cần chia dữ liệu theo thời gian, tránh đưa thông tin chỉ biết sau thời điểm dự báo vào đầu vào (rò rỉ dữ liệu), so sánh với mô hình nền đơn giản và trình bày kịch bản hoặc khoảng dự báo khi thích hợp. Thay đổi giá, chính sách hoặc sản phẩm có thể làm mô hình cũ mất hiệu lực.

### Chuyển kết quả thành khuyến nghị

Bản báo cáo ra quyết định cần trả lời: *Chuyện gì đã xảy ra? Bằng chứng mạnh đến đâu? Giả thuyết nào còn mở? Nên làm gì, vì sao, và sẽ biết quyết định đúng bằng cách nào?* Đừng biến danh sách biểu đồ thành một báo cáo không có hành động.

| Mức khẳng định | Cách viết phù hợp với ví dụ T1–T2 |
| --- | --- |
| **Quan sát được** | “Tỷ lệ tổng giảm 5,7 điểm phần trăm; tỷ trọng lượt từ khách mới tăng từ 50% lên 90%.” |
| **Giải thích có cơ sở số học** | “Thay đổi cơ cấu nhóm đủ để giải thích việc tỷ lệ tổng giảm dù tỷ lệ từng nhóm tăng trong bảng này.” |
| **Giả thuyết cần kiểm tra** | “Chiến dịch thu hút khách mới có thể góp phần làm thay đổi cơ cấu truy cập.” |
| **Khuyến nghị có điều kiện** | “Kiểm tra định nghĩa nhóm và nguồn truy cập, theo dõi chất lượng đơn hàng; đánh giá riêng tác động giao diện bằng thử nghiệm phù hợp trước khi hoàn tác.” |

Một khuyến nghị tốt còn nêu **người phụ trách**, **mốc đánh giá**, **chỉ số thành công** và **điều kiện đổi quyết định**. Ví dụ: đối chiếu log chuyển đổi với hệ thống giao dịch trước; nếu dữ liệu nhất quán, phân tích cơ cấu theo kênh và thiết bị; nếu cần kết luận về giao diện, thiết kế A/B test có chỉ số chính là tỷ lệ mua và chỉ số an toàn là lỗi thanh toán, hoàn tiền.

## 6. Bộ câu hỏi tự kiểm tra trước khi công bố kết luận

Khi rà soát một phân tích Data Analytics, có thể dùng sáu câu hỏi:

1. **Quyết định:** Ai sẽ làm gì khác đi dựa trên kết quả này? Giá trị hoặc rủi ro của quyết định là gì?
2. **Định nghĩa:** Tử số, mẫu số, đơn vị quan sát, khoảng thời gian và nhóm đủ điều kiện đã nhất quán chưa?
3. **Chất lượng:** Dữ liệu thiếu hoặc sai có tập trung ở nhóm, thời điểm hay hệ thống nào không?
4. **Diễn giải:** Có phân khúc, thay đổi cơ cấu, biến gây nhiễu, nguyên nhân ngược chiều hoặc cách giải thích khác không?
5. **Bất định:** Mức tác động, kích thước mẫu, khoảng bất định và các giả định có đủ để ra quyết định không?
6. **Hành động:** Nếu chọn một phương án, sẽ đo kết quả và phát hiện tác dụng ngoài ý muốn ra sao?

Hãy coi đây là một vòng phản biện lặp lại: câu hỏi nghiệp vụ dẫn đến phép đo; dữ liệu gợi ý kết quả; kết quả đặt ra câu hỏi mới; khuyến nghị phải quay về mục tiêu kinh doanh ban đầu.

## 7. Bài tập vận dụng

Sử dụng bảng giả định ở mục 3, trả lời **trước khi xem phần tự đối chiếu**:

1. Tỷ lệ chuyển đổi gộp của T2 giảm bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối so với T1? Hai cách diễn đạt khác nhau thế nào?
2. Nếu tỷ trọng khách mới và quay lại ở T2 vẫn là 50%–50%, tỷ lệ tổng chuẩn hóa sẽ bằng bao nhiêu? Kết quả này giúp kiểm tra điều gì?
3. Người quản lý kết luận: “Giao diện chắc chắn tốt hơn vì cả hai nhóm đều tăng tỷ lệ chuyển đổi.” Hãy chỉ ra ít nhất hai lỗ hổng lập luận.
4. Nêu ba dữ liệu bổ sung hoặc bước kiểm tra cần thực hiện trước quyết định hoàn tác giao diện.
5. Viết một khuyến nghị ngắn có đủ ba phần: **bằng chứng**, **điều chưa chắc chắn**, **hành động tiếp theo**.

### Tự đối chiếu

1. T1 = 400/2.000 = **20%**; T2 = 286/2.000 = **14,3%**. Chênh lệch tuyệt đối = **−5,7 điểm phần trăm**; chênh lệch tương đối = (14,3%/20%) − 1 = **−28,5%**. Điểm phần trăm đo hiệu số giữa hai tỷ lệ, còn phần trăm tương đối đo độ thay đổi so với mốc ban đầu.
2. Tỷ lệ chuẩn hóa = 0,5 × 12% + 0,5 × 35% = **23,5%**. Phép tính giúp tách ảnh hưởng của sự thay đổi trọng số nhóm trong ví dụ; đây không phải dự đoán chắc chắn của một kịch bản kinh doanh thật.
3. T1–T2 không phải thử nghiệm ngẫu nhiên; chiến dịch, mùa vụ, thiết bị hoặc cách đo có thể khác. Tỷ lệ trong nhóm tăng cũng có thể chứa dao động mẫu; không được suy ra tác động của giao diện.
4. Ví dụ: đối chiếu log sự kiện với giao dịch thành công; so sánh cơ cấu nguồn khách, thiết bị và ngân sách chiến dịch giữa hai kỳ; xác nhận quy tắc gắn nhãn khách mới/quay lại; thiết kế thử nghiệm A/B nếu cần suy luận về giao diện.
5. Một câu trả lời đạt yêu cầu: “Tỷ lệ tổng giảm 5,7 điểm phần trăm cùng lúc tỷ trọng lượt từ khách mới tăng từ 50% lên 90%; tỷ lệ ở cả hai nhóm đều tăng. Chưa có bằng chứng xác định giao diện hay chiến dịch là nguyên nhân. Nên xác thực dữ liệu, kiểm tra nguồn lưu lượng và đánh giá giao diện qua thử nghiệm trước khi quyết định hoàn tác.”

## Ghi nhớ

**Dữ liệu** cho biết điều gì đã được ghi nhận; **kiến thức nghiệp vụ** giúp hiểu điều đó liên quan đến mục tiêu và ràng buộc nào; **tư duy phản biện** kiểm tra liệu suy luận có vượt quá bằng chứng. Trong Data Analytics, giá trị không nằm ở việc chạy nhiều phép tính bằng Python hay R, mà ở việc đặt đúng câu hỏi, chọn đúng phép đo, nhận diện giới hạn và đề xuất một hành động có thể kiểm chứng.
