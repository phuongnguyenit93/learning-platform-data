# Ước lượng CAC, LTV, thời gian hoàn vốn và giới hạn của giả định

> **Trọng tâm bài học:** Ước lượng CAC, LTV đóng góp và thời gian hoàn vốn trên cùng đơn vị khách hàng, cùng cohort và phạm vi chi phí đã công bố. **Nguyên tắc cốt lõi:** Tách dữ liệu quan sát khỏi dự báo, kiểm tra độ nhạy và nhu cầu tiền mặt trước khi dùng một tỷ lệ để quyết định mở rộng.

## Mục tiêu học tập

- Xác định đơn vị khách hàng, sự kiện khách mới, phạm vi chi phí và độ trễ để tính CAC nhất quán.
- Tính LTV hữu hạn từ dòng đóng góp theo cohort và phân biệt với LTV doanh thu hoặc LTV vô hạn.
- Xác định kỳ hoàn vốn bằng đóng góp tích lũy, đồng thời phân biệt hoàn vốn đóng góp với hoàn vốn tiền mặt.
- Kiểm tra trường hợp churn bằng không, cohort chưa trưởng thành và kịch bản nhiều biến cùng bất lợi.
- Lập phiếu quyết định có giả định, giới hạn và bằng chứng cần bổ sung thay vì áp một ngưỡng LTV/CAC chung.

Một sản phẩm có thể tăng số khách hàng nhưng vẫn làm doanh nghiệp thiếu tiền. Ngược lại, một kênh thu hút khách có CAC cao vẫn có thể hợp lý nếu mang về nhóm khách ở lại lâu, tạo đóng góp đủ lớn và hoàn vốn trong khả năng tài trợ của doanh nghiệp. Vì vậy, cần đọc CAC, LTV và thời gian hoàn vốn cùng nhau, thay vì dùng một tỷ lệ đẹp để kết luận mô hình kinh doanh tốt.

Trong quản lý sản phẩm, các chỉ số này giúp chuyển câu hỏi “có nên phát triển tính năng hoặc mở rộng kênh này không?” thành những giả thuyết có thể kiểm chứng: tính năng có cải thiện duy trì khách hàng không, mức giá mới có làm giảm chuyển đổi không, và tăng trưởng có tiêu tốn nhiều tiền hơn khả năng doanh nghiệp chịu đựng không?

## 1. Chốt định nghĩa trước khi tính

Ba chỉ số trả lời ba câu hỏi khác nhau:

| Chỉ số | Câu hỏi | Đơn vị thường dùng |
|---|---|---|
| CAC, chi phí có được một khách hàng mới | Phải bỏ ra bao nhiêu để có thêm một khách trả tiền? | đồng/khách hàng mới |
| LTV, giá trị vòng đời khách hàng | Một khách kỳ vọng tạo ra bao nhiêu đóng góp trong thời gian gắn bó? | đồng/khách hàng ban đầu |
| Thời gian hoàn vốn CAC | Bao lâu đóng góp tích lũy bù được chi phí thu hút ban đầu? | tháng hoặc quý |

Trong bài này, **LTV là đóng góp trước chi phí thu hút khách**, không phải tổng doanh thu và cũng không phải lợi nhuận ròng sau mọi chi phí của doanh nghiệp. Chi phí phục vụ biến đổi được trừ trước khi tính LTV; CAC được so sánh hoặc trừ riêng sau đó. Đây là quy ước phân tích cần ghi rõ vì các doanh nghiệp có thể dùng tên LTV cho những đại lượng khác nhau.

Một bản định nghĩa chỉ số tối thiểu cần có:

- **Đơn vị:** cá nhân, tài khoản trả tiền, doanh nghiệp hay hợp đồng. Với sản phẩm B2B, không lấy chi phí thu hút một doanh nghiệp chia cho số người dùng trong doanh nghiệp đó rồi so với LTV theo doanh nghiệp.
- **Sự kiện trở thành khách mới:** lần thanh toán thành công đầu tiên, hay hợp đồng được kích hoạt. Không coi đăng ký miễn phí là khách trả tiền nếu mẫu số đang được định nghĩa theo khách trả tiền.
- **Mốc thời gian:** tháng bắt đầu trả tiền, độ dài chu kỳ tính, thời điểm ghi nhận doanh thu và thu tiền.
- **Phạm vi chi phí:** CAC chỉ gồm quảng cáo hay có cả nhân sự bán hàng, công cụ, hoa hồng và chi phí thu hút khác?
- **Phân khúc và kênh:** khách tự phục vụ khác khách có đội bán hàng; nhóm giảm giá khác nhóm mua theo giá niêm yết.
- **Chân trời ước lượng:** LTV quan sát đến tháng 6, dự báo 12 tháng hay dự báo toàn vòng đời.

**Cohort** là nhóm khách có chung một mốc bắt đầu, chẳng hạn tất cả tài khoản trả tiền lần đầu trong tháng 1. So sánh các cohort ở cùng tuổi đời giúp tránh nhầm “nhóm mới chưa kịp tạo doanh thu” với “nhóm mới có chất lượng thấp”.

### Luồng lập ước lượng và kiểm tra quyết định

```mermaid
flowchart TD
    A["Chốt khách hàng, cohort và chân trời"] --> B["Ghép chi phí thu hút với khách mới"]
    A --> C["Lập dòng đóng góp và giữ chân theo kỳ"]
    B --> D["Tính CAC, LTV hữu hạn và hoàn vốn"]
    C --> D
    D --> E["Tách quan sát, dự báo và kiểm tra độ nhạy"]
    E --> F{"Đạt giới hạn hoàn vốn và tiền mặt?"}
    F -->|Chưa đạt hoặc thiếu bằng chứng| G["Giữ phạm vi thử nghiệm và kiểm chứng giả định"]
    F -->|Đạt có điều kiện| H["Đề xuất mở rộng từng nấc với rào chắn"]
    G --> C
    H --> I["Theo dõi cohort mới và cập nhật quyết định"]
    I --> C
```

Luồng này có vòng phản hồi vì CAC và chất lượng khách có thể đổi khi tăng ngân sách. Đạt mô hình kinh tế đơn vị là một đầu vào của quyết định, không tự thay thế kiểm tra tiền mặt và chi phí cố định.

## 2. Ước lượng CAC đúng phạm vi

### 2.1. Công thức và cách ghép chi phí

Với một nhóm khách và phạm vi chi phí đã xác định:

```text
CAC = Chi phí thu hút phân bổ cho nhóm / Số khách hàng mới của nhóm
```

Ví dụ chi 120 triệu đồng để có 100 tài khoản trả tiền mới:

```text
CAC = 120.000.000 / 100 = 1.200.000 đồng/tài khoản
```

Tử số có thể gồm các khoản sau nếu chúng phục vụ việc thu hút khách mới:

