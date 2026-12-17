# Thanh toán một bảng kê bằng nhiều phương thức

> **Trọng tâm bài học:** Theo dõi từng khoản thu thành phần của cùng một bảng kê, đồng thời tách phương thức nhận tiền khỏi bên chịu phí. **Nguyên tắc cốt lõi:** Chỉ sự kiện có căn cứ xác nhận mới làm thay đổi thu ròng; đảo, hoàn và điều chỉnh nghĩa vụ phải giữ liên kết nguồn để không thu trùng hoặc hoàn trùng.

## Mục tiêu học tập

- Phân biệt bảng kê phiên bản, bên chịu phí, kế hoạch chia phương thức và khoản thu đã xác nhận trong một ca thu.
- Tính thu ròng, còn phải thu và thu vượt của từng bên từ sổ xác nhận, đảo và hoàn đã hoàn tất.
- Kiểm chứng một luồng thu nhiều phương thức khi có khoản chờ xác nhận, thông tin lặp hoặc đảo một phần.
- Thiết kế đầu ra đối chiếu sau hủy dịch vụ bằng cách liên kết bảng kê mới, nguồn thu và hồ sơ hoàn.
- Xác định thông tin tối thiểu và người chịu trách nhiệm khi bàn giao sai lệch, không mở rộng quyền đọc hồ sơ từ hành vi nộp tiền.

## 1. Phạm vi của bài học

Tại quầy thu tiền, người bệnh có thể thanh toán phần mình chịu của cùng một bảng kê bằng nhiều phương thức. Điều khó không nằm ở việc thêm vài ô nhập số tiền, mà ở việc trả lời nhất quán: bảng kê nào đang được thu, ai chịu khoản nào, từng phần đã được xác nhận hay chưa, và phải xử lý thế nào khi một phần bị đảo hoặc phát sinh hoàn tiền.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế của `BUSINESS_DOMAIN_HEALTHCARE`, trong chương **Thu tiền**. Nội dung tập trung vào bảng kê viện phí, trách nhiệm chi trả, sổ chi tiết thu theo phương thức và đối chiếu nghiệp vụ. Không nhắc lại kỹ thuật BA cơ bản; không mô tả xử lý thanh toán kỹ thuật, giao dịch thật, hay đưa ra tư vấn tài chính, pháp lý, chẩn đoán hoặc điều trị.

Toàn bộ mã, dịch vụ, số tiền và tham chiếu bên dưới là **dữ liệu giả lập phục vụ học tập**. `KENH-GD-B` và `KENH-GD-C` chỉ là nhãn phương thức giả định. Các mã `CFM-*`, `RVL-*`, `RFD-*` là tham chiếu mờ, không chứa thông tin người trả tiền, không dùng để thực hiện bất kỳ hành động thực tế nào.

## 2. Xác định đúng đối tượng trước khi chia phương thức

### 2.1. Không lấy lịch hẹn hoặc mã người bệnh làm đơn vị thu duy nhất

| Đối tượng | Ý nghĩa đối với nghiệp vụ thu tiền | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện đúng người nhận dịch vụ và liên kết lịch sử | Một người chỉ có một khoản phải thu |
| Lịch hẹn | Kế hoạch đến cơ sở | Có lịch hẹn nghĩa là đã phát sinh dịch vụ phải thu |
| Lượt khám | Ngữ cảnh vận hành đã tiếp nhận hoặc cung cấp dịch vụ | Mọi dịch vụ trong lượt đều đã hoàn thành hoặc đều do người bệnh chịu |
| Chỉ định dịch vụ | Yêu cầu cung cấp dịch vụ với trạng thái nghiệp vụ riêng | Có chỉ định nghĩa là đã thu tiền hoặc được phép thu mọi khoản |
| Kết quả | Đầu ra có thể có các phiên bản sửa đổi và quan hệ kế thừa | Sửa kết quả tự động phát sinh khoản thu mới |
| Bảng kê và phiên bản | Tập dòng phí cùng phần phân bổ trách nhiệm đang dùng để thu | Bảng kê chính là xác nhận đã nhận tiền |
| Khoản thu thành phần | Một phần tiền ghi nhận theo một phương thức, gắn với đối tượng được thanh toán | Một khoản thu đã làm xong toàn bộ bảng kê |

Trong bài, mỗi khoản thu được phân bổ cho **một bảng kê và một bên chịu phí**. Nếu cơ sở cho phép một khoản tiền thanh toán nhiều bảng kê, phải có bảng phân bổ riêng; trường hợp đó không được ngầm gộp vào ví dụ này.

### 2.2. Ba câu hỏi phải tách riêng

1. **Ai chịu chi phí?** Người bệnh, bên bảo hiểm, đơn vị bảo lãnh hoặc bên khác theo phân bổ nghiệp vụ đã được duyệt.
2. **Ai thực hiện nộp thay?** Có thể là người bệnh hoặc người nộp thay được xác minh theo quy trình của cơ sở. Người nộp thay không tự động trở thành bên chịu phí.
3. **Nộp bằng phương thức nào?** Tiền mặt hoặc các phương thức được cơ sở chấp nhận và đặt tên trong danh mục nội bộ.

Chẳng hạn, người nhà nộp tiền mặt cho phần người bệnh chịu vẫn là khoản thu của **trách nhiệm người bệnh**, không phải trách nhiệm bảo hiểm. Ngược lại, bảo hiểm có trách nhiệm chịu một khoản không đồng nghĩa với việc cơ sở đã nhận đủ khoản đó. Trạng thái trách nhiệm và trạng thái thực thu phải đọc từ hai tập dữ liệu khác nhau.

## 3. Mô hình nghiệp vụ: một bảng kê, nhiều khoản thu

Mô hình tối thiểu gồm bốn nhóm thông tin:

| Nhóm | Nội dung cần giữ | Mục đích |
|---|---|---|
| Bảng kê phiên bản | Mã bảng kê, mã lượt, phiên bản, dòng phí, số tiền, đơn vị tiền, trạng thái phát hành | Xác định nghĩa vụ ở thời điểm thu |
| Phân bổ trách nhiệm | Mã bên chịu, phần phải chịu, trạng thái xác nhận phân bổ, căn cứ và phiên bản | Không nhầm phần người bệnh với phần bên khác |
| Kế hoạch chia phương thức | Số tiền dự kiến theo từng phương thức, người lập, phiên bản bảng kê tham chiếu | Thể hiện lựa chọn trước thu; chưa phải tiền đã nhận |
| Sổ chi tiết thu | Khoản thu, sự kiện xác nhận/đảo/hoàn, số tiền có dấu, nguồn liên quan, tham chiếu mờ, người ghi nhận | Tính số đã thu ròng và truy nguyên thay đổi |

Một kế hoạch chia tiền có thể có ba dòng nhưng chỉ hai dòng đã được xác nhận. Vì vậy cần hiển thị đồng thời **dự kiến**, **đã xác nhận**, **đang chờ làm rõ** và **còn phải thu**, thay vì một nhãn chung “đã thanh toán”.

