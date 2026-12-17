# Đánh giá unit economics theo khách hàng, đơn hàng hoặc giao dịch

> **Trọng tâm bài học:** Đánh giá doanh thu và chi phí trên đúng khách hàng, đơn hàng hoặc giao dịch để quyết định sản phẩm có thể tăng trưởng bền vững hay không. **Nguyên tắc cốt lõi:** Giữ nhất quán đơn vị, cohort, lớp chi phí và thời gian quan sát; đóng góp đơn vị dương không đồng nghĩa với doanh nghiệp có lãi hoặc có đủ tiền mặt.

## Mục tiêu học tập

- Chọn và mô tả đơn vị phân tích, phạm vi doanh thu, chi phí và độ chín dữ liệu phù hợp với quyết định sản phẩm.
- Tính doanh thu thuần, phần đóng góp và biên đóng góp theo đơn hàng hoặc giao dịch, không nhầm GMV với doanh thu.
- Tính CAC, đóng góp lũy kế trên khách hàng ban đầu và thời gian hoàn vốn theo đúng cohort.
- Phân biệt LTV đã quan sát với LTV dự báo, đồng thời kiểm tra các giả định giữ chân và chi phí phục vụ.
- Thiết kế quyết định mở rộng có điều kiện, kèm kịch bản biên, giới hạn trải nghiệm và nhu cầu kiểm chứng bổ sung.

Một sản phẩm tăng số người dùng, số đơn và doanh thu vẫn có thể làm doanh nghiệp thiếu tiền nhanh hơn. Để biết tăng trưởng đang tạo ra hay tiêu hao giá trị kinh tế, người làm sản phẩm cần trả lời được câu hỏi: **mỗi đơn vị hoạt động mang lại bao nhiêu doanh thu, tiêu tốn những chi phí nào và mất bao lâu để thu hồi tiền đã bỏ ra?**

Unit economics là cách phân tích doanh thu và chi phí gắn với một đơn vị hoạt động được định nghĩa rõ. Trong quản trị sản phẩm, kết quả này giúp kiểm chứng mô hình kinh doanh, chọn phân khúc, ưu tiên tính năng, lập lộ trình và quyết định mức độ mở rộng sau khi ra mắt. Đây là một góc nhìn bổ sung cho giá trị người dùng, không thay thế việc tìm đúng vấn đề và tạo trải nghiệm có ích.

Các số liệu trong bài là **tình huống học tập giả định**, không phải chuẩn ngành hay kết quả của một doanh nghiệp cụ thể. Ký hiệu `tr` nghĩa là triệu đồng; `k` nghĩa là nghìn đồng.

## 1. Chọn đơn vị phân tích trước khi tính lợi nhuận

Đơn vị phải phản ánh cách sản phẩm tạo giá trị và phát sinh chi phí. Không nên chọn mẫu số chỉ vì chỉ số trông đẹp hơn.

| Đơn vị | Phù hợp với | Câu hỏi chính | Rủi ro nếu định nghĩa thiếu |
|---|---|---|---|
| Khách hàng hoặc tài khoản trả phí | Phần mềm thuê bao, dịch vụ có mua lặp lại | Một khách hàng đóng góp bao nhiêu trong quan hệ với sản phẩm? | Lẫn người đăng ký miễn phí với người trả tiền; lẫn tài khoản doanh nghiệp với từng người dùng |
| Đơn hàng | Bán lẻ, giao nhận, thương mại điện tử | Mỗi đơn để lại bao nhiêu sau khi bán và phục vụ? | Bỏ chi phí đơn hủy, hoàn hàng hoặc trợ giá vận chuyển |
| Giao dịch | Thanh toán, nền tảng đặt dịch vụ, marketplace | Một giao dịch tạo ra bao nhiêu phí và tốn bao nhiêu để xử lý? | Dùng giá trị giao dịch thay cho doanh thu; bỏ giao dịch thất bại và gian lận |
| Đơn vị sử dụng | Sản phẩm tính phí theo dung lượng, lượt gọi hoặc tác vụ | Một đơn vị sử dụng có còn đóng góp dương khi dùng nhiều? | Chỉ nhìn khách hàng trung bình, bỏ nhóm sử dụng hạ tầng rất lớn |

Một sản phẩm thường cần nhiều lớp phân tích. Chẳng hạn, ứng dụng đặt dịch vụ có thể có đóng góp dương trên từng giao dịch nhưng chi quá nhiều để có một khách hàng mới. Ngược lại, đơn đầu tiên có thể lỗ do ưu đãi, trong khi cả quan hệ khách hàng vẫn tạo giá trị nếu có bằng chứng mua lại đủ mạnh.

### Hợp đồng định nghĩa chỉ số

Trước khi dựng bảng tính hay dashboard, ghi rõ:

- **Đơn vị:** tài khoản trả phí, người mua duy nhất, đơn đặt hay đơn hoàn tất?
- **Phạm vi:** quốc gia, phân khúc, kênh thu hút, gói giá và phiên bản sản phẩm nào?
- **Khoảng thời gian:** tháng phát sinh, tháng ghi nhận doanh thu hay nhóm khách hàng bắt đầu cùng tháng?
- **Doanh thu:** đã trừ giảm giá, hoàn tiền và các khoản thu hộ chưa?
- **Chi phí:** bao gồm những khoản nào; chi phí nào để riêng?
- **Độ chín dữ liệu:** còn đơn trong thời hạn trả hàng hoặc khách hàng chưa đủ thời gian quan sát không?

Ví dụ, “đóng góp trên đơn hoàn tất, sau khi cập nhật hoàn tiền trong 30 ngày, tại thị trường A trong tháng 6” có ý nghĩa rõ hơn “lãi mỗi đơn”. Khoảng 30 ngày ở đây chỉ là quy ước minh họa; thực tế phải bám chu kỳ hoàn trả của sản phẩm.

## 2. Tách các lớp doanh thu và chi phí

### 2.1. Doanh thu thuần không phải số tiền đi qua hệ thống

Trong ví dụ bán hàng do doanh nghiệp trực tiếp bán và chịu trách nhiệm cung cấp hàng:

```text
Doanh thu thuần = Doanh thu bán hàng trước điều chỉnh
                − Giảm giá do doanh nghiệp chịu
                − Hàng trả lại và hoàn tiền làm giảm doanh thu
```

Trong bài này, doanh thu không bao gồm VAT hoặc khoản thu hộ không thuộc doanh nghiệp. Phải thống nhất các con số đang dùng đã loại những khoản đó hay chưa.

Với nền tảng trung gian, **GMV** là tổng giá trị hàng hóa hoặc dịch vụ giao dịch qua nền tảng, không mặc nhiên là doanh thu của nền tảng. Nếu khách thanh toán 500.000 đồng và nền tảng chỉ có quyền hưởng phí 50.000 đồng, không được lấy cả 500.000 đồng làm doanh thu để đánh giá khả năng trang trải chi phí của nền tảng.

Cách ghi nhận doanh thu chính thức phụ thuộc vai trò của doanh nghiệp trong hợp đồng. Với phân tích quản trị, vẫn phải nêu rõ cầu nối từ GMV đến khoản doanh nghiệp thực sự được hưởng, đồng thời đối chiếu cách trình bày với bộ phận tài chính.

### 2.2. Biên lợi nhuận gộp và phần đóng góp trả lời hai câu hỏi khác nhau

```text
Lợi nhuận gộp = Doanh thu thuần − Giá vốn
Biên lợi nhuận gộp = Lợi nhuận gộp / Doanh thu thuần

Phần đóng góp = Doanh thu thuần − Các chi phí được đưa vào lớp phân tích
Biên đóng góp = Phần đóng góp / Doanh thu thuần
```

Giá vốn và chi phí phục vụ có thể được phân loại khác nhau giữa các doanh nghiệp. Vì vậy, không nên so sánh hai tỷ lệ chỉ dựa vào tên gọi.

Trong bài này, quy ước:

1. **Đóng góp trước thu hút:** doanh thu thuần trừ giá vốn và chi phí trực tiếp, biến đổi hoặc tránh được khi cung cấp, vận hành và hỗ trợ đơn vị đó.
2. **Đóng góp sau thu hút:** phần trên trừ thêm chi phí thu hút được xác định cho đúng đối tượng và khoảng thời gian.
3. **Kết quả sau chi phí chung:** tiếp tục trừ chi phí chung trong phạm vi đang xét.