| Khoản chi | Cách xử lý trong phân tích |
|---|---|
| Quảng cáo, nội dung, chương trình giới thiệu | Phân bổ theo chiến dịch, kênh và khoảng thời gian phù hợp |
| Nhân sự bán hàng, hoa hồng bán mới | Dùng phần dành cho khách mới; không tự động tính toàn bộ chi phí gia hạn |
| Công cụ marketing, dữ liệu khách tiềm năng | Phân bổ có cơ sở, công bố cách phân bổ |
| Tư vấn tiền bán hàng, triển khai ban đầu được trợ giá | Ghi rõ đưa vào chi phí thu hút hay dòng đóng góp ban đầu; không tính hai lần |

Chi phí chăm sóc thường xuyên để phục vụ khách hiện hữu không được âm thầm đưa ra khỏi cả CAC lẫn LTV. Nếu không thuộc CAC, nó vẫn cần được phản ánh ở đóng góp phục vụ hoặc ở lớp chi phí vận hành thích hợp. Phân tích tốt không làm chi phí biến mất bằng cách đổi nhãn.

### 2.2. Phân biệt các cách nhìn CAC

- **CAC trả phí:** phải công bố rõ chi phí và khách được quy cho kênh trả phí. Nếu chỉ lấy tiền quảng cáo chia số khách từ quảng cáo, nên gọi rõ là “CAC chỉ tính chi quảng cáo”, tránh làm người đọc tưởng đã gồm toàn bộ chi phí bán hàng.
- **CAC tổng hợp:** tổng chi phí thu hút trong phạm vi công bố chia toàn bộ khách mới, gồm cả khách đến tự nhiên. Hữu ích để nhìn hiệu quả chung nhưng có thể che một kênh đang kém hiệu quả.
- **CAC theo phân khúc/kênh/cohort:** dùng để quyết định mở rộng một nhóm cụ thể. Cần đủ mẫu và cách gán nguồn khách nhất quán.
- **CAC gia tăng:** chi phí bổ sung chia số khách mới thực sự tăng thêm so với trường hợp không tăng chi. Đây là góc nhìn quan trọng khi quyết định nâng ngân sách.

Không suy ra CAC gia tăng bằng cách chia thêm ngân sách cho mọi khách mà công cụ quảng cáo nhận công. Một số khách vẫn sẽ mua nếu không có quảng cáo. Thử nghiệm có nhóm đối chứng hoặc thiết kế đo lường phù hợp giúp ước lượng phần tăng thêm; báo cáo phân bổ lượt chuyển đổi không tự chứng minh quan hệ nhân quả.

### 2.3. Các bẫy ở mẫu số và độ trễ

Một đội bán hàng có thể chi trong tháng 1 nhưng chốt hợp đồng vào tháng 3. Lấy chi phí tháng 3 chia khách chốt tháng 3 có thể thuận tiện cho theo dõi ngắn hạn, nhưng không chắc phản ánh chi phí tạo ra chính cohort đó. Có thể dùng cửa sổ nhiều tháng hoặc mô hình phân bổ theo chu kỳ bán hàng; phải ghi rõ mức độ xấp xỉ.

Ngoài ra cần thống nhất cách xử lý:

- Khách cũ quay lại: báo riêng chi phí tái kích hoạt, không tự coi tất cả là khách mới.
- Một doanh nghiệp có nhiều tài khoản thanh toán: tránh đếm trùng nếu đơn vị phân tích là doanh nghiệp.
- Khoản giảm giá: nếu đã trừ vào doanh thu thực thu thì không trừ lần nữa như chi phí thu hút, trừ khi đang phân tích một khoản ưu đãi khác.
- Mẫu rất nhỏ: một hợp đồng lớn đến tự nhiên có thể làm CAC tháng đó đẹp bất thường.

## 3. Từ doanh thu đến LTV có ý nghĩa

### 3.1. LTV doanh thu khác LTV đóng góp

Giả sử một tài khoản trả 300.000 đồng mỗi tháng và phát sinh 90.000 đồng chi phí phục vụ biến đổi. Đóng góp trước CAC của một tháng còn hoạt động là:

```text
Đóng góp/tháng = Doanh thu thuần/tháng - Chi phí phục vụ biến đổi/tháng
               = 300.000 - 90.000
               = 210.000 đồng
Tỷ suất đóng góp = 210.000 / 300.000 = 70%
```

Doanh thu thuần cần phản ánh giảm giá và hoàn tiền phù hợp. Chi phí phục vụ có thể gồm hạ tầng theo mức sử dụng, phí thanh toán, chi phí hỗ trợ biến đổi, chi phí giao hàng hoặc khoản trợ giá mỗi giao dịch. Danh mục thực tế phụ thuộc mô hình kinh doanh.

Tỷ suất đóng góp này không nhất thiết trùng biên lợi nhuận gộp trong báo cáo kế toán. Nếu dùng biên lợi nhuận gộp làm đại diện, phải nêu những chi phí phục vụ nào chưa được bao gồm. Những khoản chi phí cố định hoặc chi phí tăng theo nấc, như bổ sung cả đội hỗ trợ khi quy mô tăng, cũng cần được kiểm tra riêng trong kế hoạch mở rộng.

### 3.2. Công thức theo cohort

Đặt:

- `N₀`: số khách trả tiền ban đầu của cohort.
- `Sₜ`: xác suất một khách ban đầu còn tạo đóng góp trong kỳ `t`.
- `cₜ`: đóng góp trung bình trong kỳ `t` của một khách còn hoạt động.
- `T`: số kỳ của chân trời phân tích.

Khi đó:

```text
LTV_T = Σ từ t=1 đến T của (Sₜ × cₜ)
```

Nếu đã có dữ liệu thực tế, cách tính tương đương là:

```text
LTV quan sát đến kỳ T
= Tổng đóng góp thực tế của cohort trong T kỳ / N₀
```

Mẫu số giữ nguyên là số khách ban đầu, không phải số khách còn lại ở cuối kỳ. Nếu chia cho số sống sót, kết quả sẽ bỏ qua những khách đã rời đi và thường đánh giá quá cao giá trị của một khách mới.

Khi khách còn hoạt động có mức chi tiêu khác nhau đáng kể, nên tính trực tiếp đóng góp của từng nhóm hoặc từng khách rồi tổng hợp. Không nhân máy móc doanh thu bình quân của một phân khúc với tỷ lệ giữ chân của phân khúc khác.

### 3.3. Khi nào dùng công thức rút gọn?

Nếu đóng góp mỗi kỳ là `c`, tỷ lệ khách rời bỏ mỗi kỳ là `q` và giữ nguyên qua thời gian, kỳ đầu tiên chắc chắn tạo đóng góp, ta có:

```text
Sₜ = (1 - q)^(t - 1)
LTV_T = c × [1 - (1 - q)^T] / q
LTV vô hạn = c / q, với 0 < q ≤ 1
```

