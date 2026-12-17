# Lập metric tree liên kết hành vi người dùng với kết quả kinh doanh

> **Trọng tâm bài học:** Lập cây chỉ số nối hành vi nhận giá trị của người dùng với kết quả kinh doanh, có công thức và phạm vi đo kiểm chứng được. **Nguyên tắc cốt lõi:** Phân biệt đẳng thức với giả thuyết tác động và mô hình dự báo; chỉ dùng cây để cam kết kết quả sau khi kiểm tra dữ liệu, giả định và chỉ số bảo vệ.

## Mục tiêu học tập

- Chọn chỉ số gốc và ghi rõ đơn vị phân tích, kỳ báo cáo, các khoản tính hoặc loại trừ.
- Phân loại từng mối nối trên cây thành đẳng thức, giả thuyết hoặc mô hình ước lượng.
- Dựng cây có ít nhất hai tầng phân rã và đối chiếu được đơn vị, số tổng, tử số và mẫu số.
- Tính tác động của các kịch bản độc lập mà không cộng trùng lợi ích hoặc bỏ sót thay đổi chi phí.
- Thiết kế thẻ chỉ số, quy tắc xử lý mẫu số bằng 0 và điều kiện nghiệm thu trước khi ưu tiên một thử nghiệm.

Một nhóm sản phẩm có thể tăng số lượt mở ứng dụng, số lần bấm nút và cả tỷ lệ hoàn tất biểu mẫu mà vẫn không tạo thêm giá trị kinh doanh. Nguyên nhân thường nằm ở khoảng trống giữa việc người dùng **làm một thao tác** và việc họ **nhận được giá trị để tiếp tục sử dụng hoặc trả tiền**.

Metric tree, hay cây chỉ số, giúp làm rõ khoảng trống đó. Cây bắt đầu từ một kết quả cần đạt, phân rã thành những yếu tố đóng góp, rồi nối tới các hành vi mà nhóm có thể tác động. Khi các mối nối được định nghĩa rõ, cây trở thành công cụ để chọn vấn đề, đặt giả thuyết, ưu tiên cơ hội và đọc kết quả sau khi ra mắt.

Các số liệu bên dưới là **dữ liệu giả định phục vụ học tập**, không phải chuẩn tham chiếu của thị trường.

## 1. Metric tree trả lời câu hỏi gì?

Một cây hữu ích trả lời được ba câu hỏi nối tiếp:

1. **Kết quả nào cần thay đổi?** Ví dụ: tăng lãi đóng góp của các đơn hàng đã phục vụ.
2. **Kết quả đó thay đổi qua những yếu tố nào?** Ví dụ: nhiều người mua hơn, mua thường xuyên hơn hoặc tạo lãi đóng góp cao hơn trên mỗi đơn.
3. **Hành vi và trải nghiệm nào có thể làm các yếu tố đó thay đổi?** Ví dụ: người mua tìm được hàng phù hợp, thanh toán thành công, nhận đúng hàng và quay lại mua.

Cây chỉ số không tự trả lời câu hỏi “nên xây tính năng gì”. Nó cho biết cần điều tra nhánh nào và giả định nào phải được kiểm chứng trước khi đưa một giải pháp vào lộ trình.

| Công cụ | Câu hỏi chính | Quan hệ với metric tree |
|---|---|---|
| Dashboard | Chuyện gì đang xảy ra? | Hiển thị các nút được chọn từ cây và các cảnh báo chất lượng dữ liệu. |
| Funnel, hay phễu | Người dùng rời khỏi chuỗi bước nào? | Là một cách phân rã một nhánh chuyển đổi, không thay thế toàn bộ cây. |
| North Star Metric | Giá trị sản phẩm cốt lõi nào cần được theo dõi dài hạn? | Có thể xuất hiện trên cây, nhưng không mặc nhiên là kết quả tài chính hoặc chỉ số gốc cho mọi quyết định. |
| Metric tree | Các chỉ số liên kết với nhau ra sao? | Làm rõ cấu trúc đóng góp và các giả thuyết về tác động. |

**Ví dụ:** số đơn được giao đúng, đủ và đúng hẹn có thể phản ánh giá trị nhận được tốt hơn số lần thêm hàng vào giỏ. Tuy nhiên, nếu chi phí phục vụ mỗi đơn vượt phần thu về, chỉ tăng số đơn vẫn chưa giải quyết được mục tiêu kinh doanh. Cây cần thể hiện cả giá trị người dùng lẫn điều kiện kinh tế để cung cấp giá trị đó bền vững.

## 2. Đọc đúng ba loại mối nối

Một sai lầm nguy hiểm là vẽ mọi mũi tên như thể chúng đều chứng minh quan hệ nhân quả. Hãy gắn nhãn mối nối ngay từ lúc dựng cây.

### 2.1. Mối nối đẳng thức

Đây là quan hệ đúng theo định nghĩa và phạm vi đã thống nhất.

```text
Số đơn giao thành công
= Số người mua có ít nhất một đơn giao thành công
  × Số đơn giao thành công bình quân trên một người mua
```

Nếu có 10.000 người mua và 20.000 đơn, số đơn bình quân là 2. Công thức đúng vì các đại lượng dùng chung tập đơn, tập khách và kỳ báo cáo. Đây là phép phân rã để chẩn đoán, không chứng minh rằng có thể làm tăng tần suất mà không làm thay đổi các yếu tố khác.

Một đẳng thức khác có thể là phép cộng:

```text
Người mua trong tháng
= Người mua lần đầu trong tháng + Người mua đã từng mua trước tháng đó
```

Hai nhóm phải không giao nhau và phải bao phủ toàn bộ tập người mua. Nếu một người vừa mua lần đầu vừa mua lại trong cùng tháng, người đó vẫn chỉ thuộc nhóm “mua lần đầu trong tháng” theo cách phân nhóm này.

### 2.2. Mối nối giả thuyết tác động

Đây là quan hệ cần bằng chứng, không phải phép toán:

```text
Nhận hàng đúng hẹn hơn
  --[giả thuyết]--> Có nhiều người quay lại mua hơn
```

Người có đơn đúng hẹn có thể vốn sống ở khu vực phục vụ tốt hơn hoặc thuộc phân khúc trung thành hơn. Chênh lệch mua lại quan sát được chưa đủ để kết luận việc thay đổi giao hàng sẽ tạo ra toàn bộ chênh lệch đó.

Hãy ghi cho mối nối này:

- Cơ chế dự kiến: điều gì thay đổi trong trải nghiệm và vì sao người dùng sẽ phản ứng?
- Bằng chứng hiện có: nghiên cứu người dùng, dữ liệu phân khúc, thử nghiệm trước đó.
- Khoảng trễ: tác động xuất hiện ngay, sau một chu kỳ mua hay sau vài tháng?
- Cách kiểm chứng tiếp: thử nghiệm có đối chứng khi phù hợp, hoặc phương pháp đánh giá khác nêu rõ hạn chế.