Sổ trong bài là sổ chi tiết nghiệp vụ phục vụ phân tích, không phải mô hình sổ kế toán tổng hợp. Một tham chiếu mờ chỉ giúp tìm đúng chứng cứ nghiệp vụ trong phạm vi phân quyền; bản thân chuỗi mã không chứng minh tiền đã được nhận.

```mermaid
flowchart TD
    A[Chọn đúng bảng kê và phiên bản] --> B[Xác định phần từng bên chịu]
    B --> C[Lập kế hoạch chia phương thức cho phần cần thu]
    C --> D[Ghi nhận trạng thái từng khoản thành phần]
    D --> E{Có căn cứ xác nhận?}
    E -->|Chưa đủ| F[Giữ chờ làm rõ và giao người phụ trách]
    E -->|Có| G[Ghi sự kiện vào sổ chi tiết]
    F --> D
    G --> H[Tính đã thu ròng và phần còn phải thu]
    H --> I{Đã đủ phần đang thu?}
    I -->|Chưa| J[Hiển thị số còn thiếu]
    I -->|Đủ| K[Hoàn tất phần thu của bên đó]
    K --> L[Đối chiếu theo phương thức và bảng kê]
    J --> C
```

Việc hoàn tất phần người bệnh không tự đóng khoản phải thu của bảo hiểm. Quyết định cho tiếp tục một bước vận hành khác phải theo quy trình đã được phê duyệt của cơ sở, không suy trực tiếp từ một nhãn thanh toán tổng quát và không thay thế quyết định chuyên môn.

## 4. Quy tắc số tiền và trạng thái

### 4.1. Công thức theo một bên chịu phí

Ký hiệu cho một bảng kê, một bên chịu phí và cùng một thời điểm chốt:

- `O`: nghĩa vụ hiện hành đã được xác nhận theo phiên bản bảng kê đang có hiệu lực.
- `C`: tổng các xác nhận thu đã được chấp nhận vào sổ.
- `V`: tổng số tiền đảo có hiệu lực, có liên kết đến xác nhận thu gốc.
- `F`: tổng số tiền hoàn đã hoàn tất, có liên kết đến khoản thu gốc.
- `N`: số đã thu ròng còn được phân bổ cho bên đó trên bảng kê.

```text
N = C - V - F
Còn phải thu = max(O - N, 0)
Thu vượt cần xử lý = max(N - O, 0)
```

Trong phạm vi bài, không có tạm ứng, chuyển phân bổ giữa bảng kê, giảm trừ khác hoặc nhiều loại tiền. Nếu bổ sung các nghiệp vụ đó, phải mở rộng mô hình một cách tường minh, không nhét vào cột “điều chỉnh khác”.

Khoản đang chờ xác nhận không nằm trong `C`; yêu cầu hoàn đang chờ phê duyệt hoặc chưa hoàn tất không nằm trong `F`. Tuy nhiên, số tiền hoàn đã được duyệt nhưng chưa hoàn tất phải được theo dõi riêng để không được lập thêm yêu cầu hoàn cho cùng một phần tiền.

Tất cả ví dụ dùng VND nguyên đồng. Việc chia phương thức không tạo thêm phí hay tự làm tròn từng phần đến mức thay đổi tổng. Nếu có chênh lệch làm tròn từ quy tắc bảng kê, phải thể hiện ở nơi xác định nghĩa vụ với căn cứ được duyệt, không sửa số tiền đã nhận để ép khớp.

### 4.2. Không trộn ba loại trạng thái

| Tầng trạng thái | Ví dụ trong mô hình bài học | Ý nghĩa |
|---|---|---|
| Một khoản thu thành phần | Dự kiến, chờ xác nhận, đã xác nhận, không thành công, đã đảo một phần/toàn bộ | Kết quả của phần thu cụ thể |
| Phần trách nhiệm trên bảng kê | Chưa thu, thu một phần, đủ, thu vượt, đang chờ xác định nghĩa vụ | So sánh nghĩa vụ hiện hành với số thu ròng |
| Đối soát | Chưa đối chiếu, khớp, có sai lệch, đang xử lý | Chất lượng đối chiếu chứng cứ và các sổ liên quan |

Một khoản đã xác nhận có thể còn chưa đối soát. Một phần trách nhiệm có thể đang đủ nhưng còn một thông tin trùng cần kiểm tra. Do đó, điều kiện đóng phần thu trong ví dụ là: số thu ròng bằng nghĩa vụ, không còn khoản thành phần chưa rõ có thể ảnh hưởng số tiền, và có đủ chứng từ nghiệp vụ theo quy trình giả định.

Các nhãn trên là lựa chọn mô hình cho bài học, không phải bộ mã bắt buộc của một tiêu chuẩn.

### 4.3. Phân biệt đảo, hoàn và sửa bảng kê

- **Đảo xác nhận thu:** Ghi sự kiện đối ứng làm giảm hiệu lực của một xác nhận thu trước đó sau khi có căn cứ nghiệp vụ được xác minh. Không xóa xác nhận gốc. Nếu nghĩa vụ không đổi, phần còn phải thu có thể mở lại.
- **Hoàn tiền:** Ghi nhận hoàn tất trả lại một phần tiền đã thu theo hồ sơ hoàn được duyệt. Trong ví dụ, nguyên nhân là nghĩa vụ người bệnh giảm sau hủy dịch vụ; yêu cầu hoàn và sự kiện hoàn tất là hai mốc riêng.
- **Sửa nghĩa vụ:** Phát hành phiên bản bảng kê mới hoặc bản điều chỉnh có liên kết với bản cũ, theo quy trình của cơ sở. Việc này không chứng minh tiền đã được hoàn và cũng không xóa các khoản thu trước đó.

Đảo một khoản thu không tự hủy dịch vụ. Hủy một dịch vụ không tự đảo toàn bộ các phương thức của bảng kê. Đây là các thay đổi trên những đối tượng khác nhau, cần liên kết chứ không đồng nhất.

## 5. Ví dụ hoàn chỉnh: một phần trách nhiệm, ba phương thức

### 5.1. Bối cảnh giả lập và nghĩa vụ ban đầu

Cơ sở giả lập `CS-GD-01` có hồ sơ người bệnh `NB-GD-042`, lịch hẹn `LH-GD-042`, lượt khám `LK-GD-042` và bảng kê `BK-GD-042`, phiên bản `v1`. Hai dòng dịch vụ dùng nhãn hành chính, không biểu thị quyết định chuyên môn.

| Dòng bảng kê v1 | Chỉ định liên quan | Tổng phí | Người bệnh chịu | Bảo hiểm giả lập chịu |
|---|---|---:|---:|---:|
| DV-GD-A | CD-GD-A | 1.200.000 | 400.000 | 800.000 |
| DV-GD-B | CD-GD-B | 1.000.000 | 400.000 | 600.000 |
| **Tổng** | | **2.200.000** | **800.000** | **1.400.000** |