Do đó công thức quen thuộc `ARPA × tỷ suất đóng góp / churn` chỉ là một trường hợp riêng. ARPA là doanh thu bình quân mỗi tài khoản còn hoạt động trong kỳ; churn ở đây là **tỷ lệ tài khoản rời bỏ**, cùng kỳ đo với ARPA. Nếu ARPA được đo theo tháng, không chia cho churn năm. Nếu cần chuyển đổi và giả định churn tháng không đổi, tỷ lệ rời bỏ năm là `1 - (1 - q_tháng)^12`, không phải mặc định `12 × q_tháng`.

Công thức rút gọn đòi hỏi những giả định mạnh: giá và chi phí ổn định, xác suất rời bỏ không đổi, không có thay đổi lớn về mở rộng gói, thu hẹp gói hoặc tái kích hoạt. Cohort mới thường chưa đủ dữ liệu để xác nhận các giả định ấy.

Không dùng tỷ lệ rời bỏ doanh thu ròng âm hoặc bằng không trong mẫu số rồi diễn giải kết quả như LTV hữu hạn hợp lệ. Khi khách tăng chi tiêu, cần mô hình hóa doanh thu và đóng góp theo tuổi cohort, có giới hạn tăng trưởng và chân trời dự báo. Nếu chưa thấy khách nào rời bỏ trong một mẫu nhỏ, điều đó không chứng minh vòng đời vô hạn; nên báo LTV hữu hạn và sự thiếu chắc chắn của phần dự báo.

### 3.4. Giá trị thời gian của tiền

Khi thời gian thu hồi dài, có thể tính LTV chiết khấu:

```text
LTV_T chiết khấu = Σ từ t=1 đến T của [Sₜ × cₜ / (1 + d)^t]
```

Ở đây `d` là tỷ lệ chiết khấu **mỗi kỳ**, phù hợp với rủi ro và mục đích phân tích; các dòng đóng góp được giả định phát sinh cuối kỳ. Nếu dùng tỷ lệ năm hiệu dụng, tỷ lệ tháng tương ứng là `(1 + d_năm)^(1/12) - 1`.

Chiết khấu không sửa được một mô hình duy trì khách hàng sai. Cần thống nhất dòng tiền, mốc thời gian và phạm vi chi phí trước khi làm phép tính tinh hơn.

## 4. Tính thời gian hoàn vốn bằng đóng góp tích lũy

Định nghĩa hoàn vốn CAC ở cấp cohort hoặc trên một khách ban đầu:

```text
Payback = Kỳ đầu tiên mà đóng góp tích lũy từ cohort ≥ CAC của cohort
```

Nếu mọi khách tiếp tục hoạt động và đóng góp tháng không đổi, có thể dùng phép xấp xỉ:

```text
Payback xấp xỉ = CAC / Đóng góp mỗi tháng
```

Đây không phải công thức phổ quát. Khi có khách rời bỏ, đóng góp của cohort giảm theo thời gian; khi có nâng gói, đóng góp có thể tăng. Cần cộng dòng đóng góp từng kỳ thay vì chỉ chia hai số.

Cần phân biệt thêm:

- **Hoàn vốn trên đóng góp:** dựa trên doanh thu và chi phí đã ghi nhận theo mô hình. Đây là cách tính trong ví dụ chính của bài.
- **Hoàn vốn tiền mặt:** dựa trên thời điểm thu tiền và chi tiền thực tế, gồm các khoản thu trước, trả chậm, hoàn tiền và chi phục vụ liên quan.
- **Hoàn vốn chiết khấu:** dùng đóng góp đã chiết khấu. Khi tỷ lệ chiết khấu dương và dòng đóng góp không âm, mốc này không sớm hơn hoàn vốn không chiết khấu với cùng định nghĩa dòng tiền.

Khách trả trước một năm có thể giúp thu hồi tiền thu hút sớm, nhưng không biến toàn bộ tiền thu trước thành lợi nhuận tự do sử dụng: doanh nghiệp còn nghĩa vụ cung cấp dịch vụ và có thể phải hoàn tiền. Ngược lại, hợp đồng có lãi trên giấy nhưng thu tiền sau nhiều tháng vẫn có thể gây thiếu tiền mặt.

Nếu dòng đóng góp sau này có thể âm, cần xem toàn bộ dòng tiền: lần đầu vượt CAC chưa bảo đảm giá trị ròng sẽ luôn dương sau đó.

## 5. Sản phẩm mẫu: phiếu đánh giá kinh tế đơn vị cho sản phẩm quản lý lịch

Đây là **dữ liệu giả định để học**, không phải chuẩn hiệu quả cho ngành. Đơn vị khách hàng là một tài khoản cửa hàng trả tiền. Cohort gồm 100 tài khoản bắt đầu trả tiền trong cùng tháng.

### 5.1. Dữ kiện và quy ước

| Dữ kiện | Giá trị |
|---|---:|
| Quảng cáo và chương trình thu hút phân bổ cho cohort | 75 triệu đồng |
| Nhân sự và hoa hồng bán mới phân bổ | 25 triệu đồng |
| Nội dung, công cụ thu hút phân bổ | 15 triệu đồng |
| Tư vấn trước bán phân bổ | 5 triệu đồng |
| Khách trả tiền mới | 100 tài khoản |
| Doanh thu thuần mỗi tài khoản còn hoạt động mỗi tháng | 300.000 đồng |
| Chi phí phục vụ biến đổi mỗi tài khoản còn hoạt động mỗi tháng | 90.000 đồng |
| Tỷ lệ tài khoản rời bỏ sau mỗi tháng | 5% |
| Chân trời chính | 12 tháng |

Các khoản chi thu hút cộng thành 120 triệu đồng, trả ở thời điểm ban đầu. Không có phí khởi tạo, tăng giá, nâng gói, tái kích hoạt, thuế hay khoản hoàn tiền bổ sung trong mô hình này. Doanh thu 300.000 đồng được giả định đã là doanh thu thuần.

Mỗi khách ban đầu tạo đóng góp tháng 1. Sau mỗi tháng, 5% số còn hoạt động rời đi trước tháng kế tiếp. Để đơn giản, đóng góp được quy về cuối mỗi tháng; chưa chiết khấu. Số khách kỳ vọng có thể là số lẻ vì đây là mô hình trung bình, không phải số đếm thực tế.

### 5.2. CAC và LTV

```text
CAC = 120.000.000 / 100 = 1.200.000 đồng
c = 300.000 - 90.000 = 210.000 đồng/tháng còn hoạt động
q = 0,05
LTV_12 = 210.000 × [1 - 0,95^12] / 0,05
       ≈ 1.930.488 đồng/khách ban đầu
LTV vô hạn = 210.000 / 0,05 = 4.200.000 đồng/khách ban đầu
```

Hai con số LTV không mâu thuẫn. LTV 12 tháng chỉ tính 12 kỳ, còn LTV vô hạn giả định cơ chế hiện tại kéo dài mãi. Khoảng 54% của LTV vô hạn nằm sau tháng 12, nên dùng 4,2 triệu đồng để quyết định mở rộng ngay sẽ phụ thuộc đáng kể vào phần tương lai chưa quan sát.