### 2.3. Mối nối mô hình ước lượng

Mô hình dùng tỷ lệ quan sát được hoặc giả định để dự báo một cơ hội:

```text
Số đơn tăng thêm dự kiến
≈ Số lượt bắt đầu checkout đủ điều kiện
  × Mức tăng tuyệt đối của tỷ lệ thanh toán thành công
  × Tỷ lệ giao thành công sau thanh toán
```

Dấu “≈” nhắc người đọc rằng dự báo phụ thuộc vào giả định: lượng truy cập không đổi, đơn hàng phát sinh thêm không bị thay thế từ kênh khác, tỷ lệ giao thành công còn giữ được và hệ thống đủ năng lực phục vụ.

**Quy ước nên dùng:** ghi `[=]` cho đẳng thức, `[H]` cho giả thuyết và `[M]` cho mô hình. Nếu không thể giải thích ý nghĩa một mũi tên, chưa nên dùng nó làm cơ sở cam kết mục tiêu.

## 3. Dựng cây từ một quyết định, không từ danh sách dữ liệu sẵn có

### Bước 1: Viết mục tiêu và ranh giới

Bắt đầu bằng một câu cụ thể:

> Trong quý tới, tìm cơ hội tăng lãi đóng góp trước chi phí thu hút khách và chi phí cố định của kênh ứng dụng, đồng thời giữ chất lượng đơn hàng và niềm tin của người mua.

Sau đó làm rõ:

- Sản phẩm, kênh, thị trường và phân khúc nằm trong phạm vi.
- Đơn vị phân tích: người dùng, tài khoản, cửa hàng, đơn hàng hay giao dịch.
- Kỳ báo cáo và múi giờ.
- Chỉ số gốc là số tại một thời điểm hay số phát sinh trong một khoảng thời gian.
- Các khoản được tính, bị loại và dữ liệu chưa thể ghi nhận.

Không chọn chỉ số gốc chỉ vì nó đã có trên dashboard. “Số phiên truy cập” dễ đo nhưng không nhất thiết đại diện cho kết quả mà nhóm chịu trách nhiệm.

### Bước 2: Viết phương trình trước khi vẽ

Thử biểu diễn chỉ số gốc bằng những đại lượng có ý nghĩa kinh doanh:

```text
Lãi đóng góp
= Tổng doanh thu thuần của tập đơn - Tổng chi phí biến đổi của tập đơn
= Số đơn × Lãi đóng góp bình quân/đơn
= Số người mua × Số đơn/người mua × Lãi đóng góp bình quân/đơn
```

Kiểm tra đơn vị:

```text
người × đơn/người × đồng/đơn = đồng
```

Nếu đơn vị không khớp, công thức có vấn đề. Nếu các tập đối tượng hoặc cửa sổ thời gian không khớp, công thức cũng có thể sai dù đơn vị vẫn khớp.

### Bước 3: Chọn mức phân rã phục vụ quyết định

Phân rã đến khi mỗi nhánh đủ cụ thể để điều tra hoặc giao trách nhiệm, không phải đến khi không còn gì để chia.

- “Tăng doanh thu” còn quá rộng để giao thành một vấn đề sản phẩm.
- “Tăng tỷ lệ thanh toán thành công của checkout đủ điều kiện trên thiết bị di động” có thể dẫn tới nghiên cứu và thử nghiệm cụ thể.
- “Tăng số lần bấm nút màu xanh” quá gần giao diện và chưa thể hiện giá trị nhận được.

Một nút lá tốt thường có định nghĩa đo được, người phụ trách, giả thuyết về đòn bẩy và hành động tiếp theo khi nó lệch kỳ vọng. Nhóm không cần kiểm soát hoàn toàn chỉ số đó; nếu nó phụ thuộc vận hành hoặc thanh toán, cây phải làm rõ phần phối hợp thay vì gán toàn bộ trách nhiệm cho Product.

### Bước 4: Nối hành vi nhận giá trị vào các nhánh

Chọn hành vi phản ánh một việc người dùng thực sự muốn hoàn thành. Ví dụ:

- Tìm được mặt hàng phù hợp và còn hàng.
- Hoàn tất một lần thanh toán hợp lệ.
- Nhận đúng hàng trong thời gian đã hứa.
- Quay lại đặt một đơn mới khi phát sinh nhu cầu.

Các thao tác như cuộn trang, mở thông báo hoặc bấm nút có thể hữu ích để chẩn đoán. Chỉ giữ chúng trên cây chính nếu giải thích được chúng liên quan tới hành vi nhận giá trị nào và nhóm sẽ quyết định gì từ chúng.

### Bước 5: Thêm thước đo bảo vệ và hợp đồng dữ liệu

Mục tiêu tăng trưởng cần đi cùng giới hạn không được đánh đổi, như tỷ lệ hoàn tiền, khiếu nại, lỗi thanh toán hoặc chi phí phục vụ. Mỗi chỉ số quan trọng cũng cần một định nghĩa chung để các đội không đo cùng tên nhưng khác ý nghĩa.

## 4. Sản phẩm mẫu: metric tree cho ứng dụng bán hàng tiêu dùng

### 4.1. Chốt phạm vi trước khi tính

Một nhà bán lẻ muốn cải thiện hiệu quả kênh ứng dụng. Trong ví dụ này:

- Kỳ báo cáo là tháng 4, dùng một múi giờ đã thống nhất.
- Tập đơn gồm những đơn thuộc kênh ứng dụng, đã giao thành công trong tháng 4.
- Số liệu được đối soát tại ngày thứ 14 sau khi tháng kết thúc; điều chỉnh phát hiện muộn hơn được ghi nhận qua quy trình cập nhật lại báo cáo.
- Người mua là tài khoản đã được hợp nhất định danh theo quy tắc chung và có ít nhất một đơn trong tập đơn trên.
- Doanh thu thuần gồm giá trị hàng và phí giao hàng nhà bán lẻ được hưởng, sau giảm giá do nhà bán lẻ tài trợ và hoàn tiền đã ghi nhận, không gồm thuế thu hộ.
- Chi phí biến đổi trong cây gồm giá vốn, soạn/đóng gói/giao hàng và chi phí giao dịch/phục vụ trực tiếp được quy về cùng tập đơn theo quy tắc đã thống nhất.
- Chỉ số gốc **chưa trừ chi phí thu hút khách và chi phí cố định**. Nó không phải lợi nhuận ròng của doanh nghiệp. Muốn quyết định về tổng lợi nhuận phải mở rộng phạm vi chi phí.

Các định nghĩa trên không phải cách hạch toán duy nhất. Điều quan trọng là dùng một cách nhất quán, công khai những khoản chưa tính và không đổi định nghĩa âm thầm khi so sánh các kỳ.

### 4.2. Cây phân rã bằng công thức