Giả định học tập: phân bổ trên đã được người có thẩm quyền xác nhận cho tình huống này. Các số tiền bảo hiểm không phải tỷ lệ hưởng, quy tắc quyền lợi hoặc cam kết chi trả áp dụng ngoài ví dụ. Bài chỉ thu phần **800.000 đồng của người bệnh**; chưa ghi nhận bất kỳ khoản bảo hiểm nào đã trả.

Kế hoạch chia phương thức ban đầu:

| Khoản dự kiến | Bên chịu phí được thanh toán | Phương thức | Số tiền |
|---|---|---|---:|
| TT-GD-01 | Người bệnh | Tiền mặt | 300.000 |
| TT-GD-02 | Người bệnh | KENH-GD-B | 350.000 |
| TT-GD-03 | Người bệnh | KENH-GD-C | 150.000 |
| **Tổng kế hoạch** | | | **800.000** |

Tổng kế hoạch bằng nghĩa vụ nhưng chưa được gọi là đã thu đủ.

### 5.2. Thu một phần rồi nhận đủ căn cứ xác nhận

Theo trình tự giả lập, `TT-GD-01` và `TT-GD-03` được xác nhận trước. `TT-GD-02` vẫn đang chờ làm rõ. Nhân viên thấy:

```text
Nghĩa vụ người bệnh:        800.000
Đã thu được xác nhận:       450.000
Khoản đang chờ xác nhận:    350.000
Còn phải thu đã xác định:   350.000
```

Hai dòng cuối không cộng thành 700.000. Khoản chờ xác nhận chính là phần 350.000 đang chưa được ghi nhận thu; không phải một nghĩa vụ mới. Nhân viên không yêu cầu nộp lại ngay phần chưa rõ mà chuyển xác minh theo quy trình, tránh làm người bệnh bị thu thêm vì thông tin đến chậm.

Sau khi có căn cứ hợp lệ cho `TT-GD-02`, ghi nhận thêm 350.000, đưa `N` lên 800.000. Phần người bệnh được đánh dấu đủ theo điều kiện đã nêu; phần bảo hiểm vẫn là 1.400.000 chưa ghi nhận thu trong ca này.

### 5.3. Một xác nhận bị đảo, không làm mất hai phần còn lại

Sau đó, bộ phận có trách nhiệm xác minh căn cứ đảo toàn bộ 350.000 của `TT-GD-02`. Sổ ghi thêm sự kiện đảo liên kết với xác nhận gốc, không sửa khoản thu thành 0 và không xóa hai khoản khác.

Kết quả:

- Nghĩa vụ người bệnh vẫn 800.000 vì bảng kê v1 chưa đổi.
- Đã thu ròng còn 450.000; còn phải thu 350.000.
- Khoản thu qua tiền mặt và `KENH-GD-C` vẫn có hiệu lực.
- Thông tin trước đó cho biết đã đủ phải được truy nguyên như một trạng thái tại thời điểm cũ, không ghi đè lịch sử thành “chưa từng thu đủ”.

Sau khi giải thích và xử lý theo quy trình giả định, phần còn thiếu được ghi thành khoản thay thế `TT-GD-04`, phương thức `KENH-GD-C`, số tiền 350.000. Đây là khoản thu mới có liên kết lý do thay thế, không đổi phương thức của khoản `TT-GD-02` cũ. Thu ròng trở lại 800.000.

### 5.4. Hủy một phần dịch vụ sau thu và lập phiên bản v2

Một phần phí 200.000 thuộc `DV-GD-B` được bộ phận vận hành xác nhận đủ điều kiện hủy trong tình huống giả lập. Người có thẩm quyền duyệt điều chỉnh giảm 100.000 phần người bệnh và 100.000 phần bảo hiểm. Không suy ra quyết định hủy từ trạng thái thanh toán.

| Dòng bảng kê v2 | Tổng phí mới | Người bệnh chịu | Bảo hiểm giả lập chịu |
|---|---:|---:|---:|
| DV-GD-A | 1.200.000 | 400.000 | 800.000 |
| DV-GD-B sau điều chỉnh | 800.000 | 300.000 | 500.000 |
| **Tổng v2** | **2.000.000** | **700.000** | **1.300.000** |

Bảng kê v1 được giữ để truy vết; v2 nêu rõ phần phí bị giảm, căn cứ hủy và người phê duyệt. Ngay khi v2 có hiệu lực:

```text
Nghĩa vụ người bệnh:              700.000
Đã thu ròng trước khi hoàn:       800.000
Thu vượt cần xử lý:               100.000
Hoàn đã duyệt nhưng chưa xong:    100.000
```

Nghĩa vụ bảo hiểm giảm còn 1.300.000, không phát sinh hoàn tiền cho bảo hiểm vì ca này chưa có thu của bên đó. Cũng không hoàn 200.000 cho người bệnh: chỉ 100.000 trong mức giảm thuộc trách nhiệm của họ.

Giả định quy trình nội bộ của ca đã duyệt hồ sơ hoàn `HT-GD-01` trả lại 100.000 từ phần tiền mặt của `TT-GD-01`, với người nhận được xác minh và căn cứ phê duyệt được lưu riêng theo phân quyền. Đây chỉ là dữ kiện của bài, không phải quy tắc chọn phương thức hoàn dùng chung cho mọi cơ sở. Khi hoàn được xác nhận hoàn tất, thu ròng giảm còn 700.000 và thu vượt về 0.

### 5.5. Điểm phân tích thiết kế và bộ đầu ra

1. **Tách trách nhiệm khỏi phương thức:** ba khoản dự kiến đều thuộc phần người bệnh 800.000, không phân bổ lại phần bảo hiểm chỉ vì người bệnh chọn cách nộp khác. Nhờ vậy người nộp thay hoặc thay đổi phương thức không làm đổi bên chịu phí.
2. **Tách kế hoạch khỏi chứng cứ thu:** khoản B đang chờ vẫn được nhìn thấy nhưng không cộng vào `C`. Thiết kế này vừa giữ được thông tin để xác minh, vừa tránh báo đủ hoặc yêu cầu nộp lại chỉ vì chưa rõ trạng thái.
3. **Giữ lịch sử nguồn và sự kiện đối ứng:** khoản B bị đảo vẫn tồn tại; khoản C thay thế có mã riêng. Nhờ vậy đối soát giải thích được tổng xác nhận 1.150.000 nhưng thu ròng cuối chỉ 700.000, thay vì làm mất dấu khoản đã đảo.
4. **Tách phiên bản nghĩa vụ khỏi hoàn tiền:** v2 giảm nghĩa vụ người bệnh 100.000 nhưng không làm giảm `N` ngay. Chỉ sự kiện hoàn tất hoàn mới giảm `N`, còn hồ sơ hoàn đã duyệt giữ chỗ phần tiền nguồn để tránh xử lý hai lần.