Doanh nghiệp có thể dùng tên CM1, CM2 cho các lớp riêng, nhưng các tên đó không có một nội dung thống nhất cho mọi công ty. Luôn công bố danh sách khoản mục đi kèm.

### 2.3. Khoản chi nào cần đưa vào?

| Khoản chi | Cách xử lý để ra quyết định |
|---|---|
| Hàng hóa, nguyên vật liệu hoặc tiền phải trả bên cung cấp | Tính phần gắn với lượng đã bán hoặc đã phục vụ, có điều chỉnh thu hồi phù hợp |
| Phí xử lý thanh toán, giao nhận, hạ tầng theo mức dùng | Gắn với đơn, giao dịch hoặc lượng sử dụng gây ra chi phí |
| Hoàn trả, xử lý khiếu nại, tổn thất gian lận | Đưa vào đúng lớp chi phí hoặc điều chỉnh doanh thu; tránh tính trùng cùng một tổn thất |
| Khuyến mại do doanh nghiệp tài trợ | Trừ doanh thu hoặc ghi chi phí theo quy ước đã chọn, chỉ tính một lần |
| Hỗ trợ khách hàng | Tách phần tăng theo khối lượng khỏi năng lực cố định; có thể dùng thời gian xử lý và chi phí chuẩn để ước tính |
| Tiếp thị và bán hàng để có khách hàng mới | Tính CAC theo nhóm khách hàng; không tự động phân bổ đều cho mọi đơn |
| Phí thiết lập, triển khai ban đầu | Có thể tính vào CAC hoặc trừ một lần trong đóng góp vòng đời, nhưng không tính ở cả hai |
| Lương phát triển sản phẩm, tiền thuê văn phòng, chi phí quản lý chung | Theo dõi riêng để đánh giá toàn doanh nghiệp; không coi là không quan trọng chỉ vì chưa nằm trong đóng góp đơn vị |

Một khoản không phải lúc nào cũng cố định hoặc biến đổi tuyệt đối. Đội hỗ trợ có thể xử lý thêm một lượng đơn trong năng lực hiện có, rồi phải tuyển thêm cả một ca. Hạ tầng có thể có mức cam kết tối thiểu. Khi lập phương án mở rộng, cần mô hình hóa cả chi phí theo bậc thay vì kéo dài mãi chi phí bình quân hiện tại.

## 3. Phân tích theo đơn hàng: nhìn cả đơn thành công lẫn phần thất thoát

Giả sử một cửa hàng trực tuyến có 1.000 đơn đã giao trong một nhóm đơn đủ thời gian theo dõi hoàn trả. Sau đó, 50 đơn được hoàn tiền toàn bộ. Các khoản dưới đây không có VAT:

| Khoản mục của nhóm đơn | Số tiền |
|---|---:|
| Doanh thu theo giá trước giảm: 1.000 × 500.000 đồng | 500 tr |
| Giảm giá do cửa hàng chịu | −30 tr |
| Hoàn tiền cho 50 đơn, mỗi đơn đã trả 470.000 đồng | −23,5 tr |
| **Doanh thu thuần** | **446,5 tr** |
| Giá vốn sau khi đã tính phần hàng hoàn thu hồi được | −255 tr |
| Giao hàng và trợ giá vận chuyển cửa hàng chịu | −55 tr |
| Phí thanh toán thực chịu, sau điều chỉnh nếu có | −8,5 tr |
| Xử lý hoàn trả | −5,5 tr |
| Chi phí hỗ trợ trực tiếp | −7,5 tr |
| **Đóng góp trước thu hút** | **115 tr** |

Phép tính:

```text
Tổng chi phí trực tiếp = 255 + 55 + 8,5 + 5,5 + 7,5 = 331,5 tr
Đóng góp trước thu hút = 446,5 − 331,5 = 115 tr
Đóng góp / đơn đã giao ban đầu = 115 tr / 1.000 = 115.000 đồng
Biên đóng góp = 115 / 446,5 ≈ 25,8%
```

Nếu lấy 950 đơn không hoàn làm mẫu số, kết quả khoảng 121.053 đồng/đơn. Hai cách chia phục vụ hai câu hỏi khác nhau. Để so sánh theo thời gian, không được đổi mẫu số mà vẫn giữ cùng nhãn chỉ số.

Giả sử chi phí thu hút trong kỳ là 100 tr, có 400 khách hàng trả tiền mới được quy thuộc cho khoản chi đó; các đơn còn lại thuộc khách hàng cũ. Khi dữ liệu thu hút và chuyển đổi đã khớp đúng khoảng thời gian:

```text
CAC = 100 tr / 400 = 250.000 đồng/khách hàng mới
Đóng góp của nhóm đơn sau khoản thu hút nêu trên = 115 − 100 = 15 tr
```

Nếu còn 80 tr chi phí chung cho đúng phạm vi kỳ này, kết quả sau các khoản đang xét là `15 − 80 = −65 tr`. Vì vậy, đóng góp đơn vị dương chưa chứng minh doanh nghiệp đã có lợi nhuận.

Không được lấy `115 tr / 400` để kết luận mỗi khách hàng mới tạo 287.500 đồng đóng góp. Khoản 115 tr chứa cả đơn của khách hàng cũ. Muốn đánh giá nhóm 400 khách hàng mới, phải nối đúng đơn hàng của họ, tính cả mua lại và chi phí phục vụ theo thời gian.

### Quyết định sản phẩm từ ví dụ

- Nếu chi phí hoàn trả cao vì thông tin sản phẩm thiếu rõ ràng, cải thiện trang chi tiết có thể tăng đóng góp dù không tạo tính năng thu phí mới.
- Nếu miễn phí vận chuyển làm đơn nhỏ bị âm, có thể thử ngưỡng giỏ hàng. Cần đo cả tỷ lệ hoàn tất mua, số đơn và đóng góp tổng, không chỉ giá trị giỏ hàng.
- Nếu đơn đầu âm vì ưu đãi, kiểm chứng mua lại của nhóm nhận ưu đãi trước khi tăng ngân sách.
- Nếu tiết kiệm hỗ trợ bằng cách che lối liên hệ, chi phí trước mắt có thể giảm nhưng hoàn tiền, khiếu nại và rời bỏ có thể tăng. Phải tính toàn bộ tác động.

## 4. Phân tích theo khách hàng: nối thu hút với giá trị theo thời gian

### 4.1. CAC phải có cả tử số lẫn mẫu số đúng

**CAC**, chi phí thu hút khách hàng, được tính bằng:

```text
CAC của nhóm = Chi phí thu hút thuộc phạm vi đã chọn
             / Số khách hàng mới thực sự thu hút được trong phạm vi đó
```

Cần phân biệt:

- **CAC quảng cáo:** chỉ có tiền mua quảng cáo trong tử số.
- **CAC đầy đủ:** có thêm chi phí bán hàng, nhân sự thu hút, công cụ và khoản liên quan theo định nghĩa của doanh nghiệp.
- **CAC của một kênh:** chỉ xét khách hàng và chi phí thuộc kênh đó.
- **CAC pha trộn:** tổng chi phí thu hút chia tổng khách hàng mới, gồm cả nguồn không trả phí nếu quy ước như vậy.

Không so sánh CAC quảng cáo của một kênh với CAC đầy đủ toàn công ty rồi kết luận kênh đó tốt hơn. Cũng không dùng số tài khoản đăng ký miễn phí làm mẫu số nếu câu hỏi là chi phí có một khách hàng trả tiền.

Nếu từ khi bắt đầu tiếp cận đến khi trả tiền mất nhiều tháng, chi phí tháng này và khách mới tháng này có thể không cùng một nhóm. Hãy dùng nhóm chiến dịch hoặc khoảng chuyển đổi phù hợp, công bố cách quy thuộc và giới hạn của dữ liệu. Quy thuộc quảng cáo không tự chứng minh rằng mọi khách hàng đó đều là phần tăng thêm do quảng cáo gây ra.

### 4.2. LTV hữu ích cho quyết định phải nói rõ đang tính doanh thu hay đóng góp