Sơ đồ sau đọc từ chỉ số cha xuống thành phần. Mũi tên liền có nhãn `[=]` là phân rã theo công thức ghi trong nút cha, **không phải hướng nhân quả**; mũi tên nét đứt `[H]` đi từ can thiệp tới hành vi cần kiểm chứng.

```mermaid
flowchart TD
    R["Lãi đóng góp tháng = Số đơn × Lãi bình quân mỗi đơn"]
    O["Số đơn giao thành công = Người mua × Tần suất"]
    U["Người mua có đơn giao thành công trong tháng"]
    F["Tần suất: đơn giao thành công mỗi người mua"]
    M["Lãi bình quân mỗi đơn = Doanh thu thuần mỗi đơn - Chi phí mỗi đơn"]
    V["Doanh thu thuần bình quân mỗi đơn"]
    C["Chi phí biến đổi bình quân mỗi đơn"]
    N["Đặt lại và điều chỉnh giỏ cũ ít công sức hơn"]
    R -->|"[=] thành phần tích"| O
    R -->|"[=] thành phần tích"| M
    O -->|"[=] thành phần tích"| U
    O -->|"[=] thành phần tích"| F
    M -->|"[=] số bị trừ"| V
    M -->|"[=] số trừ"| C
    N -.->|"[H] mua lại khi có nhu cầu"| F
```

Nhánh giả thuyết chỉ có nghĩa khi xác định tập người đủ điều kiện, khoảng trễ và cách kiểm chứng; không thay nó bằng phép nhân. Bản chi tiết của phần đẳng thức để bàn giao cho người phân tích:

```text
Lãi đóng góp trước chi phí thu hút khách và chi phí cố định [đồng/tháng]
[=] Số đơn giao thành công × Lãi đóng góp bình quân/đơn
│
├── Số đơn giao thành công [đơn/tháng]
│   [=] Người mua trong tháng × Đơn bình quân/người mua
│   │
│   ├── Người mua trong tháng [người/tháng]
│   │   [=] Người mua lần đầu + Người mua đã từng mua trước tháng
│   │
│   └── Đơn bình quân/người mua [đơn/người trong tháng]
│       [=] Tổng số đơn của tập báo cáo / Người mua trong tháng
│
└── Lãi đóng góp bình quân/đơn [đồng/đơn]
    [=] Doanh thu thuần bình quân/đơn - Chi phí biến đổi bình quân/đơn
    │
    ├── Doanh thu thuần bình quân/đơn
    │   [=] Tổng doanh thu thuần của tập đơn / Tổng số đơn
    │
    └── Chi phí biến đổi bình quân/đơn
        [=] Giá vốn/đơn
          + Soạn, đóng gói, giao hàng/đơn
          + Giao dịch, phục vụ trực tiếp/đơn
```

Mọi giá trị bình quân trong nhánh cuối đều lấy trên **cùng tổng số đơn**. Vì vậy, hiệu của hai giá trị bình quân bằng lãi đóng góp bình quân. Không lấy doanh thu bình quân của một nhóm đơn trừ chi phí bình quân của nhóm đơn khác.

Nếu không có đơn trong kỳ, các chỉ số “trên mỗi đơn” không xác định. Báo `N/A`, không tự gán 0 rồi coi phương trình phân rã bằng tỷ lệ vẫn sử dụng được. Khi đó hãy đọc số tổng và nguyên nhân không phát sinh đơn.

### 4.3. Các nhánh hành vi và giả thuyết

```text
Giảm checkout bị lỗi kỹ thuật
  --[H]--> Tăng thanh toán thành công
  --[H]--> Tăng số đơn giao thành công, nếu khâu phục vụ đáp ứng được

Giúp khách tìm đúng hàng còn bán
  --[H]--> Tăng số khách hoàn tất đơn đầu tiên
  --[H]--> Tăng số người mua lần đầu

Giao đúng hàng và đúng hẹn
  --[H]--> Tăng tỷ lệ mua lại trong một cửa sổ theo dõi cố định
  --[H]--> Tăng số người mua quay lại hoặc tần suất mua trong các kỳ sau
```

Nhánh thứ ba có độ trễ. Không nhân ngay tỷ lệ mua lại 30 ngày với số người mua tháng hiện tại để tuyên bố có thêm từng đó người mua trong cùng tháng. Cần xác định cohort, tức nhóm người bắt đầu từ cùng một mốc, và chờ đủ cửa sổ theo dõi.

Một hành vi có thể ảnh hưởng nhiều nhánh. Giao hàng đáng tin cậy vừa có thể tăng mua lại vừa giảm hoàn tiền. Hãy đặt một nút chung hoặc dùng liên kết tham chiếu, thay vì sao chép nó thành hai “cơ hội độc lập” rồi cộng toàn bộ lợi ích hai lần.

### 4.4. Tính cây với số liệu giả định

| Đại lượng trong tháng | Giá trị |
|---|---:|
| Người mua có đơn giao thành công | 10.000 người |
| Đơn bình quân/người mua | 2 đơn |
| Tổng đơn giao thành công | 20.000 đơn |
| Doanh thu thuần bình quân/đơn | 250.000 đồng |
| Giá vốn bình quân/đơn | 180.000 đồng |
| Soạn, đóng gói, giao hàng bình quân/đơn | 30.000 đồng |
| Giao dịch, phục vụ trực tiếp bình quân/đơn | 10.000 đồng |

Từ đó:

```text
Chi phí biến đổi/đơn = 180.000 + 30.000 + 10.000 = 220.000 đồng
Lãi đóng góp/đơn = 250.000 - 220.000 = 30.000 đồng
Lãi đóng góp tháng = 10.000 × 2 × 30.000 = 600.000.000 đồng
```

Cây giúp thấy vì sao chỉ nhìn doanh thu có thể gây nhầm. Một chương trình khuyến mại có thể làm số đơn tăng, nhưng giảm giá và chi phí phục vụ bổ sung lại ăn vào phần lãi đóng góp.

### 4.5. Hồ sơ đầu ra và quy tắc nghiệm thu

Sản phẩm bàn giao của nhóm là cây ở trên, định nghĩa tập đơn ở mục 4.1 và bảng quyết định dưới đây. Dữ liệu gốc được tổng hợp từ hệ thống đơn hàng và đối soát tài chính, không suy ra số tiền từ số lần bấm trên ứng dụng.