```text
LTV_12 / CAC ≈ 1,61 lần
LTV vô hạn / CAC = 3,50 lần
LTV_12 - CAC ≈ 730.488 đồng/khách ban đầu
```

Khoản chênh lệch 730.488 đồng vẫn **chưa trừ** chi phí cố định phát triển sản phẩm, quản trị và các khoản ngoài phạm vi mô hình. Nó không phải lợi nhuận ròng của doanh nghiệp. Cũng không nên trừ CAC trong định nghĩa LTV rồi tiếp tục dùng tỷ lệ đó như một LTV trước CAC mà không đổi nhãn.

### 5.3. Điểm hoàn vốn

Bảng dưới trình bày **nghìn đồng trên một khách ban đầu**, không phải trên một khách còn hoạt động:

| Tháng | Đóng góp kỳ vọng trong tháng | Đóng góp tích lũy |
|---|---:|---:|
| 1 | 210,0 | 210,0 |
| 2 | 199,5 | 409,5 |
| 3 | 189,5 | 599,0 |
| 4 | 180,0 | 779,1 |
| 5 | 171,0 | 950,1 |
| 6 | 162,5 | 1.112,6 |
| 7 | 154,4 | 1.267,0 |
| 12 | 119,4 | 1.930,5 |

Các giá trị được làm tròn khi hiển thị; tính toán dùng số chưa làm tròn. Tháng 8–11 không hiển thị nhưng vẫn nằm trong số tích lũy tháng 12.

Với CAC bằng 1.200 nghìn đồng, cohort chưa hoàn vốn cuối tháng 6 và vượt mốc vào cuối tháng 7. **Payback là 7 tháng** theo quy ước cuối tháng của ví dụ.

Phép chia nhanh `1.200.000 / 210.000 ≈ 5,71 tháng` bỏ qua khách rời bỏ. Nếu làm tròn theo kỳ tháng, nó sẽ gợi ý tháng 6, sớm hơn kết quả mô hình cohort. Sai khác này xuất phát từ giả định, không phải do làm tròn.

Trong mô hình đóng góp không đổi và churn cố định này, nếu CAC lớn hơn hoặc bằng `c / q`, tổng đóng góp không đạt CAC trong bất kỳ số tháng hữu hạn nào khi `0 < q < 1`. Khi đó phải ghi “không hoàn vốn theo giả định hiện tại”, không để công thức trả ra một số tháng có vẻ hợp lý.

### 5.4. Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định có điều kiện

Từ bảng chi phí đầu vào đến kết luận, người quản lý sản phẩm có thể bàn giao phiếu sau cho nhóm sản phẩm, phân tích và tài chính. Toàn bộ số liệu vẫn là giả định học tập; chưa có tháng nào được xác nhận là dữ liệu thực đo.

| Trường trong phiếu | Nội dung đã điền |
|---|---|
| Đối tượng và chi phí | Cohort 100 tài khoản cửa hàng bắt đầu trả tiền cùng tháng; 120 triệu đồng chi thu hút; không dùng số người dùng trong cửa hàng làm mẫu số |
| Dòng đóng góp | 300.000 đồng doanh thu thuần trừ 90.000 đồng chi phí biến đổi = 210.000 đồng/tháng còn hoạt động; CAC nằm ngoài LTV |
| Quy ước thời gian | Tháng 1 mọi tài khoản đều tạo đóng góp; churn 5% sau mỗi tháng; đóng góp cuối tháng; không chiết khấu |
| Kết quả cơ sở | CAC 1.200.000 đồng; LTV 12 tháng khoảng 1.930.488 đồng; LTV 12 tháng/CAC khoảng 1,61; hoàn vốn cuối tháng 7 |
| Phần tương lai cần cảnh báo | LTV vô hạn 4.200.000 đồng không phải giá trị đã thu được; khoảng 54% nằm sau tháng 12 |
| Tiêu chí minh họa để xét tiếp | Giả sử nhóm đặt yêu cầu hoàn vốn đóng góp trong 12 tháng: cơ sở đạt phép kiểm này, nhưng chưa chứng minh đủ tiền mặt hoặc lợi nhuận ròng |
| Kiểm tra bất lợi | CAC 1.500.000 đồng, đóng góp 165.000 đồng và churn 8%: LTV 12 tháng khoảng 1.304.188 đồng, hoàn vốn dự báo tháng 16; không đạt yêu cầu 12 tháng |
| Kết luận bàn giao | Không phê duyệt mở rộng chỉ từ tỷ lệ cơ sở. Đề xuất kiểm chứng quy mô nhỏ trước, sau đó xét lại với CAC gia tăng, giữ chân và chi phí phục vụ của cohort mới |
| Bằng chứng và trách nhiệm | Nhóm phân tích đối chiếu thanh toán, hoàn tiền và cohort theo tuổi; tài chính kiểm tra thu chi, nghĩa vụ trả trước và ngân sách; PM chỉ đề xuất nấc tăng tiếp sau khi cập nhật các kiểm tra này |

Bộ quy tắc sử dụng phiếu:

| Điều kiện quan sát khi rà soát | Cách xử lý |
|---|---|
| Thiếu định nghĩa khách mới, dữ liệu chi phí hoặc không ghép được cohort | Đánh dấu chưa đủ bằng chứng; sửa đầu vào trước khi trình tỷ lệ |
| Kịch bản xét duyệt không hoàn vốn trong giới hạn đã thống nhất | Không thông qua theo tiêu chí đó; thử thay đổi giá, chi phí hoặc đối tượng và tính lại, không nới ngưỡng chỉ để làm đẹp kết quả |
| Đạt hoàn vốn nhưng chưa có dự báo tiền mặt | Chỉ kết luận đạt phép kiểm đóng góp; để quyết định cấp tiền ở trạng thái chờ tài chính |
| Đạt các kiểm tra và có bằng chứng từ cohort tương đồng | Có thể trình đề xuất mở rộng từng nấc; tiếp tục đo CAC gia tăng và chất lượng khách mới, không coi kết quả cũ là bảo đảm |

### 5.5. Vì sao thiết kế như vậy và xử lý ngoại lệ

1. **Giữ một mẫu số xuyên suốt:** CAC và LTV đều theo tài khoản trả tiền ban đầu, nên chênh lệch không bị làm đẹp do bỏ khách đã rời đi. Cách này cũng cho phép nhân với 100 để quay về tổng cohort khi lập nhu cầu tài trợ.
2. **Ưu tiên chân trời hữu hạn và dòng tích lũy:** Phiếu đưa LTV 12 tháng, tháng 6 và tháng 7 lên trước tỷ lệ vô hạn. Người duyệt thấy được thời gian chờ và mức phụ thuộc vào phần đuôi chưa quan sát, thay vì chỉ nhìn con số 3,50 lần.
3. **Tách điều kiện kinh tế khỏi quyền giải ngân:** Vượt một ngưỡng hoàn vốn không chứng minh có tiền tài trợ nhiều cohort cùng lúc. Đặt kiểm tra của tài chính và kịch bản bất lợi thành điều kiện riêng giúp tránh biến dự báo thành cam kết chắc chắn.