**LTV**, giá trị vòng đời khách hàng, có nhiều cách định nghĩa. Để so với CAC trong bài này, dùng **LTV theo đóng góp, trước CAC**, không dùng tổng doanh thu vòng đời.

Cách trực tiếp theo nhóm khách hàng bắt đầu cùng thời điểm, gọi là cohort:

```text
Đóng góp lũy kế đến tháng T trên một khách hàng ban đầu
  = Tổng đóng góp của cohort từ tháng 1 đến tháng T
    / Số khách hàng ban đầu của cohort
```

Mẫu số giữ nguyên số khách hàng ban đầu, kể cả người đã rời bỏ. Nếu mỗi tháng chỉ chia cho người còn hoạt động, kết quả không thể hiện giá trị bình quân trên một khách hàng đã thu hút ban đầu.

Với dự báo, có thể viết:

```text
LTV trong T tháng = Σ [s_t × m_t / (1 + d)^t] − Chi phí một lần chưa tính nơi khác
```

Trong đó:

- `s_t`: xác suất một khách hàng ban đầu còn tạo đóng góp ở tháng `t`.
- `m_t`: đóng góp kỳ vọng trong tháng đó nếu khách hàng còn hoạt động, đã gồm mức sử dụng và chi phí phục vụ tương ứng.
- `d`: tỷ lệ chiết khấu theo tháng nếu sử dụng; phải khớp đơn vị thời gian.
- `T`: chân trời phân tích được công bố.

Đây là một mô hình dự báo, không phải doanh thu đã chắc chắn thu được. Nếu có tái kích hoạt hoặc nhiều trạng thái sử dụng, cần mô hình phù hợp hơn một đường giữ chân đơn giản.

### 4.3. Ví dụ thuê bao và giới hạn của công thức rút gọn

Giả sử một sản phẩm phần mềm có:

| Giả định | Giá trị |
|---|---:|
| Doanh thu thuần bình quân mỗi tài khoản trả phí mỗi tháng | 200.000 đồng |
| Chi phí phục vụ mỗi tài khoản đang trả phí mỗi tháng | 50.000 đồng |
| Đóng góp tháng trên một tài khoản đang trả phí | 150.000 đồng |
| CAC đầy đủ | 600.000 đồng |
| Chi phí thiết lập một lần, chưa nằm trong CAC | 120.000 đồng |
| Tỷ lệ rời bỏ tài khoản hàng tháng | 5% |

Giả định bổ sung: mọi khách hàng đóng góp tháng đầu, sau mỗi tháng có 5% tài khoản còn lại rời bỏ; không có nâng gói, hạ gói, tái kích hoạt hoặc thay đổi giá và chi phí; chưa chiết khấu dòng đóng góp.

Khi đó, tuổi thọ kỳ vọng theo mô hình đơn giản là `1 / 5% = 20 tháng`. Với cùng các giả định:

```text
LTV đóng góp trước CAC = 150.000 / 5% − 120.000
                      = 2.880.000 đồng
LTV / CAC = 2.880.000 / 600.000 = 4,8
Đóng góp vòng đời sau CAC = 2.880.000 − 600.000 = 2.280.000 đồng
```

Tỷ lệ 4,8 không tự động là “đạt chuẩn”. Nó có thể thay đổi mạnh nếu tỷ lệ rời bỏ tăng, khách mới sử dụng hạ tầng nhiều hơn hoặc chi phí bán hàng đang bị bỏ sót. Doanh nghiệp còn phải xét mức tin cậy của dự báo, tốc độ thu hồi tiền, nguồn vốn và chi phí chung.

Công thức `đóng góp tháng / tỷ lệ rời bỏ tháng` chỉ là xấp xỉ phù hợp khi các giả định ổn định nêu trên hợp lý. Không dùng tỷ lệ rời bỏ doanh thu âm nhờ khách cũ nâng gói để suy ra tuổi thọ âm hoặc LTV vô hạn. Cần mô hình hóa riêng số tài khoản còn lại, doanh thu mỗi tài khoản và chi phí tương ứng.

Nếu chỉ xét 12 tháng của ví dụ:

```text
LTV 12 tháng trước CAC
  = 150.000 × (1 − 0,95^12) / 0,05 − 120.000
  ≈ 1.258.920 đồng
```

Con số này thấp hơn 2.880.000 đồng vì không bao gồm phần đóng góp sau tháng 12. Gắn nhãn “LTV 12 tháng dự báo” giúp người đọc không nhầm với giá trị vòng đời đầy đủ hoặc số đã quan sát.

### 4.4. Thời gian hoàn vốn thu hút

**CAC payback** là thời gian đóng góp lũy kế bù được chi phí thu hút theo định nghĩa đã công bố. Khi có chi phí thiết lập ngoài CAC, nên tính thêm thời gian thu hồi cả hai khoản.

Trong ví dụ, số cần bù ban đầu là `600.000 + 120.000 = 720.000 đồng` trên một khách hàng ban đầu.

Nếu bỏ qua rời bỏ, phép chia nhanh cho kết quả `720.000 / 150.000 = 4,8 tháng`. Nhưng với tỷ lệ rời bỏ 5% mỗi tháng, đóng góp kỳ vọng lũy kế trên một khách hàng ban đầu là:

```text
Sau n tháng = 150.000 × (1 − 0,95^n) / 0,05
Sau 5 tháng ≈ 678.657 đồng, chưa bù đủ 720.000 đồng
Sau 6 tháng ≈ 794.724 đồng, đã bù đủ 720.000 đồng
```

Theo mô hình kỳ vọng này, cohort hoàn vốn vào tháng 6, không phải ngay sau 4,8 tháng. Đây là thời gian thu hồi chi phí thu hút và thiết lập bằng đóng góp, chưa phải thời điểm hoàn vốn toàn doanh nghiệp. Với dữ liệu thực, dùng đóng góp lũy kế đã quan sát; nếu chưa cắt ngưỡng, ghi “chưa hoàn vốn” thay vì công bố một tháng dự báo như kết quả đã xảy ra.

## 5. Phân tích theo giao dịch: tách GMV, phí được hưởng và chi phí xử lý

Giả sử một nền tảng trung gian có 10.000 giao dịch thành công, mỗi giao dịch bình quân 100.000 đồng. GMV là 1 tỷ đồng. Nền tảng hưởng phí 10% và chịu các khoản sau:

| Khoản mục | Số tiền |
|---|---:|
| Phí được hưởng: 10% × 1 tỷ đồng | 100 tr |
| Ưu đãi do nền tảng tài trợ, quy ước trừ doanh thu | −15 tr |
| **Doanh thu thuần của nền tảng trong ví dụ** | **85 tr** |
| Phí xử lý thanh toán | −20 tr |
| Trợ giá thực hiện dịch vụ | −10 tr |
| Tổn thất gian lận thực chịu, chưa tính trong hoàn tiền hoặc khoản khác | −5 tr |
| Hỗ trợ trực tiếp | −8 tr |
| Chi phí của 2.000 lần giao dịch thất bại: 1.500 đồng/lần | −3 tr |
| **Đóng góp trước thu hút** | **39 tr** |

```text
Đóng góp / giao dịch thành công = 39 tr / 10.000 = 3.900 đồng
Tỷ lệ phí trước ưu đãi = 100 tr / 1.000 tr = 10%
Tỷ lệ doanh thu sau ưu đãi trên GMV = 85 tr / 1.000 tr = 8,5%
Đóng góp / GMV = 39 tr / 1.000 tr = 3,9%
Biên đóng góp trên doanh thu thuần = 39 / 85 ≈ 45,9%
```

Các tỷ lệ trên có mẫu số khác nhau. Gọi chung tất cả là “margin” sẽ khiến người đọc hiểu sai. Giao dịch thất bại không tạo GMV thành công nhưng vẫn có chi phí, vì vậy không được bỏ khỏi phân tích.

Một thay đổi tăng tỷ lệ giao dịch thành công có thể tạo thêm doanh thu và giảm chi phí lãng phí trên mỗi giao dịch thành công. Tuy nhiên, không được giảm kiểm soát rủi ro chỉ để tỷ lệ thành công tăng. Gian lận hoặc khoản bồi hoàn có thể xuất hiện muộn hơn.