**Bộ sản phẩm đầu ra của ca** gồm bảng kê v1/v2 và kế hoạch ở mục 5, sổ sáu sự kiện cùng hai bảng đối chiếu ở mục 6, quy tắc đặc tả ở mục 7 và bộ tiêu chí nghiệm thu AC-01 đến AC-10 ở mục 10. Kết quả bàn giao cuối ca: người bệnh đủ 700.000, bảo hiểm còn phải thu 1.300.000, hoàn chờ bằng 0; vẫn truy được cả nguồn thu bị đảo và phần tiền mặt đã hoàn. Các nhánh chờ xác nhận, đảo toàn bộ một khoản và hủy một phần dịch vụ đã được xử lý trong luồng, không bỏ qua bằng cách xóa khoản cũ.

## 6. Sổ chi tiết phương thức và phép đối chiếu

### 6.1. Sổ sự kiện đã được chấp nhận

Bảng sau chỉ gồm sự kiện đã có hiệu lực nghiệp vụ. Trạng thái chờ của `TT-GD-02` được lưu trong lịch sử xử lý, không tạo thêm dòng cộng tiền vào sổ này. Cột “ảnh hưởng” là số có dấu đối với thu ròng của phần người bệnh trên bảng kê.

| Sự kiện | Loại | Khoản thu / nguồn | Phương thức | Ảnh hưởng VND | Tham chiếu mờ giả lập | Thu ròng sau sự kiện |
|---|---|---|---|---:|---|---:|
| E-GD-01 | Xác nhận thu | TT-GD-01 | Tiền mặt | +300.000 | CFM-X7J | 300.000 |
| E-GD-02 | Xác nhận thu | TT-GD-03 | KENH-GD-C | +150.000 | CFM-Q2M | 450.000 |
| E-GD-03 | Xác nhận thu | TT-GD-02 | KENH-GD-B | +350.000 | CFM-P9V | 800.000 |
| E-GD-04 | Đảo xác nhận | TT-GD-02 / E-GD-03 | KENH-GD-B | -350.000 | RVL-H4S | 450.000 |
| E-GD-05 | Xác nhận thu thay thế | TT-GD-04 | KENH-GD-C | +350.000 | CFM-B8K | 800.000 |
| E-GD-06 | Hoàn hoàn tất | TT-GD-01 / E-GD-01; HT-GD-01 | Tiền mặt | -100.000 | RFD-R6W | 700.000 |

Ngoài cột trình bày, mỗi sự kiện phải liên kết được đến mã bảng kê, phần trách nhiệm, thời điểm hiệu lực, thời điểm ghi nhận, người xử lý, ca thu và căn cứ nghiệp vụ. Các sự kiện E-GD-01 đến E-GD-05 phát sinh khi v1 còn hiệu lực; E-GD-06 tham chiếu cả nguồn thu ở v1 và hồ sơ giảm nghĩa vụ tại v2. Không chuyển lịch sử của các xác nhận cũ thành “phát sinh ở v2”.

E-GD-04 và E-GD-06 đều có dấu âm nhưng không cùng ý nghĩa. E-GD-04 giảm hiệu lực xác nhận thu; E-GD-06 ghi nhận tiền hoàn đã hoàn tất sau giảm nghĩa vụ. Không ghi thêm một lần giảm nữa chỉ vì trạng thái khoản gốc đổi sang “đã đảo” hoặc “đã hoàn một phần”. Trạng thái là kết quả đọc từ lịch sử, không phải một khoản âm thứ hai.

### 6.2. Kiểm tra theo phương thức

| Phương thức | Tổng xác nhận thu | Đảo | Hoàn hoàn tất | Thu ròng |
|---|---:|---:|---:|---:|
| Tiền mặt | 300.000 | 0 | 100.000 | 200.000 |
| KENH-GD-B | 350.000 | 350.000 | 0 | 0 |
| KENH-GD-C | 500.000 | 0 | 0 | 500.000 |
| **Tổng** | **1.150.000** | **350.000** | **100.000** | **700.000** |

Tổng xác nhận thu 1.150.000 không phải nghĩa vụ hoặc doanh thu của bảng kê; nó bao gồm phần thu 350.000 sau đó đã bị đảo. Phần tiền mặt ròng chỉ là biến động của ca học tập này, không phải toàn bộ tiền mặt thực tế của quầy.

### 6.3. Kiểm tra theo bên chịu phí

| Bên chịu phí | Nghĩa vụ v2 | Thu ròng phân bổ | Còn phải thu | Thu vượt |
|---|---:|---:|---:|---:|
| Người bệnh | 700.000 | 700.000 | 0 | 0 |
| Bảo hiểm giả lập | 1.300.000 | 0 | 1.300.000 | 0 |
| **Tổng** | **2.000.000** | **700.000** | **1.300.000** | **0** |

Hai cách nhìn phải khớp về tổng thu ròng: 200.000 tiền mặt + 0 ở phương thức B + 500.000 ở phương thức C = 700.000 phân bổ cho người bệnh. Nhưng cột **phương thức** không thể thay cột **bên chịu phí**. Không đổi 1.300.000 trách nhiệm bảo hiểm thành “người bệnh chưa trả”.

Các bất biến cần kiểm chứng trong ca:

```text
Tổng trách nhiệm v1 = 800.000 + 1.400.000 = 2.200.000
Tổng trách nhiệm v2 = 700.000 + 1.300.000 = 2.000.000
Thu ròng cuối ca = 1.150.000 - 350.000 - 100.000 = 700.000
Tổng thu ròng + tổng còn phải thu = 700.000 + 1.300.000 = 2.000.000
```

Bất biến cuối áp dụng tại trạng thái cuối ca không có thu vượt và không có khoản chờ chưa rõ, không phải công thức rút gọn cho mọi tình huống.

## 7. Quy tắc dữ liệu cần đưa vào đặc tả