**Nhánh biên:** Nếu dữ liệu mới cho thấy CAC bằng hoặc lớn hơn 4.200.000 đồng trong khi đóng góp 210.000 đồng và churn 5% không đổi, tổng đóng góp chỉ tiến tới giới hạn 4.200.000 đồng. Phiếu phải ghi “không hoàn vốn trong số tháng hữu hạn theo mô hình”, không lấy phép chia CAC/210.000 để cấp một mốc hoàn vốn giả. Nếu chưa quan sát đủ 12 tháng, ghi riêng phần đã quan sát và phần dự báo; không đổi nhãn cả 12 tháng thành thực tế. Nếu khách trả trước, thêm lịch thu chi và nghĩa vụ hoàn tiền cho phép kiểm tiền mặt, không sửa ngược các con số đóng góp để khiến hai mốc trùng nhau.

## 6. Kiểm tra độ nhạy trước khi ra quyết định

Một ước lượng điểm không cho thấy quyết định mong manh tới mức nào. Giữ dữ kiện ví dụ và thay đổi từng giả định:

| Kịch bản | CAC, triệu đồng | Đóng góp/tháng còn hoạt động, nghìn đồng | Churn tháng | LTV 12 tháng, triệu đồng | LTV vô hạn/CAC | Payback |
|---|---:|---:|---:|---:|---:|---:|
| Cơ sở | 1,20 | 210 | 5% | 1,930 | 3,50 | 7 tháng |
| Duy trì kém hơn | 1,20 | 210 | 8% | 1,660 | 2,19 | 8 tháng |
| Thu hút đắt hơn | 1,50 | 210 | 5% | 1,930 | 2,80 | 9 tháng |
| Tỷ suất đóng góp còn 55% | 1,20 | 165 | 5% | 1,517 | 2,75 | 9 tháng |
| Kết hợp ba bất lợi trên | 1,50 | 165 | 8% | 1,304 | 1,38 | 16 tháng |

Payback trong bảng được dự báo bằng cùng công thức cohort, không chiết khấu, không giới hạn ở 12 tháng. Vì vậy kịch bản cuối có LTV 12 tháng thấp hơn CAC nhưng vẫn có điểm hoàn vốn dự báo ở tháng 16 nếu các giả định tiếp tục đúng.

Kịch bản cuối cho thấy tỷ lệ LTV vô hạn/CAC lớn hơn 1 không đồng nghĩa với một quyết định mở rộng an toàn. Sau 12 tháng vẫn chưa thu hồi đủ chi phí thu hút, trong khi doanh nghiệp còn chi phí cố định và nhu cầu tiền mặt khác. Không có ngưỡng LTV/CAC hay payback nào phù hợp cho mọi mô hình. Ngưỡng chấp nhận cần gắn với biên đóng góp, rủi ro, khả năng huy động vốn và độ tin cậy của dữ liệu.

Các kịch bản trên là **giả định thử sức chịu đựng**, không phải khoảng tin cậy thống kê. Để lượng hóa bất định từ dữ liệu, cần xem số mẫu, biến động giữa các khách, độ dài quan sát và phương pháp ước lượng phù hợp. Không gọi ba con số “thấp, cơ sở, cao” là khoảng tin cậy 95% nếu chưa có cách tính hỗ trợ.

## 7. Giới hạn quan trọng của các giả định

### Dữ liệu còn non và phần đuôi vòng đời

Cohort mới ba tháng chỉ có ba tháng dữ liệu. Không ghi những tháng chưa xảy ra là doanh thu bằng không, cũng không coi số khách chưa rời đi là đã biết toàn bộ vòng đời. Đây là dữ liệu chưa quan sát hết thời gian tồn tại của khách. Tách rõ:

```text
LTV dự báo = Đóng góp đã quan sát + Đóng góp tương lai được mô hình hóa
```

Báo cáo chân trời cố định như LTV 6 hoặc 12 tháng giúp so sánh rõ hơn, nhưng cohort chưa đủ tuổi vẫn cần gắn nhãn dự báo cho phần chưa quan sát. Có thể dùng các cohort trưởng thành tương đồng làm tham chiếu; không coi sự tương đồng là điều chắc chắn.

### Churn và đóng góp không đứng yên

Khách có thể rời nhiều ở tháng đầu rồi ổn định; nhóm dùng lâu có thể dùng thêm hạ tầng, cần hỗ trợ nhiều hơn hoặc chuyển lên gói giá cao. Churn trung bình che mất diễn biến theo tuổi cohort. Nếu dữ liệu cho thấy thay đổi rõ, dùng `Sₜ` và `cₜ` theo từng tháng thay vì ép vào một hằng số.

Với mô hình mua lặp lại không có hợp đồng, “không mua tháng này” không tự động có nghĩa là rời bỏ vĩnh viễn. Cần chọn cửa sổ hoạt động và mô hình tần suất mua phù hợp. Với sàn giao dịch, giá trị giao dịch không phải doanh thu của nền tảng; phải tính phần doanh thu nền tảng giữ lại rồi trừ chi phí phục vụ, trợ giá và rủi ro liên quan. Công thức thuê bao không được chuyển nguyên trạng sang mọi mô hình.

### Khách được chọn lọc và kênh thay đổi khi mở rộng

Nhóm khách đầu tiên có thể đến từ quan hệ sẵn có, có nhu cầu mạnh và nhận hỗ trợ trực tiếp. LTV của họ không tự đại diện cho thị trường rộng hơn. Khi tăng ngân sách, quảng cáo có thể tiếp cận khách ít phù hợp hơn, khiến CAC tăng và duy trì giảm cùng lúc. Phân tích một biến tại một thời điểm chưa đủ; cần cả kịch bản nhiều biến bất lợi như trong bảng.

Nếu tỷ trọng khách doanh nghiệp tăng, chỉ số tổng thể có thể cải thiện ngay cả khi từng phân khúc không cải thiện. Hãy theo dõi chỉ số trong từng phân khúc và thay đổi cơ cấu khách, không vội quy mọi cải thiện cho tính năng mới.

### Doanh thu, chi phí và tiền mặt có thể lệch nhau

Trả trước, công nợ, phí triển khai, ưu đãi và hoàn tiền làm thời điểm thu chi khác thời điểm ghi nhận. Một mô hình đơn vị tốt không thay thế dự báo tiền mặt của cả doanh nghiệp. Khi mở rộng, cần xem thêm dòng tiền theo nhiều cohort chồng lên nhau và chi phí cố định phát sinh theo quy mô.

### Ước lượng trung bình không bảo đảm từng khách có lãi

Một nhóm nhỏ khách chi tiêu rất cao có thể kéo LTV bình quân lên. Xem phân bố đóng góp, tỷ trọng giá trị từ khách lớn và độ tập trung rủi ro. Dùng trung vị để hiểu khách điển hình có ích, nhưng không thay trực tiếp LTV kỳ vọng bình quân bằng trung vị trong một phép tính tổng lợi ích kỳ vọng mà không đổi mục đích phân tích.