Với nền tảng hai phía, cần thêm góc nhìn người mua và bên cung cấp:

- Chi phí thu hút một người mua không giống chi phí thu hút một bên cung cấp.
- Một giao dịch có thể dùng năng lực của cả hai phía, nhưng không được ghi toàn bộ cùng một khoản khuyến mại vào cả hai bảng rồi cộng lại.
- Mật độ cung, mức độ sẵn có và thời gian chờ có thể ảnh hưởng cả tỷ lệ giao dịch thành công lẫn chi phí trợ giá.
- Việc tăng tỷ lệ phí phải được đánh giá cùng hành vi rời nền tảng, giá người dùng chịu và mức tham gia của bên cung cấp.

## 6. Đừng để số bình quân che mất phân khúc đang lỗ

Tách ít nhất những chiều có thể làm thay đổi quyết định:

- Khách mới và khách mua lại.
- Kênh tự nhiên và từng nhóm kênh trả phí.
- Gói miễn phí, gói thấp và gói cao.
- Giỏ hàng nhỏ và lớn; nhóm có tỷ lệ hoàn trả khác nhau.
- Thị trường có mật độ cao và thị trường mới.
- Khách hàng dùng ít và nhóm dùng hạ tầng rất nhiều.
- Cohort trước và sau thay đổi giá, ưu đãi hoặc trải nghiệm sản phẩm.

Ví dụ minh họa:

| Phân khúc đơn hàng | Số đơn | Đóng góp/đơn trước thu hút | Tổng đóng góp |
|---|---:|---:|---:|
| Giỏ hàng lớn, giao gần | 700 | 60.000 đồng | 42 tr |
| Giỏ hàng nhỏ, giao xa | 300 | −20.000 đồng | −6 tr |
| **Toàn bộ** | **1.000** | **36.000 đồng** | **36 tr** |

Mức bình quân 36.000 đồng che đi phân khúc âm. Nếu chiến dịch mở rộng chủ yếu kéo thêm nhóm giỏ nhỏ, giao xa, tổng đóng góp có thể xấu đi dù số đơn tăng.

Điều này không có nghĩa phải loại bỏ ngay phân khúc âm. Có thể cần thay đổi ngưỡng miễn phí giao hàng, cách gom đơn, phạm vi phục vụ hoặc giá trị gói dịch vụ. Nếu giữ phân khúc vì mục tiêu chiến lược hay hiệu ứng mạng lưới, hãy ghi rõ mức trợ giá tối đa, giả thuyết cần kiểm chứng và thời điểm xem xét lại. Không dùng “để tăng trưởng” làm lý do không giới hạn.

Khi tổng hợp, dùng trọng số đúng. Đóng góp bình quân theo đơn bằng tổng đóng góp chia tổng đơn, không phải trung bình đơn giản của các mức đóng góp phân khúc khi số đơn khác nhau.

## 7. Phân biệt lãi đơn vị, điểm hòa vốn và dòng tiền

### Điểm hòa vốn theo khối lượng

Trong mô hình đơn giản, nếu phần đóng góp trên một đơn vị ổn định:

```text
Số đơn vị hòa vốn = Chi phí cố định của kỳ / Đóng góp mỗi đơn vị
```

Ví dụ riêng: đóng góp 40.000 đồng/đơn và chi phí cố định 200 tr/tháng dẫn tới `200 tr / 40.000 = 5.000 đơn/tháng` để hòa vốn trong phạm vi mô hình. Công thức chỉ có ý nghĩa khi:

- 40.000 đồng đã trừ các chi phí biến đổi đang xét; nếu chi phí thu hút tăng theo đơn mà chưa tính, phải bổ sung.
- Cơ cấu đơn và đóng góp không đổi đáng kể khi tăng khối lượng.
- Chi phí cố định chưa tăng sang bậc mới.
- Không còn khoản chi quan trọng ngoài phạm vi bị bỏ quên.

Nếu đóng góp biên trên đơn tăng thêm là số âm, tăng số đơn cùng cấu trúc đó không giúp bù chi phí cố định. Tuy nhiên, vẫn cần phân biệt đóng góp bình quân hiện tại với đóng góp của đơn tăng thêm: chi phí vận hành và cơ cấu khách mới có thể khác.

### Lợi nhuận khác tiền mặt

Khách trả thuê bao năm trước có thể tạo tiền vào sớm, trong khi doanh thu và chi phí phục vụ trải qua nhiều tháng. Doanh nghiệp bán hàng có thể phải mua tồn kho trước khi có đơn hoặc chờ đối tác thanh toán. Các trường hợp đó làm dòng tiền khác thời điểm ghi nhận đóng góp.

Một kế hoạch tăng trưởng nên có hai bảng nối được với nhau:

1. Bảng đóng góp, CAC và giá trị khách hàng theo thời gian.
2. Lịch tiền vào, tiền ra, nhu cầu vốn lưu động và dự phòng.

LTV dự báo cao không thanh toán được hóa đơn đến hạn hôm nay. Khi thời gian thu hồi kéo dài, phải đối chiếu với nguồn tiền thực có thay vì chỉ nhìn tỷ lệ LTV/CAC.

## 8. Biến unit economics thành giả thuyết sản phẩm có thể kiểm chứng

Mỗi sáng kiến cần nối thay đổi sản phẩm với một cơ chế kinh tế cụ thể:

```mermaid
flowchart TD
    A["Thay đổi sản phẩm và giả thuyết tác động"] --> B["Chốt đơn vị, cohort và lớp chi phí"]
    B --> C["Đo thay đổi hành vi và chi phí phục vụ"]
    C --> D["Tính doanh thu thuần và phần đóng góp"]
    D --> E["Đối chiếu tổng giá trị, giữ chân và thời gian thu hồi"]
    E --> F{"Dữ liệu đủ chín và đạt điều kiện đã đặt?"}
    F -->|Có| G["Mở rộng có giới hạn và tiếp tục theo dõi"]
    F -->|Chưa đủ bằng chứng| H["Chờ chi phí muộn hoặc kiểm chứng bổ sung"]
    F -->|Không đạt| I["Sửa thiết kế hoặc dừng phương án"]
    H --> C
```

Sơ đồ giữ nguyên chuỗi nhân quả từ thay đổi sản phẩm đến hành vi, doanh thu, chi phí và kết quả tổng. Nhánh chờ dữ liệu ngăn việc coi hoàn trả chưa xuất hiện hoặc mua lại dự báo là lợi ích đã chắc chắn có.

Ví dụ:

| Sáng kiến | Cơ chế kỳ vọng | Chỉ số cần đo cùng nhau |
|---|---|---|
| Hướng dẫn bắt đầu rõ hơn | Khách đạt giá trị sớm, ít cần hỗ trợ, giữ chân tốt hơn | Tỷ lệ đạt hành vi có giá trị, phút hỗ trợ, giữ chân và đóng góp cohort |
| Cải thiện độ chính xác mô tả hàng hóa | Giảm đặt nhầm và hoàn trả | Chuyển đổi, tỷ lệ hoàn, doanh thu sau hoàn và đóng góp/đơn |
| Giới hạn hợp lý tài nguyên ở gói thấp | Giảm chi phí phục vụ nhóm dùng lớn | Chi phí sử dụng, nâng gói, rời bỏ và khiếu nại |
| Tăng độ tin cậy thanh toán | Tăng giao dịch hợp lệ thành công | Thành công, phí trên lần thử, gian lận và đóng góp/giao dịch |
| Ưu đãi mua lại có mục tiêu | Tạo thêm đơn thực sự thay vì giảm giá cho người vốn sẽ mua | Số đơn tăng thêm, đóng góp tăng thêm, tần suất và tổng chi ưu đãi |

### Ví dụ khuyến mại nhìn tốt ở doanh thu nhưng xấu ở đóng góp

Một phương án có 1.000 đơn, đóng góp 40.000 đồng/đơn, tổng 40 tr. Ưu đãi mới do doanh nghiệp chịu làm đóng góp giảm còn 20.000 đồng/đơn. Nếu số đơn tăng 60% lên 1.600 và mọi chi phí khác trên đơn không đổi:

```text
Đóng góp mới = 1.600 × 20.000 = 32 tr
Thay đổi đóng góp = 32 − 40 = −8 tr
```

Số đơn tăng nhưng đóng góp kỳ này giảm 20%. Để giữ nguyên 40 tr, cần 2.000 đơn, tức tăng 100%, chưa tính chi phí cố định có thể phát sinh thêm. Nếu kỳ vọng ưu đãi tạo mua lại, phải theo dõi cohort nhận ưu đãi và nhóm so sánh đủ lâu; không coi mua lại dự báo là phần bù đã có.

### Cách tổ chức kiểm chứng

1. Viết cơ chế tác động, công thức đóng góp và các khoản có thể tăng ngược chiều.
2. Chọn nhóm so sánh phù hợp. Nếu có thể, dùng thử nghiệm ngẫu nhiên để đo phần thay đổi do sáng kiến gây ra.
3. Đặt trước chỉ số chính, các giới hạn bảo vệ trải nghiệm và thời gian chờ chi phí phát sinh muộn.
4. Đo cả tổng đóng góp lẫn đóng góp đơn vị. Một phương án giảm nhẹ đóng góp/đơn vẫn có thể tăng tổng đóng góp nếu tạo đủ đơn thực sự tăng thêm.
5. Kiểm tra phân khúc và độ bất định. Không mở rộng toàn bộ từ một mẫu nhỏ hoặc một đợt ưu đãi ngắn.
6. Sau ra mắt, tiếp tục kiểm tra xem giữ chân, chi phí hỗ trợ và gian lận có đi đúng giả định hay không.

Với mạng lưới hai phía, một nhóm thử nghiệm có thể ảnh hưởng nhóm còn lại qua nguồn cung chung. Khi đó cần thiết kế nhóm theo khu vực, thời gian hoặc cụm phù hợp và đánh giá nguy cơ giao thoa, thay vì mặc định mọi thử nghiệm theo người dùng đều độc lập.

## 9. Dựng mô hình đủ tin cậy để ưu tiên lộ trình

### Bước 1: Nối nguồn dữ liệu theo đúng cấp độ

Cần tối thiểu dữ liệu doanh thu hoặc hóa đơn, thanh toán, giảm giá, hoàn tiền, chi phí phục vụ, chi phí thu hút và định danh khách hàng. Với từng nguồn, ghi rõ một dòng biểu diễn khách hàng, đơn, dòng hàng, lần thanh toán hay lần thử giao dịch.

Một đơn có thể có nhiều dòng hàng và nhiều lần hoàn tiền. Nếu nối trực tiếp hai bảng nhiều dòng theo mã đơn, doanh thu hoặc chi phí có thể bị nhân lên. Hãy tổng hợp từng nguồn về cùng đơn vị trước khi nối và đối chiếu tổng trước, sau thao tác.

### Bước 2: Tách số đã quan sát, ước tính và giả định

| Loại dữ liệu | Ví dụ | Cách trình bày |
|---|---|---|
| Đã quan sát | Phí thanh toán đã đối soát | Kèm kỳ dữ liệu và nguồn |
| Ước tính từ vận hành | Chi phí hỗ trợ dựa trên phút xử lý | Nêu đơn giá, cách phân bổ và sai số có thể có |
| Dự báo | Giữ chân tháng 12 của cohort mới có 2 tháng dữ liệu | Ghi rõ mô hình, chân trời dự báo và kịch bản |

Không tô cùng một màu chắc chắn cho cả ba loại. Cohort mới chưa đủ thời gian không thể so trực tiếp LTV đã quan sát với cohort cũ có nhiều tháng hoạt động.

### Bước 3: Kiểm tra độ nhạy thay vì chốt một con số đẹp

Giữ mô hình thuê bao ở phần trước, thay từng yếu tố một và giữ các yếu tố còn lại không đổi:

| Kịch bản giả định | LTV trước CAC, sau thiết lập | CAC | LTV/CAC |
|---|---:|---:|---:|
| Cơ sở: đóng góp 150k/tháng, rời bỏ 5% | 2.880k | 600k | 4,80 |
| CAC tăng lên 900k | 2.880k | 900k | 3,20 |
| Đóng góp giảm còn 100k/tháng | 1.880k | 600k | ≈3,13 |
| Rời bỏ tăng lên 10%/tháng | 1.380k | 600k | 2,30 |

Bảng này giúp xác định giả định nào làm thay đổi quyết định. Trong thực tế các biến có thể đi cùng nhau: tăng giá vừa tăng doanh thu vừa ảnh hưởng giữ chân; mở kênh mới vừa tăng CAC vừa đổi chất lượng khách hàng. Do đó, sau kiểm tra từng biến, cần thêm kịch bản kết hợp hợp lý.

### Bước 4: Chuyển thành quyết định có điều kiện

Một đề xuất ưu tiên nên trả lời ngắn gọn:

- Vấn đề của phân khúc nào đang làm giảm giá trị người dùng và đóng góp?
- Bằng chứng nào đã có, giả định nào còn yếu?
- Sáng kiến dự kiến tác động vào biến nào, trong khoảng nào?
- Cần đầu tư bao nhiêu và bao lâu mới quan sát được kết quả?
- Điều kiện để mở rộng, sửa hướng hoặc dừng là gì?

Không cần một ngưỡng LTV/CAC chung cho mọi sản phẩm. Điều kiện chấp nhận phải dựa trên mô hình kinh doanh, mức rủi ro, tốc độ thu hồi tiền và khả năng tài trợ tăng trưởng của doanh nghiệp cụ thể.

## 10. Sản phẩm mẫu: bản ghi quyết định mở rộng một cohort

### Bối cảnh và dữ kiện đầu vào

Một dịch vụ đặt hàng muốn quyết định có mở rộng kênh thu hút A hay không. Sau 90 ngày, nhóm 300 khách hàng trả tiền mới đã đủ thời gian xử lý các hoàn trả liên quan. Dữ liệu giả định của đúng nhóm này:

- Chi phí thu hút đầy đủ của kênh A: 90 tr.
- Tổng số đơn: 900, gồm cả mua đầu tiên và mua lại.
- Doanh thu trước giảm giá và hoàn tiền, không có VAT: 270 tr.
- Giảm giá do dịch vụ chịu: 18 tr.
- Hoàn tiền làm giảm doanh thu: 12 tr.
- Tổng giá vốn và chi phí phục vụ trực tiếp: 165 tr. Khoản này đã bao gồm chi phí xử lý hoàn trả, không chứa 12 tr hoàn tiền và không chứa chi phí thu hút.
- Không có chi phí thiết lập riêng. Chưa tính chi phí cố định và chưa có dữ liệu sau ngày 90.

Nhóm sản phẩm cần trả lời đầy đủ năm câu hỏi sau trước khi lập quyết định:

1. Doanh thu thuần, đóng góp trước thu hút và đóng góp trên một đơn.
2. CAC và đóng góp 90 ngày trên một khách hàng ban đầu, trước CAC.
3. Nhóm khách hàng đã hoàn vốn thu hút trong 90 ngày chưa? Còn thiếu bao nhiêu trên mỗi khách hàng ban đầu?
4. Với mức đóng góp/đơn không đổi và không có chi phí mới, cần thêm bình quân bao nhiêu đơn trên một khách hàng ban đầu để bù phần thiếu?
5. Có đủ bằng chứng để khẳng định mở rộng ngay là phương án tốt không? Cần kiểm chứng thêm điều gì?

### Sản phẩm đầu ra: kết quả tính và bản ghi quyết định

```text
Doanh thu thuần = 270 − 18 − 12 = 240 tr
Đóng góp trước thu hút = 240 − 165 = 75 tr
Đóng góp / đơn = 75 tr / 900 ≈ 83.333 đồng

CAC = 90 tr / 300 = 300.000 đồng
Đóng góp 90 ngày trước CAC / khách ban đầu
  = 75 tr / 300 = 250.000 đồng

Đóng góp sau thu hút của cohort = 75 − 90 = −15 tr
Phần còn thiếu / khách ban đầu = 15 tr / 300 = 50.000 đồng
Số đơn tăng thêm bình quân cần có = 50.000 / (75 tr / 900) = 0,6 đơn
```