1. **Ràng buộc đúng ngữ cảnh:** mỗi khoản thu phải chỉ ra bảng kê, bên chịu phí và phiên bản nghĩa vụ đã dùng khi ghi nhận. Không chỉ gắn mã người bệnh.
2. **Tổng kế hoạch không phải tổng đã thu:** lập đủ ba phương thức chưa làm thay đổi số đã thu ròng.
3. **Nguồn xác nhận có thẩm quyền:** mỗi phương thức có quy trình xác nhận nội bộ đã được duyệt. Lời báo “đã trả” không thay thế căn cứ đó; thông tin chưa đủ được giao người phụ trách làm rõ.
4. **Không ghi nhận trùng:** cùng một sự kiện xác nhận đã được chấp nhận chỉ có một ảnh hưởng tiền. Nếu nhận lại cùng thông tin, hệ thống giữ liên hệ kiểm tra mà không cộng thêm khoản thu.
5. **Không tự kết luận khi thông tin mâu thuẫn:** cùng tham chiếu nhưng khác số tiền, khác bảng kê hoặc khác bên chịu phải được treo sai lệch để người có quyền xử lý, không tự ghép theo tên gần giống.
6. **Nguồn của khoản giảm:** mỗi đảo hoặc hoàn phải tham chiếu được khoản nguồn cùng hồ sơ xử lý; phần nguồn đã bị đảo, đã hoàn hoặc đang dành cho hồ sơ hoàn được duyệt không được sử dụng lặp lại.
7. **Giới hạn trên của phần hoàn:** xét số tiền còn hiệu lực của nguồn, các yêu cầu đã được duyệt chưa hoàn tất và nghĩa vụ hiện hành. Trong ví dụ, hoàn 100.000 từ nguồn tiền mặt 300.000 là dữ kiện đã được duyệt; không lấy tổng bảng kê làm giới hạn hoàn cho một nguồn.
8. **Lưu vết thay vì sửa mất lịch sử:** thêm sự kiện đối ứng và liên kết bản điều chỉnh; giữ người lập, người duyệt, lý do và hai mốc thời gian hiệu lực/ghi nhận.
9. **Phân bổ nhất quán:** một đơn vị tiền chỉ được phân bổ một lần vào các trách nhiệm đang theo dõi. Không dùng cùng khoản thu để đánh dấu đủ cả người bệnh lẫn bảo hiểm.
10. **Xét lại phiên bản trước khi ghi nhận tiếp:** nếu bảng kê đổi trong lúc chia phương thức, phải so lại nghĩa vụ mới và phần đã thu, rồi xác nhận kế hoạch còn phù hợp. Không thu tiếp theo kế hoạch cũ một cách mặc định.

Các quy tắc này mô tả kết quả nghiệp vụ cần đạt. Bài không quy định cách triển khai hạ tầng xử lý thanh toán.

## 8. Ngoại lệ trong vận hành cơ sở y tế

| Tình huống | Phân tích đúng | Đầu ra cần lưu |
|---|---|---|
| Một phương thức chưa rõ, hai phương thức đã xác nhận | Giữ nguyên hai khoản hợp lệ; chưa coi toàn bộ kế hoạch thành công hoặc thất bại | Số đã thu chắc chắn, phần chưa rõ, người phụ trách và lịch sử kiểm tra |
| Khoản chờ được xác nhận sau khi đã có thu thay thế được chấp nhận | Tính lại thu ròng, nhận diện thu vượt nếu có; chuyển xử lý theo quy trình, không bỏ qua khoản mới | Hai nguồn xác nhận riêng và hồ sơ xử lý chênh lệch |
| Có hai lịch hẹn gần nhau | Xác minh lịch và lượt liên quan; lịch trùng không chứng minh có hai nghĩa vụ thu độc lập | Liên kết lịch–lượt–chỉ định–bảng kê đã xác minh |
| Hai hồ sơ người bệnh bị nghi trùng | Chuyển quy trình gộp có phê duyệt và kiểm tra thủ công; không cộng lại các khoản thu vì hồ sơ có mã mới | Dấu vết mã cũ/mới, danh tính nghiệp vụ gốc của bảng kê và sự kiện thu |
| Hủy dịch vụ đã thu | Xác nhận căn cứ hủy; thay đổi nghĩa vụ theo bên; xử lý phần thu vượt riêng | Phiên bản bảng kê, hồ sơ hoàn và trạng thái hoàn thực tế |
| Kết quả có phiên bản điều chỉnh | Giữ quan hệ phiên bản kết quả; chỉ xem xét phí khi có quyết định nghiệp vụ có thẩm quyền | Liên kết kết quả cũ/mới và hồ sơ điều chỉnh phí nếu thực sự có |
| Đảo khoản thu sau khi đã kết thúc ca | Không sửa im lặng báo cáo ca cũ; ghi mốc phát sinh, mốc ghi nhận và liên kết kỳ đối chiếu liên quan | Dấu vết mở lại chênh lệch và đơn vị tiếp nhận xử lý |
| Người nộp thay yêu cầu bản sao | Xác minh phạm vi được nhận; không suy quyền đọc hồ sơ từ hành vi nộp tiền | Bản sao giới hạn nội dung và dấu vết cấp lại |

Không giải quyết ngoại lệ bằng cách tạo thêm bảng kê thay thế không liên kết hoặc chuyển số thiếu của bên này sang bên khác cho dễ đóng màn hình. Nếu nghĩa vụ chưa rõ, phải thể hiện “đang chờ xác định” thay vì ép kết quả về 0.

## 9. Quyền truy cập và trách nhiệm bàn giao

| Vai trò giả lập | Thông tin/thao tác cần thiết | Giới hạn |
|---|---|---|
| Thu ngân | Đọc bảng kê đủ để giải thích khoản thu, lập chia phương thức, ghi nhận theo quyền, cấp chứng từ phù hợp | Không tự đổi phần bảo hiểm chịu, xóa lịch sử hoặc duyệt hoàn của chính hồ sơ khi quy trình yêu cầu tách vai trò |
| Bộ phận viện phí/quyền lợi | Xác minh dòng phí, phân bổ người bệnh và bảo hiểm, trình/ghi điều chỉnh theo quyền | Không đánh dấu khoản thu đã nhận chỉ để khớp bảng kê |
| Người duyệt điều chỉnh/hoàn | Kiểm tra căn cứ, nguồn thu còn hiệu lực và phạm vi hoàn | Không coi duyệt yêu cầu là đã hoàn tất trả tiền |
| Bộ phận đối soát | Đối chiếu các sự kiện theo phương thức, ca thu, bảng kê và hồ sơ nguồn | Không cần toàn bộ nội dung kết quả hoặc thông tin lâm sàng để cộng sổ thu |
| Bộ phận cung cấp dịch vụ | Xác nhận trạng thái vận hành thuộc trách nhiệm; đọc thông tin thanh toán tối thiểu nếu cần cho quy trình | Không sửa số thu hoặc dùng quyền chuyên môn để đóng chênh lệch tiền |
| Người bệnh/người được phép đại diện | Nhận bảng kê, xác nhận phần đã thu, số còn thiếu/được hoàn trong phạm vi được phép | Việc nộp thay không tự cấp quyền truy cập toàn bộ hồ sơ |

Bàn giao ca cần có danh sách khoản chưa rõ, sai lệch đang xử lý, hồ sơ hoàn đã duyệt chưa hoàn tất và người nhận trách nhiệm. Một báo cáo “tổng tiền khớp” nhưng còn khoản phân bổ nhầm giữa người bệnh và bảo hiểm vẫn chưa đạt yêu cầu.

Bài học chỉ sử dụng mã giả lập và tham chiếu mờ. Không đưa dữ liệu định danh thanh toán, thông tin bí mật của phương thức hoặc nội dung y tế chi tiết vào trường ghi chú thu tiền. Chứng từ cho người bệnh cần rõ phần trách nhiệm, tổng thu ròng, lịch sử điều chỉnh cần thiết và số còn phải xử lý, không phơi bày ghi chú nội bộ của các bên khác.