## 8. Dùng chỉ số để ưu tiên công việc sản phẩm

Chỉ số kinh tế đơn vị có ích nhất khi nối được với cơ chế thay đổi của sản phẩm:

| Can thiệp | Giả thuyết tác động | Điều cần kiểm chứng kèm theo |
|---|---|---|
| Rút ngắn quy trình đăng ký và thanh toán | Tăng tỷ lệ khách trả tiền với cùng chi phí thu hút | Khách mới có duy trì và tạo đóng góp tương đương không? |
| Cải thiện hướng dẫn sử dụng ban đầu | Tăng khả năng nhận giá trị và giảm rời bỏ sớm | Chi phí hướng dẫn, hỗ trợ có tăng đến mức xóa lợi ích không? |
| Tính năng tự phục vụ | Giảm chi phí phục vụ mỗi khách | Chất lượng hỗ trợ và tỷ lệ giữ chân có giảm không? |
| Tăng giá hoặc đổi gói | Tăng đóng góp của khách còn lại | Chuyển đổi, giảm gói và rời bỏ thay đổi thế nào? |
| Mở rộng sang phân khúc mới | Tăng số khách có thể phục vụ | CAC và LTV của phân khúc mới có thực sự giống nhóm cũ không? |

Một cách thực hiện có kỷ luật:

1. Ghi định nghĩa, đường cơ sở và phân khúc mục tiêu trước khi thay đổi.
2. Chỉ rõ giả thuyết: biến nào đổi, vì sao đổi, khoảng tác động nào làm quyết định đáng giá.
3. Đo cả kết quả sớm như kích hoạt và kết quả trễ như đóng góp theo cohort; chỉ số sớm là tín hiệu, không mặc định thay thế LTV.
4. Kiểm tra tác động nhân quả bằng thử nghiệm hoặc thiết kế so sánh thích hợp, đồng thời theo dõi chất lượng khách và chi phí phục vụ.
5. Mở rộng theo từng nấc khi bằng chứng và khả năng tiền mặt cho phép; cập nhật lại giả định khi có cohort trưởng thành hơn.

Ví dụ, kịch bản payback 7 tháng không đủ để kết luận có thể tăng ngân sách gấp đôi. Quyết định còn cần CAC gia tăng của phần ngân sách mới, chất lượng khách mới và số tiền phải tài trợ trước khi các cohort đó hoàn vốn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy CAC theo doanh nghiệp so với LTV theo người dùng; hoặc chia chi tháng này cho hợp đồng phát sinh từ chi nhiều tháng trước | Mẫu số khác đơn vị hoặc lệch chu kỳ bán hàng, nên tỷ lệ không so sánh được | Sai: chi thu hút doanh nghiệp / số nhân viên. Đúng: dùng doanh nghiệp trả tiền cho cả hai chỉ số, ghép cửa sổ chi phí với chu kỳ bán hàng và ghi phần phân bổ xấp xỉ |
| Gọi chi quảng cáo / khách quảng cáo là CAC đầy đủ | Bỏ nhân sự, hoa hồng, công cụ khiến hiệu quả thu hút bị thổi phồng | Tách nhãn “CAC chỉ tính quảng cáo” và CAC đã gồm các khoản thu hút phân bổ; đối chiếu tổng chi trước khi dùng để duyệt ngân sách |
| Dùng doanh thu làm LTV đóng góp hoặc trừ ưu đãi hai lần | Không trừ phục vụ làm giá trị bị cao; trừ trùng ưu đãi lại làm thấp giả tạo | Lập cầu nối doanh thu thuần trừ chi phí phục vụ biến đổi; ghi ưu đãi ở đúng một chỗ, còn CAC so riêng với LTV trước CAC |
| Chia tổng đóng góp cohort cho số khách sống sót cuối kỳ | Loại khách rời đi khỏi mẫu số làm LTV một khách mới cao sai | Giữ mẫu số khách ban đầu. Ví dụ tổng 42 triệu đồng từ cohort 100 khách cho LTV 420.000 đồng, không phải 840.000 đồng khi chỉ còn 50 khách |
| Chia cho churn bằng không hoặc dùng churn doanh thu ròng âm; coi ba tháng chưa rời bỏ là vòng đời vô hạn | Công thức rút gọn mất điều kiện áp dụng; đuôi dự báo không có bằng chứng | Dùng LTV hữu hạn theo kỳ, giới hạn dự báo và công bố dữ liệu còn non; với khách nâng gói, mô hình hóa đóng góp theo tuổi thay vì nhét churn âm vào mẫu số |
| Duyệt tăng chi chỉ vì LTV/CAC lớn hơn một hoặc payback = CAC/đóng góp tháng đầu đẹp | Bỏ qua churn, chi phí cố định, CAC gia tăng và lệch thời điểm thu chi; có thể thiếu tiền dù mô hình có lãi | Cộng đóng góp cohort từng kỳ, chạy kịch bản bất lợi và lịch tiền mặt; trong ví dụ cơ sở hoàn vốn tháng 7, không phải phép chia nhanh gợi ý tháng 6 |

## Bài thực hành

Các bài độc lập, dùng đồng Việt Nam, không có thuế hoặc chi phí ngoài đề trừ khi yêu cầu chỉ ra giới hạn. Làm từ tính phạm vi chỉ số đến xử lý dữ liệu chưa trưởng thành và đề xuất quyết định.

### Bài 1. Đặt đúng tên cho CAC

**Đầu vào:** Một kỳ thu hút có 96 triệu đồng quảng cáo, 60 triệu đồng nhân sự bán mới và 24 triệu đồng công cụ thu hút. Có 120 tài khoản trả tiền mới được quy cho quảng cáo và 80 tài khoản trả tiền mới từ nguồn tự nhiên; không đếm trùng. Chi phí nhân sự và công cụ chưa được phân bổ riêng giữa hai nguồn. Giả sử không có độ trễ giữa chi phí và khách mới trong kỳ.

**Đầu ra:** Tính CAC tổng hợp gồm đầy đủ các khoản đã cho và chỉ số chỉ tính tiền quảng cáo trên khách quảng cáo; ghi đơn vị. Nêu có tính được CAC đầy đủ riêng của kênh quảng cáo từ đề này hay không và dữ liệu nào còn thiếu.

### Bài 2. Tính từ đóng góp quan sát

**Đầu vào:** Cohort 100 khách trả tiền ban đầu; số khách tạo đóng góp ở tháng 1–4 lần lượt là 100, 80, 60, 50. Đóng góp trước CAC trên một khách còn hoạt động tương ứng là 120.000, 150.000, 150.000, 180.000 đồng. Đây là bốn tháng đã quan sát đầy đủ, không có dòng đóng góp khác. CAC của cohort là 45 triệu đồng.