Cohort chưa hoàn vốn thu hút trong 90 ngày. Cần thêm tổng cộng 180 đơn có cùng mức đóng góp bình quân để bù phần thiếu 15 tr. Bình quân 0,6 đơn không có nghĩa từng khách hàng đặt được một phần đơn; một số người có thể mua lại nhiều lần trong khi số khác không quay lại.

Không thể gọi 250.000 đồng là LTV đầy đủ vì chỉ quan sát 90 ngày. Cũng chưa thể kết luận 180 đơn sẽ tự xuất hiện mà không cần chi thêm. Trước khi mở rộng cần kiểm chứng:

- Khả năng mua lại sau ngày 90 và chi phí để tạo mua lại.
- CAC của lượng khách tăng thêm khi tăng ngân sách kênh A.
- Chất lượng cohort mới so với nhóm đã đo.
- Mức đóng góp khi cơ cấu đơn hoặc chi phí vận hành thay đổi.
- Thời gian dự kiến thu hồi phần thiếu và khả năng đáp ứng tiền mặt.

Một quyết định hợp lý có thể là thử tăng ngân sách trong phạm vi giới hạn đã thống nhất, theo dõi cohort mới và đặt điều kiện dừng. Đây là phương án cần kiểm chứng, không phải kết luận rằng kênh A chắc chắn tốt hoặc chắc chắn nên bỏ.

### Bản ghi quyết định hoàn chỉnh

| Trường | Nội dung chốt trong bản ghi |
|---|---|
| Đơn vị và phạm vi | Cohort 300 khách hàng trả tiền mới từ kênh A; 900 đơn thuộc đúng cohort; quan sát 90 ngày; hoàn trả liên quan đã được xử lý |
| Quy ước tính | Doanh thu không có VAT; hoàn tiền chỉ giảm doanh thu một lần; chi phí phục vụ 165 tr đã gồm xử lý hoàn trả; CAC đứng riêng |
| Kết quả kinh tế | Đóng góp trước CAC 75 tr; tổng chi phí thu hút 90 tr; thiếu 15 tr để hoàn vốn thu hút; chưa trừ chi phí cố định |
| Trạng thái bằng chứng | 250.000 đồng/khách là đóng góp quan sát 90 ngày, không phải LTV đầy đủ; chưa có dữ liệu sau ngày 90 |
| Quyết định hiện tại | Chưa có căn cứ để mở rộng toàn kênh ngay; đề xuất thử tăng có giới hạn, chỉ triển khai khi ngân sách và tiêu chí dừng được phê duyệt |
| Điều cần kiểm chứng | CAC của phần ngân sách tăng thêm, đóng góp cohort mới, mua lại sau ngày 90 và tiền mặt cần tài trợ trong thời gian chờ hoàn vốn |
| Bằng chứng để xem xét lại | Bảng đóng góp cohort cập nhật, dữ liệu hoàn trả đã chín, so sánh chất lượng khách mới và lịch tiền vào/ra của phương án thử |
| Giới hạn kết luận | 180 đơn tăng thêm chỉ là số đơn tương đương theo mức đóng góp hiện tại; chưa chứng minh có thể tạo được số đơn đó mà không chi thêm |

**Ba điểm phân tích thiết kế:**

1. **Nối đúng cohort thay vì lấy bình quân toàn kênh.** Giữ mẫu số 300 khách ban đầu giúp khoản 90 tr thu hút được so với đúng giá trị tạo ra, kể cả người không quay lại.
2. **Tách cửa sổ quan sát khỏi vòng đời.** Nhãn 90 ngày ngăn việc trình bày phần mua lại tương lai như đã thu được, đồng thời cho thấy cần chờ hoặc thử nghiệm thêm ở đâu.
3. **Ghi quyết định có điều kiện thay vì dùng một ngưỡng tỷ lệ chung.** Cohort còn thiếu tiền thu hồi, nhưng dữ liệu chưa chứng minh kênh chắc chắn xấu; thí điểm có giới hạn giúp kiểm chứng CAC tăng thêm mà không mặc định kết quả cũ sẽ giữ nguyên.

**Nhánh ngoại lệ và quy tắc xử lý:** Nếu phát hiện hoàn trả chưa được chốt, rút lại nhãn “đủ thời gian xử lý”, chuyển bản ghi sang “chờ đối soát” và tính lại doanh thu thuần cùng chi phí phục vụ trước khi xét mở rộng. Ở trường hợp biên độc lập, nếu một cohort không phát sinh đơn nào trong cửa sổ quan sát nhưng vẫn tốn chi phí thu hút, ghi nhận khoản chi đã phát sinh và để chỉ số trên đơn là “không xác định” vì mẫu số bằng 0. Không thay mẫu số bằng 1 hoặc bỏ cohort khỏi báo cáo. Ngược lại, khi đã có đơn giao rồi bị hoàn tiền toàn bộ, mẫu số “đơn đã giao ban đầu” vẫn giữ nguyên; không tự đổi sang số đơn không hoàn.

| Điều kiện | Hành động | Lý do |
|---|---|---|
| Dữ liệu 90 ngày đã chín, còn thiếu 15 tr như ví dụ | Giữ kết luận chưa hoàn vốn; chỉ đề xuất thí điểm có ngân sách giới hạn | Chưa có bằng chứng cho 180 đơn tương đương còn thiếu |
| Hoàn trả còn mở hoặc nối dữ liệu làm nhân số đơn | Tạm dừng quyết định; đối soát và phát hành lại bản tính | Số đẹp hơn không bù được sai định nghĩa hoặc sai dữ liệu |
| Thí điểm về sau làm CAC tăng thêm hoặc thời gian thu hồi vượt khả năng tiền mặt | Sửa quy mô hoặc dừng theo điều kiện đã duyệt, không tự động mở rộng | Kinh tế của phần tăng thêm có thể khác cohort ban đầu |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy doanh thu vòng đời chia CAC | Bỏ chi phí phục vụ khách hàng | Dùng LTV theo đóng góp và nêu khoản đã trừ |
| Chỉ tính giao dịch thành công | Bỏ chi phí thử lại, thất bại và rủi ro muộn | Kết nối toàn bộ lần thử và tổn thất với phạm vi phân tích |
| Tính ưu đãi hai lần | Vừa giảm doanh thu, vừa tăng chi phí cùng khoản | Chọn một vị trí ghi nhận: đã trừ ưu đãi 10 tr ở doanh thu thì không trừ lại 10 tr ở chi phí; đối soát theo mã khoản chi |
| Tính toàn bộ tiền của người mua là doanh thu nền tảng | Phóng đại khả năng trang trải chi phí | Tách GMV, phí, khoản trả đối tác và doanh thu được hưởng |
| CAC bình quân giảm nên cho rằng tăng ngân sách sẽ rẻ | Kênh tăng thêm có thể đắt hơn phần đang chạy | Tách chi phí, khách mới và đóng góp cohort của phần ngân sách tăng thêm; so với cohort đang chạy trước khi mở rộng tiếp |
| LTV cao từ cohort còn quá mới | Phần lớn giá trị nằm ở giả định chưa kiểm chứng | Ghi riêng đóng góp đã quan sát đến tháng hiện tại, phần dự báo và kịch bản giữ chân xấu hơn; chưa gọi dự báo là số đã đạt |
| Tối ưu tỷ lệ mà bỏ tổng giá trị | Biên cao hơn nhưng khối lượng giảm mạnh | Đọc cả đóng góp tuyệt đối, tỷ lệ và trải nghiệm |
| Đóng góp dương nên kết luận có lãi và đủ tiền | Chưa tính chi phí chung hoặc thời điểm thu chi | Nối với báo cáo kết quả và kế hoạch dòng tiền |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu. Mọi số liệu là giả định học tập, đã loại VAT và khoản thu hộ; chỉ tính các khoản được nêu, không ngầm xem kết quả là lợi nhuận toàn doanh nghiệp.

### Bài 1. Chuẩn hóa đóng góp theo đơn hàng