| Thành phần bàn giao | Nội dung đã chốt cho ca giả định |
|---|---|
| Quyết định cần hỗ trợ | Chọn nhánh điều tra để tăng lãi đóng góp kênh ứng dụng, chưa phê duyệt tính năng hoặc cam kết mức tăng. |
| Thẻ chỉ số gốc | Lãi đóng góp của tập đơn giao thành công trong tháng 4; đơn vị đồng; trước chi phí thu hút khách và chi phí cố định; đối soát tại ngày thứ 14 sau cuối tháng. |
| Công thức và giá trị gốc | `20.000 × (250.000 - 220.000) = 600 triệu đồng`; số đơn cũng khớp `10.000 × 2`. |
| Giả thuyết hành vi | Giảm công sức điều chỉnh giỏ cũ có thể tăng mua lại khi có nhu cầu; liên kết `[H]`, chưa có bằng chứng tác động trong ca này. |
| Định nghĩa kết quả hành vi | Cohort riêng gồm tài khoản hợp lệ có đơn kênh ứng dụng giao thành công trong tuần đầu tháng 5. Mốc của mỗi tài khoản là lúc giao đơn đầu tiên của họ trong tuần đó. Tử số là tài khoản có ít nhất một đơn khác giao thành công trong 30 ngày sau mốc; mẫu số là toàn bộ tài khoản cohort, mỗi tài khoản tính một lần. Chờ đủ 30 ngày và độ trễ nạp đã công bố. Không nhân tỷ lệ này vào báo cáo tháng 4. |
| Thước đo bảo vệ dự kiến | Hoàn tiền và lãi đóng góp/đơn trong nhóm được tác động, kèm kiểm tra đặt nhầm hàng cũ; chưa kết luận an toàn khi chưa thống nhất ngưỡng và thời gian theo dõi. |
| Trách nhiệm và bước tiếp | PM ghi giả thuyết và quyết định điều tra; người phân tích xác nhận công thức, định danh, cohort; vận hành và tài chính đối chiếu đơn, chi phí, hoàn tiền trước khi PM lập kế hoạch thử nghiệm. |

Quy tắc chấp nhận đầu ra có thể chuyển thẳng thành kiểm tra:

| Điều kiện đầu vào | Kết quả phải nhận được | Quyết định |
|---|---|---|
| Cùng tập 20.000 đơn đã đối soát, các số ở mục 4.4 không đổi | Lãi/đơn 30.000 đồng; lãi tổng 600 triệu đồng; chênh lệch đối chiếu bằng 0 theo đơn vị đồng của ví dụ | Cho phép dùng đường cơ sở để tính kịch bản, chưa xác nhận quan hệ nhân quả. |
| Tổng số đơn trên dashboard khác hệ thống nguồn hoặc chi phí thiếu một nhóm | Đánh dấu chưa đạt chất lượng dữ liệu, ghi rõ phần lệch và nguồn cần sửa | Dừng ước lượng cơ hội từ nhánh bị sai; không coi lệch do dữ liệu là tăng trưởng. |
| Kỳ không có đơn và các tổng doanh thu, chi phí được xác nhận đều bằng 0 | Lãi tổng bằng 0; lãi/đơn, tần suất và tỷ lệ có mẫu số 0 là `N/A` | Đọc nguyên nhân không phát sinh đơn; không hiển thị tỷ lệ tăng trưởng từ nền 0. |
| Hoàn tiền đến sau mốc đối soát | Ghi phiên bản điều chỉnh, giá trị cũ/mới và thời điểm cập nhật trên cùng tập đơn gốc | Tính lại lãi đóng góp và đánh giá lại quyết định nếu thay đổi đáng kể. |

Ba điểm thiết kế quan trọng:

1. **Tập đơn thống nhất:** Mọi giá trị bình quân lấy cùng 20.000 đơn nên phép trừ lãi/đơn có nghĩa; không trộn doanh thu tháng đặt hàng với chi phí tháng giao hàng.
2. **Tách phép toán khỏi hành vi:** Tần suất nằm trong đẳng thức, nhưng việc làm giỏ cũ dễ dùng hơn chỉ là giả thuyết. Cách tách này ngăn nhóm biến độ nhạy số học thành lời hứa về tính năng.
3. **Kết quả đi cùng khả năng kiểm tra:** Bảng quy tắc chỉ rõ số phải khớp, nguồn đối chiếu và lúc phải dừng; người nhận có thể nghiệm thu mà không cần người vẽ cây giải thích miệng.

Ngoại lệ hoàn tiền muộn cho thấy cây phải có quản lý phiên bản dữ liệu. Không âm thầm đổi giá trị gốc của tháng 4 rồi so với kịch bản vẫn dùng phiên bản cũ.

## 5. Dùng cây để tìm cơ hội và ưu tiên thử nghiệm

### 5.1. Tách độ nhạy số học khỏi khả năng tạo ra thay đổi

Giữ các yếu tố khác không đổi, nhóm có ba kịch bản minh họa:

| Kịch bản độc lập | Cách tính lãi đóng góp mới | Chênh lệch so với 600 triệu đồng |
|---|---:|---:|
| Số người mua tăng 5% | 10.500 × 2 × 30.000 = 630 triệu | +30 triệu |
| Tần suất tăng 10% | 10.000 × 2,2 × 30.000 = 660 triệu | +60 triệu |
| Lãi đóng góp/đơn tăng 2.000 đồng | 10.000 × 2 × 32.000 = 640 triệu | +40 triệu |

Bảng này cho thấy độ nhạy, chưa phải thứ tự ưu tiên. Nhánh đem lại mức tăng số học cao nhất có thể khó thay đổi, ít bằng chứng, chi phí lớn hoặc gây rủi ro cho giá trị người dùng.

Nếu tăng tần suất lên 2,2 nhờ khuyến mại nhưng lãi đóng góp/đơn giảm còn 28.000 đồng:

```text
Lãi đóng góp mới = 10.000 × 2,2 × 28.000 = 616 triệu đồng
Tăng thực tế trong kịch bản = 16 triệu đồng, không phải 60 triệu đồng
```

Không cộng phần tăng 5% người mua và 10% tần suất thành đúng 15% kết quả. Nếu cả hai cùng xảy ra và lãi đóng góp/đơn giữ nguyên, hệ số kết hợp là `1,05 × 1,10 = 1,155`, tức tăng 15,5%. Những thay đổi trong thực tế còn có thể phụ thuộc lẫn nhau, làm giả định “giữ nguyên yếu tố khác” không còn đúng.

### 5.2. Đi từ chỗ rơi rụng đến một giả thuyết sản phẩm

Giả sử nhóm xác định một cohort riêng gồm **5.000 checkout bắt đầu trong một tuần**. Mỗi `checkout_id` được tính một lần; mỗi đơn liên kết về một checkout gốc. Theo dõi từng checkout trong 14 ngày từ lúc bắt đầu:

- 50% có thanh toán thành công trong cửa sổ đó.
- Trong số checkout thanh toán thành công, 80% dẫn tới một đơn giao thành công trong cùng cửa sổ theo dõi.
- Mỗi checkout trong ví dụ chỉ có tối đa một đơn giao thành công.

Với cách định nghĩa lồng nhau này:

```text
Đơn giao thành công của cohort = 5.000 × 50% × 80% = 2.000 đơn
```

Đây là phân rã của **cohort checkout**, không phải cách tính trực tiếp số đơn giao trong tháng 4. Đơn có thể bắt đầu checkout cuối tháng trước hoặc được giao ở tháng sau. Hai báo cáo phải được đối chiếu theo các mốc thời gian tương ứng, không ghép tùy ý.