**Đầu ra:** Lập bảng tổng đóng góp từng tháng và tích lũy; tính LTV quan sát bốn tháng, CAC trên khách ban đầu và chênh lệch. Kết luận đã hoàn vốn ở tháng nào trong cửa sổ quan sát, hoặc vì sao chưa thể chỉ ra. Giải thích lỗi nếu chia cho 50 khách ở cuối kỳ.

### Bài 3. Không thấy churn có nghĩa gì?

**Đầu vào:** Một cohort 20 tài khoản mới được quan sát ba tháng, chưa ai rời đi. Đóng góp mỗi tài khoản mỗi tháng là 200.000 đồng, CAC mỗi tài khoản là 1.000.000 đồng. Các tháng quan sát không có hoàn tiền hoặc phát sinh khác. Để thử độ nhạy, lập riêng kịch bản giả định không ai rời đi và đóng góp cố định đến hết tháng 12.

**Đầu ra:** Tính LTV ba tháng đã quan sát; tính LTV 12 tháng và kỳ hoàn vốn trong kịch bản giả định. Gắn nhãn phần quan sát và phần dự báo, giải thích vì sao không được dùng churn quan sát bằng không để khẳng định LTV vô hạn, và nêu hai việc kiểm chứng tiếp.

### Bài 4. Tổng hợp quyết định trong kịch bản bất lợi

**Đầu vào:** Một kế hoạch mở rộng có CAC 1.500.000 đồng/khách ban đầu, đóng góp 165.000 đồng/tháng của một khách còn hoạt động và churn tài khoản 8%/tháng. Mọi khách tạo đóng góp tháng 1, rời bỏ sau mỗi tháng; đóng góp cuối tháng, không chiết khấu, không tái kích hoạt. Đây là giả định dự báo, không phải kết quả đã quan sát. Doanh nghiệp đặt giới hạn hoàn vốn đóng góp 12 tháng.

**Đầu ra:** Trả lời bốn yêu cầu sau thành một phiếu đề xuất, trong đó nêu rõ quyết định theo giới hạn 12 tháng và phần bằng chứng còn thiếu.

1. Tính LTV 12 tháng và chênh lệch so với CAC trên một khách ban đầu.
2. Tính LTV vô hạn/CAC. Tỷ lệ lớn hơn 1 có đủ để khuyến nghị mở rộng không?
3. Nếu doanh nghiệp chỉ chấp nhận thu hồi chi phí thu hút trong 12 tháng, CAC tối đa theo mô hình đóng góp này là bao nhiêu? Đây đã là mức chi tiêu an toàn toàn doanh nghiệp chưa?
4. Nêu hai giả định cần kiểm chứng trước khi đưa ước lượng vào lộ trình tăng trưởng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

CAC tổng hợp = (96 + 60 + 24) triệu / (120 + 80) = **900.000 đồng/tài khoản trả tiền mới**. Chỉ số quảng cáo thuần = 96 triệu / 120 = **800.000 đồng/tài khoản từ quảng cáo**. Hai kết quả khác phạm vi nên không được gọi cả hai là CAC đầy đủ rồi kết luận quảng cáo rẻ hơn toàn bộ hoạt động thu hút. Chưa tính được CAC đầy đủ riêng của quảng cáo vì thiếu phần nhân sự và công cụ phân bổ cho kênh đó; cần công bố cách phân bổ trước khi so sánh.

### Bài 2

| Tháng | Đóng góp toàn cohort, triệu đồng | Tích lũy, triệu đồng |
|---|---:|---:|
| 1 | 100 × 0,12 = 12 | 12 |
| 2 | 80 × 0,15 = 12 | 24 |
| 3 | 60 × 0,15 = 9 | 33 |
| 4 | 50 × 0,18 = 9 | 42 |

LTV quan sát = 42 triệu / 100 = **420.000 đồng/khách ban đầu**. CAC = 45 triệu / 100 = **450.000 đồng/khách**. Chênh lệch là **−30.000 đồng/khách**. Chưa hoàn vốn trong bốn tháng vì tích lũy 42 triệu vẫn thấp hơn 45 triệu; chưa có dữ liệu để kết luận “không bao giờ hoàn vốn” hoặc chốt tháng thứ năm. Chia cho 50 cho ra 840.000 đồng nhưng đó không phải LTV trên khách ban đầu, vì đã bỏ tác động của những khách rời đi khỏi mẫu số.

### Bài 3

LTV quan sát ba tháng = 3 × 200.000 = **600.000 đồng/khách ban đầu**. Riêng kịch bản không ai rời đi và đóng góp cố định có LTV 12 tháng = 12 × 200.000 = **2.400.000 đồng/khách**, trong đó 1.800.000 đồng của tháng 4–12 là dự báo. Tích lũy đạt 1.000.000 đồng ở cuối **tháng 5** nên đó là payback có điều kiện của kịch bản, chưa phải kết quả quan sát. Không chia 200.000 cho 0: công thức c/q không áp dụng và mẫu 20 khách trong ba tháng không chứng minh không ai rời đi về sau. Cần theo dõi cùng cohort ở tuổi lớn hơn hoặc cohort trưởng thành tương đồng; đồng thời kiểm tra chi phí phục vụ, hoàn tiền và đóng góp có giữ nguyên khi sử dụng sâu hơn không.

### Bài 4

**Câu 1:**

```text
LTV_12 = 165.000 × [1 - 0,92^12] / 0,08
       ≈ 1.304.188 đồng
LTV_12 - CAC ≈ -195.812 đồng/khách ban đầu
```

Dấu âm cho biết 12 tháng đóng góp kỳ vọng chưa bù chi phí thu hút, chưa kể chi phí cố định.

**Câu 2:**

```text
LTV vô hạn = 165.000 / 0,08 = 2.062.500 đồng
LTV vô hạn/CAC = 2.062.500 / 1.500.000 = 1,375 lần
```

Không đủ cơ sở để mở rộng chỉ từ tỷ lệ này. Nó dựa vào phần đóng góp sau tháng 12 và các giả định kéo dài trong tương lai. Payback dự báo là tháng 16, không đáp ứng yêu cầu hoàn vốn trong 12 tháng nếu có yêu cầu đó.

**Câu 3:** CAC hòa vốn trong 12 tháng theo đúng phạm vi mô hình xấp xỉ 1.304.188 đồng/khách ban đầu. Đây là trần hòa vốn đóng góp, không phải mức chi tiêu mặc nhiên an toàn. Mức thực thi có thể phải thấp hơn để có vùng đệm cho bất định, chi phí ngoài mô hình và nhu cầu tiền mặt.

**Câu 4:** Có thể kiểm chứng churn 8% có duy trì theo tuổi cohort hay chỉ là giai đoạn đầu; đóng góp 165.000 đồng đã phản ánh đầy đủ chi phí phục vụ khi mở rộng chưa; hoặc CAC 1.500.000 đồng có phải CAC gia tăng thực sự của ngân sách mới không. Câu trả lời tốt nêu rõ dữ liệu cần thu thập, không chỉ ghi “cần theo dõi thêm”.