Một cửa hàng có 800 đơn đã giao ban đầu trong tháng; mọi hoàn trả liên quan đã chốt. Doanh thu trước điều chỉnh là 320 tr, giảm giá do cửa hàng chịu 16 tr, hoàn tiền làm giảm doanh thu 9 tr. Giá vốn và toàn bộ chi phí phục vụ trực tiếp là 220 tr, không chứa hai khoản điều chỉnh doanh thu trên, CAC hoặc chi phí chung.

**Đầu ra:** Tính doanh thu thuần, đóng góp trước thu hút, đóng góp trên một đơn đã giao ban đầu và biên đóng góp trên doanh thu thuần. Viết một nhãn chỉ số đủ đơn vị, thời gian và lớp chi phí; nêu một điều chưa thể kết luận từ kết quả.

### Bài 2. Tính giao dịch thất bại và xử lý mẫu số bằng không

Một nền tảng trung gian có 4.000 giao dịch thành công trong tháng, mỗi giao dịch bình quân 200.000 đồng; nền tảng hưởng phí 8% GMV. Ưu đãi nền tảng chịu là 4 tr, quy ước trừ doanh thu. Chi phí thanh toán là 12 tr, hỗ trợ 5 tr, tổn thất gian lận thực chịu 3 tr; không khoản nào đã tính trong ưu đãi. Ngoài ra có 1.000 lần giao dịch thất bại, tốn 2.000 đồng/lần, chưa nằm trong ba khoản chi phí trên. Chưa tính thu hút hay chi phí cố định.

**Đầu ra:** Lập cầu nối GMV → phí → doanh thu thuần → đóng góp; tính đóng góp trên một giao dịch thành công. Xử lý thêm trường hợp biên độc lập: tháng khác chỉ có 1.000 lần thất bại với cùng chi phí/lần, không có giao dịch thành công, doanh thu hay chi phí nào khác. Nêu đóng góp tổng và cách hiển thị chỉ số trên giao dịch thành công khi đó.

### Bài 3. Đánh giá hoàn vốn của cohort quan sát bốn tháng

Một dịch vụ có cohort 120 tài khoản trả tiền mới, tổng chi phí thu hút đầy đủ của cohort là 48 tr. Đóng góp trước CAC của toàn cohort lần lượt trong tháng 1–4 là 12 tr, 10 tr, 8 tr và 6 tr. Đây là số thực tế đã quan sát và đã gồm tác động rời bỏ. Có thêm 6 tr thiết lập một lần ở thời điểm thu hút, chưa nằm trong CAC hoặc đóng góp tháng. Không có dữ liệu sau tháng 4.

**Đầu ra:** Tính CAC/khách, đóng góp bốn tháng trước CAC nhưng sau thiết lập trên một khách ban đầu, số còn thiếu để thu hồi cả CAC và thiết lập. Kết luận trạng thái hoàn vốn ở cuối tháng 4 và giải thích vì sao không chia đóng góp cho số khách còn hoạt động hoặc gọi kết quả là LTV đầy đủ.

### Bài 4. Thiết kế quyết định ưu tiên có giới hạn bảo vệ

Một nhóm chỉ được thử một phương án trong tháng tới. Kịch bản cơ sở là 1.000 đơn với đóng góp trước chi phí triển khai 40.000 đồng/đơn. Kịch bản A dự báo 1.300 đơn với 28.000 đồng/đơn, chi phí triển khai một lần 6 tr. Kịch bản B dự báo 1.080 đơn với 42.000 đồng/đơn, chi phí triển khai một lần 4 tr. Các mức đóng góp đã trừ giảm giá, hoàn tiền và mọi chi phí trực tiếp cùng phạm vi; không có khác biệt chi phí thu hút hay chi phí cố định giữa các phương án ngoài phí triển khai đã nêu. Chỉ đánh giá tháng đầu, không giả định lợi ích tháng sau.

Giới hạn do nhóm đặt trước: giữ chân 30 ngày không thấp hơn nhóm so sánh quá 2 điểm phần trăm; tỷ lệ hoàn tiền không cao hơn quá 1 điểm phần trăm. Số đơn của A và B là dự báo, chưa phải kết quả thử nghiệm.

**Đầu ra:** Tính tổng đóng góp tháng đầu sau phí triển khai và phần thay đổi so cơ sở của A, B; chọn phương án đáng thử hơn theo dữ kiện. Viết bản quy tắc ngắn gồm chỉ số chính, nhóm so sánh, hai giới hạn bảo vệ và hành động nếu dữ liệu hoàn tiền chưa chín hoặc phương án vi phạm giới hạn. Nêu điều kiện cần trước khi kết luận mở rộng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Doanh thu thuần = 320 − 16 − 9 = **295 tr**. Đóng góp trước thu hút = 295 − 220 = **75 tr**; trên một đơn đã giao ban đầu = 75 tr / 800 = **93.750 đồng**; biên đóng góp = 75 / 295 ≈ **25,42%**. Có thể đặt nhãn “Đóng góp trước thu hút trên đơn đã giao ban đầu, nhóm đơn tháng này đã chốt hoàn trả”. Không thể kết luận cửa hàng có lợi nhuận hoặc đủ tiền mặt vì chưa tính thu hút, chi phí chung và lịch thu chi. Không chia cho số đơn sau hoàn khi nhãn đã chọn mẫu số 800 đơn ban đầu.

**Bài 2.** GMV = 4.000 × 200.000 = **800 tr**; phí được hưởng = 800 × 8% = **64 tr**; doanh thu thuần = 64 − 4 = **60 tr**. Chi phí trực tiếp = 12 + 5 + 3 + 1.000 × 2.000 / 1.000.000 = **22 tr**. Đóng góp trước thu hút = 60 − 22 = **38 tr**, tương đương **9.500 đồng/giao dịch thành công**. Chi phí thất bại phải giữ lại vì nó đã phát sinh để phục vụ hoạt động giao dịch. Ở trường hợp biên, đóng góp tổng = 0 − 2 = **−2 tr**; đóng góp trên giao dịch thành công là **không xác định do mẫu số bằng 0**. Hiển thị số lần thử và tổng lỗ, không ghi tỷ lệ bằng 0 hay coi GMV là doanh thu.

**Bài 3.** CAC/khách = 48 tr / 120 = **400.000 đồng**. Đóng góp bốn tháng của cohort trước thiết lập là 12 + 10 + 8 + 6 = **36 tr**; sau thiết lập, trước CAC còn **30 tr**, bằng **250.000 đồng/khách ban đầu**. Tổng cần thu hồi ban đầu là 48 + 6 = **54 tr**, nên còn thiếu 54 − 36 = **18 tr**, hay **150.000 đồng/khách ban đầu**. Cohort **chưa hoàn vốn ở cuối tháng 4**; dữ liệu chưa cho phép chốt tháng sẽ hoàn vốn. Giữ mẫu số 120 vì chi phí thu hút đã chi cho toàn cohort, bao gồm người rời bỏ. Chỉ có bốn tháng quan sát nên đây không phải LTV đầy đủ; chia cho người còn hoạt động sẽ làm mất tác động rời bỏ đã xảy ra.

**Bài 4.** Cơ sở tạo **40 tr**. A tạo 1.300 × 28.000 − 6 tr = **30,4 tr**, thay đổi **−9,6 tr**; B tạo 1.080 × 42.000 − 4 tr = **41,36 tr**, thay đổi **+1,36 tr**. **B đáng thử hơn theo kịch bản tháng đầu**, nhưng chênh lệch dự báo không phải bằng chứng nhân quả hoặc bảo đảm kết quả thực tế.