## 10. Tiêu chí nghiệm thu mẫu cho ca giả lập

| Mã | Dữ kiện kiểm thử nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| AC-01 | Mới lập kế hoạch 300.000 + 350.000 + 150.000 | Dự kiến 800.000; đã thu 0; chưa gắn nhãn đủ |
| AC-02 | Chỉ TT-GD-01 và TT-GD-03 xác nhận | Thu ròng 450.000; còn phải thu 350.000; một khoản đang chờ 350.000 không bị cộng thành nghĩa vụ thứ hai |
| AC-03 | TT-GD-02 được xác nhận | Thu ròng 800.000 cho người bệnh; bảo hiểm vẫn chưa có thu |
| AC-04 | Nhận lại thông tin E-GD-03 đã ghi nhận | Không tạo ảnh hưởng cộng tiền thứ hai; tổng vẫn 800.000 |
| AC-05 | Đảo E-GD-03 bằng E-GD-04 | Thu ròng còn 450.000; giữ tiền mặt và phương thức C; còn phải thu 350.000 |
| AC-06 | TT-GD-04 được xác nhận | Thu ròng 800.000; lịch sử khoản B không bị đổi thành khoản C |
| AC-07 | v2 giảm 100.000 người bệnh và 100.000 bảo hiểm | Nghĩa vụ mới 700.000/1.300.000; thu vượt người bệnh 100.000; chưa giảm thu ròng khi mới lập hồ sơ hoàn |
| AC-08 | Hồ sơ hoàn 100.000 mới duyệt | Vẫn thu ròng 800.000; thể hiện hoàn đã duyệt chưa hoàn tất và không cho lập trùng phần đã dành để hoàn |
| AC-09 | E-GD-06 xác nhận hoàn tất | Thu ròng 700.000; tiền mặt ròng 200.000; phương thức B bằng 0; C bằng 500.000; hoàn chờ bằng 0 |
| AC-10 | Xem tổng bảng kê sau hoàn | Người bệnh đủ; tổng bảng kê còn 1.300.000 thuộc trách nhiệm bảo hiểm, không hiện “toàn bộ đã thu đủ” |

Ngoài các giá trị đúng, cần kiểm tra truy nguyên: từ dòng tiền âm tìm được nguồn dương; từ nguồn tìm được các hồ sơ xử lý liên quan; từ bảng kê v2 tìm được bản v1 và căn cứ giảm; từ báo cáo ca tìm được các sự kiện tạo nên số tổng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Cộng khoản chờ vào đã thu | Dùng tổng kế hoạch thay chứng cứ thu; bảng kê bị báo đủ khi tiền chưa được xác nhận | Tách dự kiến, chờ và đã xác nhận; ở mục 5.2 chỉ ghi thu ròng 450.000, không ghi 800.000 |
| Đánh dấu toàn bộ bảng kê đủ sau một phần thành công | Gộp trạng thái khoản thu với trạng thái bảng kê; phần còn thiếu hoặc phần bảo hiểm bị che khuất | Tính theo từng bên rồi tổng hợp; người bệnh đủ 700.000 nhưng bảo hiểm còn 1.300.000 thì không ghi toàn bộ đã thu đủ |
| Coi bảo hiểm là phương thức người bệnh lựa chọn | Trộn bên chịu phí với kênh nhận tiền; dễ chuyển nhầm nợ bảo hiểm sang người bệnh | Dùng hai thuộc tính riêng; khoản người nhà nộp tiền mặt cho người bệnh vẫn phân bổ vào trách nhiệm người bệnh |
| Đổi tên phương thức trên khoản cũ để thể hiện khoản thay thế | Ghi đè lịch sử để màn hình trông khớp; đối soát không còn biết khoản B từng được xác nhận rồi đảo | Giữ TT-GD-02 và E-GD-04; lập khoản TT-GD-04 riêng có liên kết lý do thay thế, không đổi B thành C |
| Hoàn toàn bộ giá trị dịch vụ cho người bệnh | Chỉ nhìn tổng giảm phí, bỏ qua phân bổ và thực thu; hoàn vượt phần người bệnh được giảm | Với mức giảm 200.000 ở ca mẫu, đối chiếu từng bên và chỉ xử lý 100.000 người bệnh theo hồ sơ đã duyệt; không hoàn phần bảo hiểm chưa thu |
| Trừ hai lần vì vừa cộng sự kiện âm vừa trừ trạng thái “đã đảo” | Tính số tiền từ cả sổ lẫn nhãn tổng hợp; thu ròng thấp hơn thực tế | Chỉ tính mỗi sự kiện có hiệu lực một lần; E-GD-04 làm giảm 350.000, trạng thái khoản nguồn không tạo dòng âm thứ hai |
| Gộp hồ sơ trùng làm trùng tổng thu | Sao chép các khoản thu sang mã hồ sơ mới rồi cộng cả bản cũ; báo cáo tăng thu giả | Giữ định danh bảng kê và sự kiện thu qua liên kết mã cũ/mới; gộp có kiểm tra thủ công và phê duyệt, không sinh lại tiền |
| Tự thu lại khi kết quả được điều chỉnh | Đồng nhất phiên bản kết quả với nghĩa vụ phí; có thể phát sinh khoản thu không có căn cứ | Giữ quan hệ kết quả cũ/mới; chỉ điều chỉnh phí nếu có quyết định nghiệp vụ đúng thẩm quyền, không tự tạo bảng kê mới |

## Bài thực hành

Bốn bài dưới đây là **bốn ca giả lập độc lập**, không cộng tiền hoặc dùng nguồn thu của ca này cho ca khác. Tất cả dùng VND nguyên đồng; tham chiếu chỉ là mã mờ và các xác nhận được đề bài cho sẵn là dữ kiện học tập, không phải giao dịch thực tế.

### Bài 1. Đọc đúng kế hoạch và khoản chờ

**Đầu vào:** `BK-TH-01/v1` có người bệnh chịu 650.000 và bảo hiểm giả lập chịu 950.000. Kế hoạch phần người bệnh gồm tiền mặt 200.000, `KENH-GD-B` 300.000 và `KENH-GD-C` 150.000. Tiền mặt và C đã có xác nhận hợp lệ; B đang chờ làm rõ, chưa có thu của bảo hiểm.

**Đầu ra cần nộp:** một bảng hai bên chịu phí với nghĩa vụ, thu ròng, còn phải thu, thu vượt; một dòng riêng cho khoản chờ; giải thích có được coi bảng kê đã thu đủ hoặc yêu cầu nộp lại ngay 300.000 hay không.

### Bài 2. Đảo một phần và nhận lại cùng thông tin