**Kết luận của phiếu:** Không thông qua mở rộng theo yêu cầu hoàn vốn trong 12 tháng với kịch bản đã cho. Có thể kiểm chứng các biến tác động trong phạm vi thử nghiệm được duyệt rồi tính lại; không lấy tỷ lệ vô hạn 1,375 để ghi đè điều kiện hoàn vốn. Chưa đủ dữ liệu để kết luận về tiền mặt toàn doanh nghiệp vì đề không cung cấp lịch thu chi, chi phí cố định và các cohort cùng tồn tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải ghi “LTV đóng góp trước CAC, chân trời 12 tháng” thay vì chỉ ghi “LTV”?
2. CAC tổng hợp giảm khi tỷ trọng khách tự nhiên tăng có chứng minh kênh trả phí tốt lên không? Vì sao?
3. Vì sao phép chia CAC/đóng góp tháng đầu thường cho hoàn vốn sớm hơn mô hình cohort khi khách rời bỏ và không có tăng đóng góp bù lại?
4. Khi churn tháng cố định là q, vì sao churn năm không mặc định bằng 12q?
5. Khách trả trước một năm có làm LTV đóng góp cả năm được tạo ngay khi thu tiền không? Cần kiểm tra thêm điều gì?
6. Nếu một tính năng làm LTV bình quân tăng sau khi ra mắt, vì sao chưa thể kết luận tính năng gây ra mức tăng đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhãn này xác định dòng giá trị, vị trí CAC và khoảng thời gian cộng đóng góp. Không có nó, người đọc có thể so doanh thu toàn vòng đời của một cohort với đóng góp 12 tháng của cohort khác, hoặc trừ CAC hai lần.
2. Không. Khách tự nhiên làm tăng mẫu số chung và đổi cơ cấu khách; kênh trả phí có thể giữ nguyên hoặc xấu đi. Cần tách chi phí, khách mới và chất lượng khách theo kênh; với quyết định tăng ngân sách, cần thêm CAC gia tăng.
3. Phép chia ngầm giả định mọi khách tiếp tục tạo đóng góp như tháng đầu. Khi khách rời bỏ, mỗi tháng sau cohort tạo ít đóng góp hơn nên phải cộng các kỳ thực tế; nếu LTV giới hạn không đủ CAC thì có thể không có mốc hoàn vốn hữu hạn.
4. Mỗi tháng chỉ phần khách còn lại chịu rủi ro rời bỏ. Giữ chân cả năm là (1 − q)^12, nên churn năm là 1 − (1 − q)^12 theo giả định q cố định; cộng 12q có thể sai và thậm chí vượt 100%.
5. Không. Thu tiền sớm khác cung cấp dịch vụ và tạo đóng góp theo kỳ. Cần tính nghĩa vụ phục vụ, chi phí tương lai, hoàn tiền và lịch thanh toán để phân biệt hoàn vốn tiền mặt với hoàn vốn đóng góp.
6. Có thể cơ cấu phân khúc, giá, kênh hoặc tuổi cohort đã thay đổi. Phải so ở cùng tuổi, cùng định nghĩa và dùng thử nghiệm hoặc thiết kế so sánh phù hợp để tách tác động của tính năng khỏi các thay đổi đồng thời.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị khách hàng, sự kiện khách trả tiền mới và cách loại trùng hoặc tách tái kích hoạt.
- [ ] Ghép cửa sổ chi phí với cohort và giải thích độ trễ bán hàng hoặc quy tắc phân bổ.
- [ ] Liệt kê phạm vi CAC, tách chỉ số quảng cáo thuần và không làm biến mất nhân sự hay công cụ.
- [ ] Tính LTV từ doanh thu thuần trừ chi phí phục vụ, dùng mẫu số khách ban đầu và không trừ CAC trùng.
- [ ] Đồng nhất kỳ ARPA, churn và tỷ lệ chiết khấu; nêu mốc đóng góp đầu kỳ hoặc cuối kỳ.
- [ ] Gắn nhãn quan sát và dự báo cho từng phần, ghi chân trời và mức trưởng thành của cohort.
- [ ] Tìm kỳ hoàn vốn từ đóng góp tích lũy; ghi không đạt trong cửa sổ hoặc không hoàn vốn hữu hạn nếu mô hình cho kết quả đó.
- [ ] Xử lý churn bằng không, churn doanh thu âm và chi phí phát sinh sau hoàn vốn mà không ép công thức c/q.
- [ ] Chạy ít nhất một kịch bản nhiều biến bất lợi; kiểm tra riêng tiền mặt, chi phí cố định và nghĩa vụ trả trước.
- [ ] Ghi tiêu chí quyết định, giả định cần kiểm chứng và dữ liệu cohort hoặc CAC gia tăng phải cập nhật trước nấc mở rộng tiếp theo.

## Kết luận

CAC cho biết chi phí để có khách, LTV ước lượng đóng góp khách mang lại, còn payback cho biết phải chờ bao lâu để thu hồi chi phí thu hút. Một ước lượng đáng dùng luôn đi kèm đơn vị nhất quán, phạm vi chi phí rõ, cohort phù hợp, chân trời cụ thể và danh sách giả định có thể kiểm chứng. Với quản lý sản phẩm, mục tiêu không phải làm tỷ lệ đẹp hơn trên bảng tính mà là chọn thay đổi tạo giá trị bền vững, đủ bằng chứng và phù hợp khả năng tài trợ tăng trưởng.

## Tài liệu tham khảo

- [Stripe — What is the CAC payback period?](https://stripe.com/resources/more/what-is-the-cac-payback-period): Tra định nghĩa hoàn vốn CAC và vai trò của đóng góp/biên lợi nhuận trong ước lượng thời gian thu hồi; đối chiếu lại quy ước cohort của bài trước khi dùng công thức rút gọn.
- [Stripe — CAC in SaaS](https://stripe.com/resources/more/cac-in-saas): Tra phạm vi chi phí thu hút, phân tích theo kênh và quan hệ CAC với giá trị khách hàng trong sản phẩm thuê bao.
- [Google Analytics — Cohort exploration](https://support.google.com/analytics/answer/9670133?hl=en): Tra cách xác định cohort, tiêu chí tham gia và theo dõi hành vi theo thời gian; cohort hoạt động trong công cụ không tự thay thế định nghĩa tài khoản trả tiền của mô hình tài chính.
- [Google Ads — About Conversion Lift](https://support.google.com/google-ads/answer/12003020?hl=en): Tra thiết kế nhóm thử nghiệm/đối chứng để đo chuyển đổi gia tăng, phân biệt tác động nhân quả với báo cáo quy nguồn quảng cáo.

Các nguồn cung cấp định nghĩa và phương pháp tham khảo; không dùng benchmark của nhà cung cấp làm ngưỡng LTV/CAC hoặc hoàn vốn chung cho mọi doanh nghiệp.