Bản quy tắc gợi ý: chỉ số chính là **đóng góp tăng thêm sau phí triển khai trong tháng đầu**, đo trên các nhóm đủ thời gian theo dõi hoàn tiền, cùng cách ghi nhận doanh thu và chi phí. Dùng nhóm cơ sở đồng thời được phân bổ ngẫu nhiên ở đơn vị phù hợp, nếu khả thi; không so đơn thuần với tháng trước khi mùa vụ có thể khác. Chuẩn hóa theo quy mô nhóm khi so sánh; khi ngoại suy sang quy mô triển khai dự kiến, phí một lần 4 tr chỉ được trừ một lần, không nhân lên như chi phí/đơn. Chỉ xem xét mở rộng nếu kết quả đủ tin cậy theo kế hoạch đo đã đặt, đóng góp tăng thêm dương, giữ chân 30 ngày không giảm quá 2 điểm phần trăm và tỷ lệ hoàn tiền không tăng quá 1 điểm phần trăm so nhóm so sánh. Nếu hoàn tiền chưa chín, giữ trạng thái “chờ dữ liệu” và không chốt mở rộng. Nếu vi phạm một giới hạn, dừng mở rộng, kiểm tra nguyên nhân và sửa phương án dù số đơn tăng. Chưa có dữ kiện về độ biến động, vì vậy không tự bịa cỡ mẫu hoặc mức chắc chắn thống kê.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một nhóm đơn có thể cho hai con số đóng góp/đơn khác nhau mà không có lỗi số học? Khi nào hai con số đó không thể so sánh trực tiếp?
2. CAC quảng cáo và CAC đầy đủ khác nhau ở đâu? Vì sao CAC bình quân hiện tại không đủ để dự báo hiệu quả ngân sách tăng thêm?
3. Tại sao phải giữ mẫu số là số khách ban đầu khi tính đóng góp lũy kế của cohort, kể cả người đã rời bỏ?
4. Tỷ lệ rời bỏ doanh thu âm có cho phép đưa vào công thức đóng góp tháng chia tỷ lệ rời bỏ để kết luận LTV âm hoặc vô hạn không? Vì sao?
5. Một sản phẩm có đóng góp đơn vị dương và LTV dự báo lớn vẫn có thể thiếu tiền bằng cách nào?
6. Vì sao cải thiện biên đóng góp phần trăm chưa đủ để quyết định một sáng kiến sản phẩm thành công?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Khác mẫu số có thể tạo kết quả khác mà phép tính đều đúng.** Ví dụ chia cho đơn đã giao ban đầu khác chia cho đơn không hoàn. Không so sánh trực tiếp khi định nghĩa đơn, thời gian hoàn trả hoặc lớp chi phí không khớp; phải chuẩn hóa nhãn và phạm vi trước.
2. **CAC quảng cáo chỉ gồm tiền mua quảng cáo; CAC đầy đủ còn gồm các chi phí thu hút liên quan theo định nghĩa đã chốt.** Khi mở rộng, chi phí và chất lượng khách hàng tăng thêm có thể khác phần đang chạy; cần đo cohort và CAC của phần tăng thêm thay vì kéo dài số bình quân.
3. **Mẫu số ban đầu nối giá trị tạo ra với toàn bộ nhóm đã tốn chi phí thu hút.** Loại người rời bỏ khỏi mẫu số làm giá trị/khách trông tốt hơn và che mất tổn thất giữ chân, khiến so sánh với CAC không còn cùng đối tượng.
4. **Không.** Rời bỏ doanh thu âm có thể do khách còn lại nâng gói, không phải số tài khoản có xác suất rời bỏ âm. Công thức rút gọn giả định tỷ lệ rời bỏ tài khoản phù hợp và đóng góp ổn định; phải mô hình riêng số tài khoản, doanh thu và chi phí theo thời gian khi giả định đó không đúng.
5. **Chi phí chung và thời điểm thu chi có thể làm thiếu tiền dù đóng góp dương.** CAC có thể chi ngay, tồn kho phải mua trước, đối tác trả chậm trong khi LTV nằm ở nhiều tháng tương lai; cần đối chiếu lịch tiền mặt và nguồn vốn, không chỉ nhìn giá trị vòng đời dự báo.
6. **Tỷ lệ có thể tăng trong khi quy mô hoặc trải nghiệm giảm khiến tổng đóng góp thấp hơn.** Phải đọc cả đóng góp tuyệt đối, số đơn tăng thêm thực sự, giữ chân, hoàn tiền và chi phí triển khai; mẫu số nhỏ hơn không tự tạo thêm giá trị kinh tế.

</details>

## Checklist trước khi xuất bản

- [ ] Chốt đơn vị và mẫu số cụ thể: khách trả tiền ban đầu, đơn đã giao hay giao dịch thành công; không đổi giữa các kỳ so sánh.
- [ ] Ghi phạm vi thị trường, phân khúc, kênh và khoảng thời gian quan sát cho từng kết quả.
- [ ] Lập cầu nối doanh thu trước điều chỉnh → giảm giá/hoàn tiền → doanh thu thuần; tách GMV và khoản thu hộ.
- [ ] Liệt kê lớp chi phí; kiểm tra ưu đãi, hoàn tiền, thiết lập và gian lận không bị tính hai lần hoặc bị bỏ sót.
- [ ] Tính cả chi phí của giao dịch thất bại, hoàn trả và chi phí phát sinh muộn; đánh dấu dữ liệu chưa đủ chín.
- [ ] Đối soát tổng trước và sau khi nối nguồn; bảo đảm quan hệ nhiều dòng không nhân doanh thu hoặc chi phí.
- [ ] Nối CAC với đúng cohort và giữ số khách ban đầu làm mẫu số đóng góp lũy kế; không lấy toàn bộ đơn cũ làm giá trị của khách mới.
- [ ] Tách kết quả đã quan sát khỏi dự báo; ghi chân trời, tỷ lệ giữ chân, chi phí và giả định chiết khấu khi tính LTV.
- [ ] Kiểm tra ít nhất một phân khúc có nguy cơ âm và một kịch bản bất lợi; để tỷ lệ là không xác định khi mẫu số bằng 0.
- [ ] Đối chiếu thời gian hoàn vốn với lịch tiền mặt và chi phí chung; đặt điều kiện mở rộng/dừng cùng giới hạn bảo vệ trải nghiệm.

## 11. Tóm tắt để dùng trong công việc sản phẩm

Unit economics hữu ích khi mỗi con số gắn với một đơn vị rõ ràng, một lớp chi phí rõ ràng và một khoảng thời gian rõ ràng.

- **Theo đơn hàng:** xem doanh thu sau giảm giá, hoàn trả và chi phí thực hiện đơn.
- **Theo giao dịch:** tách GMV khỏi doanh thu được hưởng, tính cả thất bại và tổn thất phát sinh muộn.
- **Theo khách hàng:** nối CAC với đóng góp của đúng cohort, phân biệt giá trị đã quan sát và LTV dự báo.
- **Khi ưu tiên sản phẩm:** chỉ ra cơ chế thay đổi doanh thu, giữ chân hoặc chi phí, rồi kiểm chứng tác động tăng thêm cùng các giới hạn bảo vệ trải nghiệm.
- **Khi mở rộng:** xét đồng thời đóng góp, thời gian thu hồi tiền, chi phí chung và khả năng tài trợ tăng trưởng.

Câu hỏi cuối cùng không dừng ở “mỗi đơn vị có dương không?”. Người quản lý sản phẩm cần biết **đơn vị nào đang tạo giá trị, vì sao, bằng chứng đáng tin đến đâu và điều gì sẽ xảy ra khi sản phẩm phục vụ nhiều người hơn**.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới cổng tài liệu chính thức; dùng tên tài liệu/chuyên mục đi kèm để tìm đúng nội dung, thay vì suy đoán một đường dẫn trang con.

1. [IFRS Foundation — IFRS 15: Revenue from Contracts with Customers](https://www.ifrs.org/)
   - Tra cứu IFRS 15 trong mục Issued Standards để đối chiếu doanh thu, khoản hoàn trả và đánh giá vai trò principal–agent; không dùng GMV thay cho doanh thu nền tảng một cách mặc định. Việc ghi nhận chính thức cần được bộ phận tài chính xác nhận theo chuẩn áp dụng.
2. [ACCA — Cost–volume–profit analysis](https://www.accaglobal.com/)
   - Tra cứu tài liệu học tập về contribution, chi phí cố định/biến đổi và điểm hòa vốn để kiểm tra công thức khối lượng hòa vốn cùng các giả định cơ cấu sản phẩm.
3. [Stripe Documentation — Billing và subscription analytics](https://docs.stripe.com/)
   - Tra cứu cách Stripe định nghĩa chỉ số thuê bao, churn và lifetime value; đối chiếu mẫu số cùng lớp doanh thu/chi phí trước khi dùng số từ dashboard để ra quyết định quản trị. LTV theo doanh thu của một công cụ không tự động là LTV theo đóng góp trong bài.