Nghiên cứu tiếp có thể cho thấy người dùng gặp lỗi khi điền địa chỉ. Khi đó giả thuyết sản phẩm cần cụ thể:

> Nếu giúp người mua kiểm tra và sửa địa chỉ trước bước thanh toán, tỷ lệ checkout thanh toán thành công trong phân khúc gặp lỗi địa chỉ sẽ tăng, mà không làm tăng giao sai địa chỉ hoặc chi phí phục vụ.

Nếu mô hình kỳ vọng tỷ lệ thanh toán của **toàn cohort đủ điều kiện này** tăng từ 50% lên 55%, trong khi các điều kiện khác giữ nguyên:

```text
Mức tăng tuyệt đối = 55% - 50% = 5 điểm phần trăm
Mức tăng tương đối = 5 / 50 = 10%
Đơn tăng thêm dự kiến = 5.000 × 0,05 × 0,80 = 200 đơn
Lãi đóng góp tăng thêm dự kiến = 200 × 30.000 = 6 triệu đồng
```

Sáu triệu đồng là kết quả mô hình cho cohort đó, không phải cam kết tăng thêm mỗi tháng. Trước khi mở rộng, cần kiểm tra độ phủ của phân khúc, chi phí thay đổi, mức lãi của đơn tăng thêm, việc khách chỉ chuyển thời điểm/kênh mua và năng lực giao hàng. Nếu giải pháp chỉ tiếp cận một phần cohort thì phải đưa tỷ lệ tiếp cận vào ước lượng, tránh áp dụng tác động cho cả 5.000 checkout.

### 5.3. Ghi đề xuất thử nghiệm bằng một chuỗi ngắn

```text
Vấn đề người dùng:
  Khách không biết địa chỉ nào hợp lệ và phải thử lại nhiều lần.

Nhánh cần tác động:
  Checkout đủ điều kiện → Thanh toán thành công → Đơn giao thành công.

Can thiệp dự kiến:
  Phản hồi lỗi địa chỉ rõ ràng trước khi gửi thanh toán.

Chỉ số chính:
  Tỷ lệ checkout đủ điều kiện thanh toán thành công trong cửa sổ đã chốt.

Chỉ số kết quả theo sau:
  Đơn giao thành công và lãi đóng góp trên mỗi checkout đủ điều kiện.

Chỉ số bảo vệ:
  Giao sai địa chỉ, thanh toán trùng, hoàn tiền, chi phí phục vụ.

Điều kiện kết luận:
  Dữ liệu đủ thời gian theo dõi; kiểm tra tác động cùng độ bất định;
  không có vi phạm giới hạn bảo vệ đã thống nhất trước thử nghiệm.
```

Đừng dừng ở chỉ số gần giao diện nếu kết quả phía sau đi ngược lại. Thanh toán thành công tăng nhưng đơn hủy vì không giao được cũng tăng có thể chỉ là việc chuyển lỗi sang một bước khác.

## 6. Định nghĩa chỉ số để cây có thể vận hành

Cây chỉ có tên chỉ số sẽ nhanh chóng trở thành tranh luận về định nghĩa. Với mỗi nút được dùng để ra quyết định, lập một “thẻ chỉ số”.

| Trường | Câu hỏi phải trả lời |
|---|---|
| Tên và mục đích | Chỉ số đại diện cho kết quả hay hành vi nào? Ai quyết định gì từ nó? |
| Công thức | Tử số, mẫu số, phép cộng hoặc phép nhân cụ thể là gì? |
| Tập đủ điều kiện | Ai được tính? Loại bot, giao dịch thử, nhân viên, gian lận theo quy tắc nào? |
| Định danh và chống trùng | Dùng `user_id`, `account_id`, `checkout_id` hay `order_id`? Nhiều thiết bị được xử lý ra sao? |
| Thời gian | Dùng lúc bắt đầu, thanh toán hay giao hàng? Cửa sổ theo dõi bao lâu? Múi giờ nào? |
| Nguồn dữ liệu | Sự kiện ứng dụng, giao dịch phía máy chủ, hệ thống đơn hàng hay đối soát tài chính? |
| Phân đoạn | Cần tách khách mới/cũ, kênh, thiết bị, khu vực hoặc loại đơn nào? |
| Độ trễ và chất lượng | Khi nào số liệu đủ chín? Xử lý sự kiện đến muộn và điều chỉnh ra sao? |
| Trách nhiệm | Ai chịu trách nhiệm định nghĩa, ai cung cấp dữ liệu và ai hành động? |

Ví dụ với tỷ lệ thanh toán thành công:

```text
Tên: Tỷ lệ checkout đủ điều kiện thanh toán thành công trong 14 ngày.
Đơn vị: % checkout, không phải % người dùng và không phải % lần gọi thanh toán.
Mẫu số: Checkout_id hợp lệ bắt đầu trong cohort đã chốt.
Tử số: Checkout_id thuộc mẫu số có ít nhất một thanh toán thành công
        trong 14 ngày kể từ lúc bắt đầu checkout.
Chống trùng: Thử lại nhiều lần vẫn chỉ tính checkout đó tối đa một lần.
Nguồn xác nhận: Trạng thái thanh toán phía máy chủ đã đối soát theo quy tắc chung.
Độ chín: Chờ đủ 14 ngày cho checkout cuối cohort, cộng độ trễ dữ liệu đã công bố.
```

Trong ví dụ này, một sự kiện nhấn nút “Thanh toán” không đủ để xác nhận thành công. Sự kiện giao diện giúp tìm điểm khó dùng; trạng thái giao dịch xác nhận việc có thực sự thu được tiền theo định nghĩa hay không.

Các kiểm tra kỹ thuật cần thiết cho cây gồm:

- Tổng nhóm con phải khớp nút cha nếu mối nối là phép cộng.
- Tử số phải nằm trong mẫu số nếu báo cáo là một tỷ lệ chuyển đổi lồng nhau.
- Số đơn phải đối chiếu được với hệ thống nguồn, không tăng do gửi lặp sự kiện.
- Tổng tiền và số lượng phải cùng phạm vi; chỉ số tổng hợp từ nhiều nhóm phải dùng trọng số phù hợp.
- Đợt ra mắt có đổi cách phát sự kiện phải được ghi chú, tránh coi thay đổi đo lường là thay đổi hành vi.

Ví dụ, khu vực A có 90/100 checkout thành công, B có 100/200 checkout thành công. Tỷ lệ chung là `190/300 ≈ 63,3%`, không phải trung bình đơn giản của `90%` và `50%`, tức 70%.

## 7. Đọc thay đổi trên cây mà không kết luận vội

### Bắt đầu từ nhánh giải thích được thay đổi

Nếu lãi đóng góp giảm, hãy kiểm tra lần lượt:

1. Số liệu đã đối soát chưa, có đổi định nghĩa hoặc thiếu nguồn dữ liệu không?
2. Số đơn hay lãi đóng góp/đơn thay đổi nhiều hơn?
3. Nếu số đơn giảm, số người mua hay tần suất thay đổi?
4. Nếu lãi/đơn giảm, doanh thu thuần hay nhóm chi phí nào thay đổi?
5. Hiện tượng tập trung ở phân khúc nào và xuất hiện sau sự kiện gì?

Đi theo cây giúp khoanh vùng vấn đề. Việc chỉ ra một nhánh biến động chưa xác định được nguyên nhân gốc; cần tiếp tục kiểm tra giả thuyết bằng dữ liệu và nghiên cứu.

### Phân biệt thay đổi hành vi với thay đổi cơ cấu

Lãi đóng góp/đơn toàn sản phẩm có thể giảm dù từng khu vực đều không xấu đi, nếu tỷ trọng đơn chuyển sang khu vực có chi phí giao cao hơn. Vì vậy cần xem cả:

- Hiệu quả trong từng nhóm tương đồng.
- Tỷ trọng của các nhóm trong tổng.

Tương tự, tỷ lệ chuyển đổi toàn bộ giảm có thể đến từ lượng người mới tăng nhanh, thay vì trải nghiệm của từng nhóm người dùng kém đi. Không vội sửa giao diện chỉ vì chỉ số tổng biến động.

### Kết hợp tốc độ phản hồi với kết quả cuối

Chỉ số hành vi thường phản hồi sớm hơn kết quả kinh doanh. Có thể dùng chúng để phát hiện vấn đề nhanh, nhưng phải theo dõi tiếp chỉ số phía sau:

```text
Checkout ít lỗi hơn hôm nay
→ Thanh toán thành công sau khi đủ cửa sổ theo dõi
→ Giao hàng thành công sau thời gian phục vụ
→ Mua lại sau một chu kỳ nhu cầu
→ Kết quả kinh doanh trong các kỳ tương ứng
```

Không so cohort mới chỉ được theo dõi 3 ngày với cohort cũ đã được theo dõi 30 ngày rồi kết luận chất lượng giảm.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gắn mọi mũi tên thành nhân quả | Cam kết kết quả từ tương quan chưa kiểm chứng. | Ghi loại quan hệ và bằng chứng; đưa giả thuyết quan trọng vào kế hoạch kiểm chứng. |
| Trộn ngày phát sinh và ngày hoàn tất | Nhân các tỷ lệ không cùng cohort, tạo công thức sai. | Chốt mốc bắt đầu, cửa sổ theo dõi và cách nối về kỳ báo cáo. |
| Chỉ chọn chỉ số dễ tăng | Nhiều click, thông báo hoặc phiên hơn nhưng giá trị không tăng. | Ưu tiên hành vi hoàn thành việc có ích, nối tới kết quả và giới hạn bảo vệ. |
| Dùng người dùng và tài khoản lẫn nhau | Một khách doanh nghiệp có nhiều người dùng bị tính thành nhiều khách trả tiền. | Ghi rõ đơn vị phân tích cho từng nút và quan hệ giữa các đơn vị. |
| Chia nhóm chồng lấn | Tổng các nhóm vượt tổng thực tế. | Quy tắc phân nhóm loại trừ nhau, hoặc ghi rõ đây chỉ là các lát cắt không được cộng. |
| Cộng lợi ích của các sáng kiến trùng khách | Kỳ vọng lộ trình bị thổi phồng. | Kiểm tra trùng đối tượng, cùng cơ chế tác động và tương tác giữa các thay đổi. |
| Bỏ chi phí hoặc chất lượng | Tăng đơn bằng giảm giá quá mức hoặc bằng trải nghiệm khó chịu. | Đọc lãi/đơn, hoàn tiền, khiếu nại và các giới hạn đã thống nhất. |
| Cây quá sâu, không ai dùng | Công sức đo lường lớn nhưng không đổi quyết định. | Giữ cây tổng quan gọn; tách nhánh chi tiết theo vấn đề đang điều tra. |

Một cảnh báo riêng về tối ưu sai: tạo thêm bước bắt buộc có thể làm tăng “thời gian tương tác”, nhưng đồng thời làm người dùng mất thời gian và khó hoàn thành việc hơn. Chỉ số nên phản ánh mục đích của sản phẩm, không thưởng cho sự bất tiện do chính sản phẩm tạo ra.

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định riêng; không cộng số liệu hoặc tác động giữa các bài.

### Bài 1. Dựng nhánh đẳng thức và kiểm tra đơn vị

Một ứng dụng có 2.000 người mua trong tháng, bình quân 1,5 đơn giao thành công/người. Trên cùng tập đơn, doanh thu thuần bình quân 220.000 đồng/đơn và chi phí biến đổi 195.000 đồng/đơn. Chỉ số gốc là lãi đóng góp trước chi phí thu hút khách và chi phí cố định.

**Đầu ra:** Viết cây hai tầng từ lãi đóng góp tới số người mua, tần suất, doanh thu và chi phí bình quân. Tính số đơn, lãi/đơn, lãi tổng; ghi đơn vị và hai điều kiện để công thức đúng.

### Bài 2. Chống trùng và nối đúng cohort

Một cohort có 1.200 `checkout_id` hợp lệ bắt đầu trong một tuần. Sau khi mọi checkout đủ 14 ngày theo dõi và dữ liệu đã đối soát, có 1.320 lần gọi thanh toán, nhưng chỉ 720 checkout thanh toán thành công. Trong 720 checkout đó, 576 checkout có một đơn giao thành công trong 14 ngày từ lúc bắt đầu. Mỗi checkout có tối đa một đơn giao thành công.

**Đầu ra:** Tính ba tỷ lệ: thanh toán trên checkout bắt đầu, giao thành công trên checkout đã thanh toán, giao thành công trên checkout bắt đầu. Viết phép nhân nối ba bước và giải thích vì sao không dùng 1.320 làm mẫu số đầu phễu hoặc gán 576 đơn cho tháng giao hàng bất kỳ.

### Bài 3. Xử lý mẫu số bằng 0 và dữ liệu đến muộn

Báo cáo sơ bộ tháng 8 trích lúc 01/09 chưa có đơn, doanh thu và chi phí ghi nhận đều bằng 0. Thỏa thuận dữ liệu cho phép nạp muộn tối đa hai ngày, báo cáo chốt ngày 03/09. Ngày 02/09 nguồn đối soát bổ sung 50 đơn thực tế giao ngày 31/08 của 40 người mua; tổng doanh thu thuần 10 triệu đồng, tổng chi phí biến đổi 9 triệu đồng. Không có đơn hoặc khoản tiền nào khác trong phạm vi bài.

**Đầu ra:** Lập bảng thẻ chỉ số cho hai phiên bản gồm số đơn, người mua, tần suất, lãi/đơn, lãi tổng và nhãn độ chín dữ liệu. Viết quy tắc hiển thị khi mẫu số 0, cách đưa đơn muộn về kỳ báo cáo và một kết luận sai cần ngăn chặn.