**Đầu vào:** `BK-TH-02/v1` chỉ có người bệnh chịu 900.000. Hai xác nhận được chấp nhận: `E-TH-21` tiền mặt +400.000, tham chiếu `CFM-T21`; `E-TH-22` phương thức C +500.000, tham chiếu `CFM-T22`. Sau đó có sự kiện đảo hợp lệ `E-TH-23` -200.000 liên kết `E-TH-22`, tham chiếu `RVL-T23`. Cùng thông tin `E-TH-23` được nhận lại một lần, cùng bảng kê, nguồn và số tiền; không có thay đổi nghĩa vụ hay hoàn tiền.

**Đầu ra cần nộp:** sổ sự kiện có hiệu lực và tổng theo phương thức; tính còn phải thu; viết một tiêu chí Given–When–Then chứng minh thông tin lặp không làm trừ thêm 200.000 và nguồn C vẫn còn hiệu lực một phần.

### Bài 3. Hủy một phần sau thu, phân biệt duyệt hoàn với hoàn tất

**Đầu vào:** `BK-TH-03/v1` tổng 1.500.000 gồm người bệnh chịu 600.000 và bảo hiểm giả lập chịu 900.000. Người bệnh đã nộp được xác nhận tiền mặt 250.000 và C 350.000; bảo hiểm chưa nộp. Quyết định nghiệp vụ giả lập được duyệt giảm tổng 300.000, chia giảm người bệnh 120.000 và bảo hiểm 180.000; v2 đã có hiệu lực. Hồ sơ hoàn `HT-TH-03` đã duyệt 120.000 từ nguồn tiền mặt còn hiệu lực; sau đó đề bài cho thêm sự kiện hoàn tất đúng 120.000. Không có đảo hoặc hồ sơ hoàn nào khác.

**Đầu ra cần nộp:** bảng nghĩa vụ v2 và hai ảnh chụp trạng thái nghiệp vụ “đã duyệt nhưng chưa hoàn tất”/“đã hoàn tất”, gồm thu ròng, thu vượt, hoàn chờ và còn phải thu của từng bên; tổng ròng cuối theo phương thức. Nêu vì sao không hoàn 300.000 cho người bệnh và không lập thêm hồ sơ cho 120.000 đã dành hoàn.

### Bài 4. Thiết kế bàn giao khi xác nhận đến muộn

**Đầu vào:** `BK-TH-04/v1` chỉ có người bệnh chịu 500.000. Tiền mặt 200.000 đã xác nhận; phương thức B 300.000 đang chờ. Theo dữ kiện đề bài, một khoản C thay thế 300.000 đã được xác nhận sau quy trình xử lý ngoại lệ có thẩm quyền, nên thu ròng tại mốc đó là 500.000. Sau đó B có **xác nhận riêng hợp lệ**, không phải thông tin lặp của C; chưa có đảo hay hoàn. Người nộp thay yêu cầu nhận toàn bộ kết quả của lượt khám; chỉ có căn cứ cho phép họ nhận chứng từ thu, chưa có căn cứ cho quyền đọc kết quả. Một thu ngân đề nghị xóa khoản B để “khớp 500.000”.

**Đầu ra cần nộp:** tính thu ròng và thu vượt; lập bản bàn giao có tối thiểu sáu trường thông tin, người tiếp nhận sai lệch, giới hạn truy cập và bước tiếp theo; viết hai tiêu chí Given–When–Then cho giữ hai nguồn xác nhận và từ chối mở rộng quyền đọc kết quả. Không tự chọn phương thức hoàn hoặc giả định một khoản đã được đảo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Người bệnh: nghĩa vụ 650.000, thu ròng 350.000, còn phải thu 300.000, thu vượt 0. Bảo hiểm: nghĩa vụ 950.000, thu ròng 0, còn phải thu 950.000, thu vượt 0. Ghi riêng B đang chờ 300.000; không cộng vào thu ròng hoặc cộng lần hai vào nghĩa vụ. Bảng kê chưa thu đủ. Không yêu cầu nộp lại ngay phần chưa rõ; giao xác minh theo quy trình để tránh thu thêm khi xác nhận đến chậm.

**Bài 2.** Sổ có đúng ba ảnh hưởng +400.000, +500.000, -200.000; thông tin nhận lại chỉ liên kết đến E-TH-23 đã ghi. Tiền mặt ròng 400.000, C ròng 300.000, tổng 700.000, còn phải thu 200.000, thu vượt 0. Ví dụ tiêu chí: **Given** E-TH-23 đã được chấp nhận và nguồn E-TH-22 còn 300.000 hiệu lực, **When** nhận lại chính sự kiện đó với thông tin trùng khớp, **Then** không ghi thêm dòng âm, tổng vẫn 700.000 và nguồn C không bị coi là đã đảo toàn bộ. Lý do là một sự kiện chỉ có một ảnh hưởng tiền.

**Bài 3.** Nghĩa vụ v2 là người bệnh 480.000, bảo hiểm 720.000, tổng 1.200.000. Khi chỉ mới duyệt hoàn: người bệnh thu ròng 600.000, thu vượt 120.000, hoàn chờ 120.000, còn phải thu 0; bảo hiểm thu ròng 0, thu vượt/hoàn chờ 0, còn phải thu 720.000. Khi hoàn tất: người bệnh thu ròng 480.000, thu vượt/hoàn chờ/còn phải thu đều 0; bảo hiểm không đổi. Tiền mặt ròng cuối 130.000 và C 350.000, tổng 480.000. Chỉ 120.000 mức giảm thuộc người bệnh; 180.000 bảo hiểm chưa thu làm giảm nghĩa vụ, không tạo khoản hoàn. Duyệt hồ sơ chưa làm giảm `N` nhưng giữ chỗ 120.000 nguồn tiền mặt, nên lập thêm hồ sơ cho đúng phần đó sẽ trùng nguồn cần xử lý.

**Bài 4.** Thu ròng sau xác nhận B là 200.000 + 300.000 + 300.000 = 800.000; thu vượt 300.000, còn phải thu 0. Bản bàn giao có thể gồm: mã bảng kê/phiên bản và bên chịu; nghĩa vụ 500.000; ba khoản cùng phương thức và tham chiếu mờ; trạng thái xác nhận và hai mốc hiệu lực/ghi nhận; thu ròng/thu vượt; lịch sử khoản B chờ và C thay thế; người xử lý/người tiếp nhận; phạm vi chứng từ được cấp; bước xác minh hướng xử lý theo thẩm quyền. Bộ phận đối soát nhận sai lệch, phối hợp người có quyền xử lý; chưa có căn cứ thì chưa ghi đảo hay hoàn. Người nộp thay chỉ nhận chứng từ được phép, không được mở toàn bộ kết quả.