### Bài 4. Chọn một nhánh đáng đầu tư

Tiếp tục dùng ứng dụng bán hàng giả định. Một tháng có:

- 8.000 người mua, mỗi người bình quân 1,5 đơn giao thành công.
- Doanh thu thuần bình quân 300.000 đồng/đơn.
- Chi phí biến đổi bình quân 270.000 đồng/đơn.

Hai đề xuất được đưa ra. Đây là **hai kịch bản độc lập**, đều so với cùng số liệu ban đầu:

- **A:** Cải thiện trải nghiệm đặt lại đơn. Mô hình kỳ vọng số người mua không đổi, tần suất tăng lên 1,65 đơn/người, doanh thu và chi phí bình quân/đơn giữ nguyên.
- **B:** Giảm giá để tăng người mua. Mô hình kỳ vọng có 8.800 người mua, tần suất vẫn 1,5; doanh thu thuần/đơn giảm còn 295.000 đồng, chi phí biến đổi/đơn vẫn 270.000 đồng.

Hãy làm bốn việc:

1. Vẽ nhánh đẳng thức từ lãi đóng góp tới người mua, tần suất, doanh thu thuần/đơn và chi phí biến đổi/đơn. Tính số ban đầu.
2. Tính kết quả của A và B, không cộng dồn hai kịch bản.
3. Viết một mối nối giả thuyết từ trải nghiệm đặt lại đơn tới tần suất. Chọn một chỉ số hành vi và hai chỉ số bảo vệ để kiểm tra đề xuất A.
4. Nêu ít nhất ba giả định phải kiểm chứng trước khi đưa mức tăng dự báo thành mục tiêu cam kết.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Cây có thể viết `Lãi đóng góp = Số đơn × Lãi/đơn`, với `Số đơn = Người mua × Đơn/người mua` và `Lãi/đơn = Doanh thu thuần/đơn - Chi phí biến đổi/đơn`. Kết quả: `2.000 × 1,5 = 3.000 đơn`; `220.000 - 195.000 = 25.000 đồng/đơn`; `3.000 × 25.000 = 75 triệu đồng`. Đơn vị cuối là `người × đơn/người × đồng/đơn = đồng`. Các đại lượng phải cùng tập đơn giao thành công, cùng kỳ báo cáo; các giá trị bình quân phải dùng cùng mẫu số 3.000 đơn. Nhờ vậy đây là đẳng thức đối chiếu được, không phải giả thuyết về hành vi.

**Bài 2.** Tỷ lệ thanh toán là `720/1.200 = 60%`; tỷ lệ giao sau thanh toán là `576/720 = 80%`; tỷ lệ giao trên đầu phễu là `576/1.200 = 48%`. Phép nhân `1.200 × 60% × 80% = 576` đúng vì các tập lồng nhau, cùng định danh và cùng cửa sổ theo dõi. 1.320 là số lần gọi, có thể bao gồm thử lại, không phải số checkout đầu phễu. 576 là kết quả cohort theo ngày bắt đầu checkout; cần ngày giao từng đơn để đối chiếu với báo cáo tháng giao hàng.

**Bài 3.** Hai phiên bản cần hiển thị rõ:

| Chỉ số | Bản sơ bộ 01/09 | Bản chốt 03/09 sau bổ sung |
|---|---:|---:|
| Số đơn | 0 | 50 |
| Người mua | 0 | 40 |
| Tần suất | `N/A` | `50/40 = 1,25 đơn/người mua` |
| Lãi/đơn | `N/A` | `(10 - 9) triệu/50 = 20.000 đồng/đơn` |
| Lãi tổng | 0 đồng đã ghi nhận, chưa chốt | 1 triệu đồng |
| Độ chín | Chưa đủ hạn nạp muộn | Đã đủ hạn nạp muộn và đối soát theo dữ kiện bài |

Mẫu số 0 trả `N/A` kèm lý do, không trả 0 cho một tỷ lệ không xác định. Đưa 50 đơn về tháng 8 theo ngày giao 31/08, lưu thời điểm nạp 02/09 và phiên bản cập nhật; không cộng chúng thành doanh số tháng 9. Không kết luận lãi tăng do tính năng hoặc tăng bao nhiêu phần trăm từ 0 lên 1 triệu: đây là thay đổi độ đầy đủ của báo cáo, chưa phải thay đổi hành vi.

**Bài 4.**

Nhánh đẳng thức cần vẽ là `Lãi đóng góp = Người mua × Đơn/người mua × (Doanh thu thuần/đơn - Chi phí biến đổi/đơn)`; mỗi thành phần là một nút con theo cùng kỳ báo cáo và cùng tập đơn.

**Ban đầu:**

```text
Số đơn = 8.000 × 1,5 = 12.000 đơn
Lãi đóng góp/đơn = 300.000 - 270.000 = 30.000 đồng
Lãi đóng góp = 12.000 × 30.000 = 360 triệu đồng
```

**Kịch bản A:**

```text
Số đơn = 8.000 × 1,65 = 13.200 đơn
Lãi đóng góp = 13.200 × 30.000 = 396 triệu đồng
Chênh lệch = +36 triệu đồng, tương đương +10%
```

**Kịch bản B:**

```text
Số đơn = 8.800 × 1,5 = 13.200 đơn
Lãi đóng góp/đơn = 295.000 - 270.000 = 25.000 đồng
Lãi đóng góp = 13.200 × 25.000 = 330 triệu đồng
Chênh lệch = -30 triệu đồng, tương đương khoảng -8,33%
```

Hai đề xuất cùng tạo ra 13.200 đơn trong mô hình nhưng đưa tới kết quả kinh doanh khác nhau. Dựa trên mục tiêu lãi đóng góp và các giả định đã cho, A đáng được điều tra trước. Đây chưa phải quyết định triển khai: còn thiếu chi phí phát triển, bằng chứng tác động, độ bất định và ảnh hưởng tới người dùng.

Một chuỗi giả thuyết cho A có thể là:

> Giúp người mua điều chỉnh nhanh một giỏ hàng cũ sẽ giảm công sức mua lại, từ đó tăng số người hoàn tất đơn tiếp theo khi có nhu cầu, rồi tăng tần suất mua trong kỳ.

Có thể đo tỷ lệ người thuộc cohort đủ điều kiện tạo được đơn tiếp theo trong 30 ngày, với mẫu số và thời điểm đủ điều kiện cố định trước khi so sánh. Đây là chỉ số hành vi hỗ trợ; nó không thay thế phép đo số đơn bình quân/người mua của tháng. Hai chỉ số bảo vệ phù hợp là tỷ lệ đơn mua lại bị hoàn tiền và lãi đóng góp/đơn của nhóm được tác động.

Các giả định cần kiểm chứng gồm: nhu cầu mua có thể tăng thay vì chỉ chuyển đơn từ tháng sau về tháng này; thay đổi không chỉ chuyển đơn từ kênh khác; hàng còn sẵn; hệ thống giao hàng đáp ứng được; người dùng không đặt nhầm hàng cũ; phần đơn tăng thêm có mức lãi như mô hình. Chỉ cần một giả định quan trọng sai, dự báo 36 triệu đồng có thể thay đổi đáng kể.

</details>

## Câu hỏi tự kiểm tra

1. Mối nối `[=]` có chứng minh rằng tăng một thành phần sẽ gây ra tăng chỉ số gốc không? Vì sao?
2. Khi nào có thể cộng các nhóm khách con thành tổng người mua mà không bị đếm trùng?
3. Vì sao số lần bấm nút thanh toán không thay được số checkout thanh toán thành công?
4. Tại sao không lấy trung bình đơn giản các tỷ lệ chuyển đổi của hai khu vực có mẫu số khác nhau?
5. Cây và dashboard khác nhau ở điều gì khi nhóm cần chọn bước điều tra tiếp theo?
6. Nếu thanh toán thành công tăng nhưng lãi đóng góp giảm và hoàn tiền tăng, cần đọc cây và quyết định ra sao?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. **Không.** Đẳng thức mô tả quan hệ theo định nghĩa trên cùng phạm vi; nó không đảm bảo can thiệp vào một yếu tố sẽ giữ các yếu tố khác nguyên vẹn. Ví dụ khuyến mại có thể tăng số đơn nhưng giảm lãi/đơn.
2. Các nhóm phải loại trừ nhau, bao phủ toàn bộ tập người mua và dùng cùng kỳ, cùng quy tắc định danh. Nếu nhóm chồng lấn, cần hợp tập định danh hoặc quy tắc gán mỗi người vào một nhóm trước khi cộng.
3. Một checkout có thể bấm nhiều lần hoặc gọi thanh toán thất bại. Cần dùng định danh chống trùng và trạng thái giao dịch phía máy chủ phù hợp định nghĩa; thao tác trên giao diện chỉ phục vụ chẩn đoán.
4. Tỷ lệ chung phải là tổng tử số chia tổng mẫu số, tương đương trung bình có trọng số theo mẫu số. Trung bình đơn giản cho nhóm nhỏ và lớn trọng lượng như nhau nên có thể làm sai đánh giá toàn sản phẩm.
5. Dashboard cho biết giá trị và biến động; cây biểu diễn công thức hoặc giả thuyết liên kết giữa chúng để khoanh vùng nhánh điều tra. Cây vẫn cần dữ liệu tin cậy từ dashboard hoặc hệ thống nguồn, không thay thế việc thu thập dữ liệu.
6. Kiểm tra độ chín và định nghĩa trước, sau đó đọc số đơn giao thực, lãi/đơn, nguyên nhân hoàn tiền và phân khúc bị ảnh hưởng. Không tuyên bố thành công từ chỉ số thanh toán; nếu vi phạm giới hạn bảo vệ đã chốt thì dừng hoặc thu hẹp theo kế hoạch an toàn, rồi kiểm chứng nguyên nhân trước khi mở rộng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ số gốc ghi rõ quyết định cần hỗ trợ, kênh, đơn vị tiền và phần chi phí chưa tính.
- [ ] Mỗi mối nối được gắn `[=]`, `[H]` hoặc `[M]` và có diễn giải tương ứng.
- [ ] Mọi đẳng thức khớp đơn vị, tập đối tượng và kỳ báo cáo của chỉ số cha.
- [ ] Các nhánh cộng loại trừ nhau và phủ hết tập cha; các lát cắt chồng lấn được đánh dấu không cộng.
- [ ] Mỗi tỷ lệ có tử số thuộc mẫu số, quy tắc định danh chống trùng và cửa sổ theo dõi rõ ràng.
- [ ] Mẫu số 0 hiển thị `N/A`; số tổng 0 được phân biệt với dữ liệu thiếu hoặc chưa đủ độ chín.
- [ ] Số đơn và tiền đã đối chiếu với nguồn đơn hàng, thanh toán, tài chính; có quy tắc cập nhật dữ liệu muộn.
- [ ] Mỗi giả thuyết hành vi ghi cơ chế, bằng chứng, khoảng trễ và phép kiểm chứng tiếp theo.
- [ ] Kịch bản độc lập được tính riêng; kịch bản kết hợp kiểm tra tương tác, độ phủ và nguy cơ đếm trùng lợi ích.
- [ ] Thử nghiệm có chỉ số kết quả và chỉ số bảo vệ kèm mẫu số, ngưỡng, cửa sổ theo dõi và điều kiện dừng đã thống nhất trước khi chạy.
- [ ] Nhánh ưu tiên có người chịu trách nhiệm và hành động tiếp theo; dự báo chưa kiểm chứng được ghi rõ là ước lượng.

## Kết luận: cây tốt phải giúp chọn hành động tiếp theo

Khi kết thúc một buổi lập metric tree, nhóm cần có nhiều hơn một sơ đồ đẹp:

- Một kết quả gốc với phạm vi và định nghĩa rõ.
- Các phép phân rã có thể đối chiếu số tổng, đơn vị và thời gian.
- Một vài hành vi nhận giá trị được nối tới kết quả bằng giả thuyết công khai.
- Chỉ số bảo vệ để không đánh đổi chất lượng hoặc hiệu quả kinh tế.
- Một nhánh ưu tiên điều tra, người phụ trách và cách kiểm chứng tiếp theo.

Hãy bắt đầu từ kết quả cần thay đổi, đi xuống đến hành vi có thể tác động, rồi quay ngược lên để kiểm tra: **nếu hành vi này tăng, điều kiện nào phải đúng để người dùng và doanh nghiệp thực sự nhận thêm giá trị?** Đó là câu hỏi làm cây chỉ số có ích cho quản lý sản phẩm.

## Tài liệu tham khảo

- [Mixpanel Docs — Metric Tree](https://docs.mixpanel.com/docs/metric_tree). Tra cứu cách liên kết input/output metrics, bổ sung định nghĩa và người chịu trách nhiệm; phần giới hạn tương quan nhắc rằng tương quan không chứng minh nhân quả.
- [Amplitude — North Star Playbook: About the North Star Framework](https://www.amplitude.com/books/north-star/about-north-star-framework). Tra cứu khung nối giá trị khách hàng, sản phẩm và kết quả kinh doanh để chọn chỉ số gốc cùng các đầu vào phù hợp.
- [Mixpanel Docs — Funnels Overview](https://docs.mixpanel.com/docs/reports/funnels/funnels-overview). Tra cứu cách đọc chuyển đổi qua chuỗi sự kiện trong cửa sổ thời gian xác định, hỗ trợ định nghĩa nhánh hành vi trên cây.
- [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/). Tra cứu phân loại chỉ số chất lượng dữ liệu, kết quả, chẩn đoán và bảo vệ để tránh kết luận thành công từ một nhánh đơn lẻ.