- **Given** B và C là hai xác nhận hợp lệ riêng trên BK-TH-04, **When** B được ghi nhận muộn sau C, **Then** giữ cả hai nguồn, ghi thu vượt 300.000 và chuyển xử lý, không xóa B để ép khớp.
- **Given** người nộp thay chỉ có phạm vi nhận chứng từ thu, **When** họ yêu cầu toàn bộ kết quả, **Then** không cấp kết quả chỉ dựa trên việc nộp tiền, chuyển xác minh quyền theo quy trình và lưu vết yêu cầu. Việc này tách quyền thanh toán khỏi quyền đọc hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao tổng ba dòng kế hoạch bằng nghĩa vụ chưa chứng minh đã thu đủ?
2. Người nhà trả tiền mặt có làm thay đổi bên chịu phí từ người bệnh sang người nhà không? Vì sao?
3. Một khoản “đã xác nhận” và một khoản “đã đối soát khớp” khác nhau ở đâu?
4. Vì sao hai sự kiện âm cùng số tiền vẫn có thể cần hai cách giải thích khác nhau?
5. Nếu bảng kê v2 giảm nghĩa vụ nhưng hồ sơ hoàn mới được duyệt, đại lượng nào đã đổi và đại lượng nào chưa được giảm?
6. Gộp hai hồ sơ người bệnh hoặc điều chỉnh phiên bản kết quả có tự tạo thêm khoản thu không? Cần bảo toàn những liên kết nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kế hoạch thể hiện lựa chọn dự kiến; chỉ xác nhận có hiệu lực mới vào `C`. Một dòng chưa rõ có thể khiến thu ròng thấp hơn nghĩa vụ dù tổng kế hoạch bằng đúng số cần thu.
2. Không. Người nộp thay là vai trò thực hiện nộp; bên chịu phí do phân bổ nghĩa vụ đã xác nhận quyết định. Cần lưu riêng hai vai trò để không chuyển nhầm trách nhiệm.
3. Đã xác nhận nói rằng khoản được chấp nhận vào sổ theo căn cứ nghiệp vụ; đối soát khớp nói rằng chứng cứ và các sổ liên quan đã được đối chiếu. Một khoản có thể vào sổ nhưng còn sai lệch cần làm rõ ở tầng đối soát.
4. Đảo giảm hiệu lực xác nhận nguồn, còn hoàn ghi nhận trả lại tiền đã thu theo hồ sơ được duyệt. Cần đọc loại sự kiện, nguồn, lý do và hồ sơ liên quan, không suy ý nghĩa chỉ từ dấu âm hoặc số tiền.
5. Nghĩa vụ `O` đã giảm theo v2, làm xuất hiện thu vượt nếu `N` lớn hơn `O`; `N` chưa giảm vì chưa có hoàn tất vào `F`. Phải theo dõi riêng hoàn chờ và phần nguồn đã dành cho hồ sơ được duyệt để tránh hoàn trùng.
6. Không. Gộp hồ sơ phải được kiểm tra thủ công, phê duyệt và giữ liên kết mã cũ/mới cùng định danh bảng kê, sự kiện thu; điều chỉnh kết quả phải giữ quan hệ phiên bản cũ/mới. Chỉ một quyết định điều chỉnh phí có thẩm quyền mới cho phép xem xét đổi nghĩa vụ, không sinh khoản thu chỉ từ đổi mã hồ sơ hoặc kết quả.

</details>

## Checklist trước khi xuất bản

- [ ] Liên kết được khoản thu đến đúng bảng kê, phiên bản, lượt và bên chịu phí, không chỉ đến mã người bệnh hoặc lịch hẹn.
- [ ] Tách rõ người nộp thay, bên chịu phí và phương thức; không chuyển phần bảo hiểm chưa thu sang người bệnh.
- [ ] Tổng kế hoạch và khoản chờ được hiển thị riêng; các khoản chờ không được cộng vào tổng xác nhận.
- [ ] Tính lại được `N = C - V - F` từ từng sự kiện có hiệu lực và đối chiếu đúng với tổng theo phương thức.
- [ ] Thử thông tin xác nhận/đảo lặp và chứng minh mỗi sự kiện chỉ làm thay đổi số tiền một lần.
- [ ] Từ mỗi đảo hoặc hoàn truy được nguồn còn hiệu lực, căn cứ, người xử lý và các phần nguồn đã dành cho hoàn chờ.
- [ ] Khi nghĩa vụ thay đổi, giữ v1/v2 và phân bổ mức giảm từng bên; duyệt hoàn chưa làm giảm thu ròng.
- [ ] Kiểm tra nhánh xác nhận muộn sau thu thay thế; giữ cả hai nguồn và báo thu vượt thay vì xóa lịch sử.
- [ ] Bàn giao khoản chưa rõ, hoàn chờ và sai lệch cùng người tiếp nhận, hai mốc thời gian và bước xử lý tiếp theo.
- [ ] Chứng từ cấp cho người nộp thay chỉ chứa nội dung trong phạm vi được phép; sổ thu không cần dữ liệu lâm sàng hoặc bí mật phương thức.
- [ ] Dùng hoàn toàn mã và số tiền giả lập; không mô tả giao dịch thật, tích hợp cổng thanh toán hay suy ra quyền lợi bảo hiểm thực tế từ ví dụ.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7 FHIR R4 v4.0.1, dùng để đối chiếu **ranh giới đối tượng nghiệp vụ**, không phải quy trình thu tiền bắt buộc hay hướng dẫn tính quyền lợi tại Việt Nam:

- [HL7 FHIR R4 – Invoice, Scope and Usage](https://www.hl7.org/fhir/R4/invoice.html): mô tả Invoice tổng hợp dịch vụ và giá phục vụ lập khoản phải thanh toán. Có thể đối chiếu để không nhầm bảng kê tính phí với chứng cứ nhận tiền. “Bảng kê” trong bài là đối tượng nghiệp vụ nội bộ, không mặc định là ánh xạ đầy đủ sang Invoice hay chứng từ pháp lý.
- [HL7 FHIR R4 – Account, Scope and Usage / Boundaries and Relationships](https://www.hl7.org/fhir/R4/account.html): phân biệt nơi quy tụ khoản phí và các bên chịu trách nhiệm với các bản ghi chi tiết liên quan. Tính số dư và phân bổ trong bài là mô hình nội bộ, không giả định Account R4 có sẵn một trường số dư để sử dụng trực tiếp.
- [HL7 FHIR R4 – ChargeItem, Boundaries and Relationships](https://www.hl7.org/fhir/R4/chargeitem.html): ChargeItem mô tả cơ sở nghiệp vụ tính phí, không phải bản thân sự chuyển tiền. Đây là điểm đối chiếu cho việc tách chỉ định/dòng phí khỏi khoản thu.

Các phép tính, sơ đồ trạng thái, nhãn phương thức và quy trình phê duyệt trong ca là thiết kế giả lập của bài. Khi phân tích cho một cơ sở cụ thể, cần xác minh quy trình và thẩm quyền thực tế; không suy ra quy tắc bảo hiểm, cách hoàn hoặc nghĩa vụ pháp lý từ các số liệu minh họa này.
