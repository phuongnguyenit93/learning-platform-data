# Thay đổi giá khi người bệnh đã đặt lịch hoặc tạm nộp tiền

> **Trọng tâm bài học:** Phân tích tác động của giá mới lên từng dòng dịch vụ đã có lịch hẹn hoặc tạm nộp, dựa trên báo giá, mốc nghiệp vụ và phiên bản quy tắc. **Nguyên tắc cốt lõi:** Tách quyết định giá, phần từng bên chịu và sự kiện nhận tiền thành ba lớp có thể truy nguyên; không dùng khoản tạm nộp để tự suy ra giữ giá hoặc nghĩa vụ thu thêm.

## Mục tiêu học tập

- Phân biệt giá tham khảo, giá trong báo giá còn hiệu lực và giá đã được chốt cho một dòng dịch vụ.
- Xác định mốc chọn giá từ một quy tắc giả lập, thay vì suy ra từ việc đã có lịch hẹn hoặc đã nộp tiền.
- Truy nguyên quyết định giá về phiên bản danh mục, lịch sử lịch hẹn và điều khoản giữ giá tương ứng.
- Tách chênh lệch giá dịch vụ khỏi số tiền đã nhận và phần còn phải đối chiếu của từng bên.
- Tính phần người bệnh, bên chi trả B và số dư chưa phân bổ; kiểm chứng nhánh thiếu bằng chứng, sự kiện đến muộn và hủy lịch mà không sửa chứng từ gốc.

## 1. Phạm vi của bài học

Khi một phiên bản giá mới được công bố, danh sách lịch hẹn tương lai có thể chứa nhiều tình huống khác nhau: mới xem giá tham khảo, đã nhận báo giá có thời hạn, đã tạm nộp một khoản tiền hoặc đã có dòng dịch vụ được xác nhận giá. Cùng một dịch vụ nhưng các lịch này chưa chắc có cùng căn cứ chọn giá.

Trong bài này, BA phân tích cách xác định **giá nào được đề xuất áp dụng cho một lần phát sinh dịch vụ**, cách giữ lịch sử đặt lịch và tạm nộp, cùng bằng chứng giải thích quyết định đó. Phạm vi thuộc vận hành cơ sở y tế: đặt lịch, tiếp nhận, lượt khám, yêu cầu dịch vụ và đối chiếu phần tiền của các bên. Không bàn về lựa chọn dịch vụ chuyên môn, chẩn đoán hoặc điều trị.

> Toàn bộ mã, mức giá, ngày giờ và quy tắc dưới đây là giả lập phục vụ học tập. Chúng không xác lập quyền giữ giá, nghĩa vụ thanh toán hay quyền lợi bảo hiểm thực tế. Bài học chỉ thiết kế và kiểm tra bản ghi mô phỏng; không thay giá, thu thêm, hoàn tiền hoặc liên hệ bất kỳ bên nào trong thực tế.

## 2. Tách đúng các đối tượng trước khi xét thay đổi giá

| Đối tượng | Điều nó ghi nhận trong bài | Điều không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Hồ sơ người bệnh | Chủ thể sử dụng dịch vụ, mã hồ sơ giả lập | Mức giá hoặc phần được bên khác chi trả |
| Lịch hẹn | Dự kiến thời gian, cơ sở, dịch vụ và lịch sử thay đổi | Dịch vụ đã thực hiện hoặc giá đã được giữ |
| Lượt khám | Một lần tiếp nhận được ghi nhận riêng | Mọi dịch vụ trong lượt đều dùng một giá chung |
| Dòng yêu cầu dịch vụ | Dịch vụ cụ thể, số lượng, đơn vị và trạng thái nghiệp vụ | Có kết quả hoặc đã hoàn tất nghĩa vụ thanh toán |
| Kết quả | Đầu ra gắn với dòng dịch vụ và phiên bản của nó | Là căn cứ tự động chọn lại giá |
| Báo giá | Ảnh chụp giá và điều kiện tại thời điểm báo | Một khoản tiền đã thực nhận |
| Chứng từ tạm nộp | Khoản tiền đã nhận, người nộp, mục đích và lịch sử phân bổ | Cam kết giữ toàn bộ giá của lịch hẹn |
| Lần xác định giá | Kết quả chọn giá cho một dòng dịch vụ cùng căn cứ | Lệnh thực hiện thu thêm hoặc hoàn tiền |

Một lịch có thể dẫn đến nhiều dòng dịch vụ; một khoản tạm nộp cũng có thể chưa phân bổ vào dòng nào. Vì vậy, liên kết đơn giản `lịch hẹn → tiền tạm nộp → dùng giá cũ` không đủ để giải thích quyết định.

### 2.1. Ba lớp thông tin giá cần nhìn riêng

1. **Giá danh mục:** giá công bố cho một tổ hợp dịch vụ, đơn vị tính, cơ sở và nhóm áp dụng trong một khoảng hiệu lực.
2. **Giá đã báo:** giá được lưu khi trao đổi hoặc xác nhận lịch; đi kèm nhãn tham khảo hay điều kiện giữ giá cụ thể.
3. **Giá được chọn cho dòng dịch vụ:** kết quả áp dụng quy tắc đã xác định, có thể bằng hoặc khác giá đang hiển thị trong danh mục mới nhất.

Trong bài, “lần xác định giá” là một bản ghi quyết định. Khi cần xem xét lại, tạo một quyết định kế tiếp có quan hệ thay thế, không viết đè quyết định cũ. Thuật ngữ này không ám chỉ rằng một giao dịch tiền đã xảy ra.

## 3. Câu hỏi nghiệp vụ phải có đáp án

BA cần lấy quy tắc từ chủ thể có thẩm quyền trong tình huống thực tế; dữ liệu mô phỏng ở đây đã quy định sẵn. Không tự suy diễn thành quy tắc chung của cơ sở y tế.

### 3.1. Giá được chọn ở mốc nào?

Các mốc có thể được tổ chức lựa chọn bao gồm lúc xác nhận lịch, lúc tiếp nhận, lúc xác nhận dòng dịch vụ hoặc lúc bắt đầu cung cấp dịch vụ. Bài này chỉ dùng hai quy tắc giả lập ở mục 4.

Đối với mỗi quy tắc, phải ghi rõ:

- Tên sự kiện được dùng để chọn giá và nguồn sinh sự kiện.
- Thời điểm nghiệp vụ xảy ra, múi giờ và thời điểm hệ thống ghi nhận.
- Điều kiện giữ giá, thời hạn và phạm vi dịch vụ được giữ.
- Hệ quả của đổi ngày, đổi cơ sở, đổi dịch vụ hoặc đổi số lượng.
- Ai được xác nhận ngoại lệ và bằng chứng nào cần lưu.

Ví dụ, “dùng giá lúc tiếp nhận” vẫn thiếu nghĩa nếu người bệnh đã có lượt tiếp nhận nhưng dịch vụ bổ sung được yêu cầu sau đó. Phải làm rõ quy tắc áp dụng theo toàn lượt hay theo từng dòng dịch vụ, không để người triển khai tự chọn.

### 3.2. Tạm nộp có làm phát sinh giữ giá không?

Phải kiểm tra điều khoản gắn với khoản nộp hoặc báo giá. Có ba khả năng độc lập:

| Bằng chứng trong dữ liệu | Cách diễn giải trong mô hình |
|---|---|
| Chỉ có chứng từ tạm nộp, không có điều khoản giữ giá | Biết đã nhận tiền; chưa đủ căn cứ giữ giá |
| Có báo giá giữ giá còn hạn, nêu đúng dịch vụ và điều kiện | Đánh giá theo điều khoản giữ giá đó |
| Có thông tin mâu thuẫn giữa báo giá và lịch sử thay đổi | Chuyển rà soát; chưa kết luận người bệnh phải trả thêm |

Không được coi sự im lặng, không mở thông báo hoặc một lần đăng nhập là bằng chứng chấp thuận chênh lệch giá.

### 3.3. Thay đổi nào ảnh hưởng phạm vi giữ giá?

Không gom mọi thay đổi lịch thành một loại. Cần tách đổi giờ trong cùng ngày, đổi ngày, đổi cơ sở, đổi dịch vụ và thêm dịch vụ. Một quy tắc có thể cho phép giữ giá khi đổi giờ nhưng yêu cầu xem xét lại khi đổi cơ sở. Chỉ kết luận sau khi đối chiếu đúng phiên bản quy tắc gắn với lịch.

Giá giảm cũng cần có quy tắc xử lý. Điều khoản “giữ mức 600.000” và “không vượt 600.000, được hưởng mức thấp hơn nếu đủ điều kiện” là hai nội dung khác nhau. Bài chính dùng loại thứ nhất; không suy ra giá giảm sẽ tự động áp dụng.

## 4. Bộ dữ liệu giả lập dùng xuyên suốt

### 4.1. Danh mục và chính sách

Đơn vị tiền là đồng giả lập, hiển thị bằng VND. Chỉ có một dịch vụ A phục vụ ví dụ, không mô tả tác dụng lâm sàng. Số lượng bằng 1; các mức đã bao gồm toàn bộ thành phần trong phạm vi bài. Không có thuế, giảm giá hoặc phụ phí riêng để cộng thêm.

| Thuộc tính | Giá trị giả lập |
|---|---|
| Mã dịch vụ | `DV-A` |
| Cơ sở | `CS-01` |
| Đơn vị tính | Một lần dịch vụ |
| Nhóm áp dụng | `NHOM-MP` |
| Phiên bản giá `BG-01` | 600.000; hiệu lực từ 01/06/2032 00:00 đến trước 10/06/2032 00:00 |
| Phiên bản giá `BG-02` | 660.000; hiệu lực từ 10/06/2032 00:00, chưa có mốc kết thúc trong dữ liệu |
| Múi giờ | Tất cả thời điểm trong bài dùng UTC+07:00 |

Khoảng hiệu lực được đọc theo dạng **bao gồm đầu, không bao gồm cuối**. Tại đúng 10/06/2032 00:00, giá danh mục theo thời gian thuộc `BG-02`, không thuộc đồng thời cả hai phiên bản. Việc được giữ giá `BG-01` phải đi qua điều kiện giữ giá, không phải kéo dài ngầm hiệu lực danh mục.

Hai quy tắc mô phỏng:

- **`QT-GIU-01`:** giữ đúng mức 600.000 trong ảnh chụp báo giá đã xác nhận cho `DV-A`, số lượng 1, tại `CS-01`, nếu bắt đầu dịch vụ trước 15/06/2032 00:00. Cho phép đổi giờ trong cùng ngày, cùng cơ sở và cùng dịch vụ. Đổi ngày hoặc đổi cơ sở đưa hồ sơ sang rà soát, không tự giữ giá hoặc tự thu chênh lệch. Quy tắc không có điều kiện phải tạm nộp.
- **`QT-MOC-02`:** báo giá khi đặt lịch chỉ để tham khảo; chọn giá danh mục tại thời điểm bắt đầu dịch vụ, nếu tổ hợp áp dụng khớp và tìm được đúng một giá. Tạm nộp không thay đổi mốc chọn giá. Dòng dịch vụ chưa bắt đầu chỉ có giá dự kiến, chưa có giá chốt theo quy tắc này.

Đây là hai nhánh so sánh độc lập. Không áp cả hai quy tắc lên cùng một dòng để chọn mức thấp hơn hoặc cao hơn theo ý người xử lý.

### 4.2. Hai lịch hẹn có cùng thời gian nhưng khác căn cứ giá

| Thời điểm | Lịch `LH-101`, hồ sơ `NB-101` | Lịch `LH-102`, hồ sơ `NB-102` |
|---|---|---|
| 05/06 09:00 | Xác nhận lịch ngày 12/06, báo giá `BC-101` 600.000; gắn `QT-GIU-01` | Xác nhận lịch ngày 12/06, báo giá tham khảo `BC-102` 600.000; gắn `QT-MOC-02` |
| 06/06 14:00 | Nhận tạm nộp `TN-101` 200.000 của NB-101 | Nhận tạm nộp `TN-102` 200.000 của NB-102 |
| 08/06 10:00 | Danh mục `BG-02` được công bố với hiệu lực từ 10/06 | Cùng sự kiện công bố |
| 12/06 08:00 | Tiếp nhận vào lượt `LK-101`; dòng `YC-101-1` chưa bắt đầu | Tiếp nhận vào lượt `LK-102`; dòng `YC-102-1` chưa bắt đầu |
| 12/06 08:30 | Ghi nhận bắt đầu dịch vụ; đúng cơ sở, đúng dịch vụ và số lượng | Ghi nhận bắt đầu dịch vụ; đúng cơ sở, đúng dịch vụ và số lượng |

Trong bộ dữ liệu, các báo giá đã được xác nhận có lưu nội dung, người thao tác và thời điểm xác nhận. Chứng từ tạm nộp ban đầu chưa phân bổ cho dòng dịch vụ khác. Người nộp cũng là bên sử dụng phần tiền này; không có chuyển tiền giữa hai hồ sơ.

**Kết luận mô phỏng:**

- `YC-101-1`: chọn 600.000 theo `BC-101` và `QT-GIU-01`, dù giá danh mục tại 12/06 là 660.000.
- `YC-102-1`: trước 08:30 chỉ ghi dự kiến 660.000; tại 08:30 chọn 660.000 theo `BG-02` và `QT-MOC-02`.
- Cả hai đều đã tạm nộp 200.000. Sự khác nhau về giá đến từ căn cứ chọn giá, không đến từ chứng từ tạm nộp.

## 5. Phân tích ảnh hưởng của một phiên bản giá mới

### 5.1. Lập danh sách ứng viên, chưa thay giá hàng loạt

Khi mô phỏng tác động của `BG-02`, lọc theo dịch vụ, cơ sở, đơn vị tính và nhóm áp dụng, sau đó tìm các lịch hoặc dòng dịch vụ có mốc liên quan đến khoảng hiệu lực mới. Danh sách thu được là **ứng viên cần đánh giá**, không phải danh sách chắc chắn phải trả thêm.

Một hàng đánh giá tối thiểu gồm:

| Nhóm dữ liệu | Thông tin cần giữ |
|---|---|
| Liên kết | Mã hồ sơ, lịch hẹn, dòng dịch vụ; mã lượt khám nếu đã có |
| Dữ liệu lịch | Ngày giờ đặt, lịch sử xác nhận, ngày giờ dự kiến, lần đổi lịch gần nhất |
| Báo giá | Mã và phiên bản báo giá, mức đã báo, nhãn tham khảo/giữ giá, thời hạn |
| Căn cứ áp dụng | Mã và phiên bản quy tắc, mốc chọn giá, tổ hợp áp dụng |
| Giá | Giá trước, giá ứng viên mới, chênh lệch và trạng thái đánh giá |
| Tạm nộp | Chứng từ, số thực nhận, phần đã phân bổ, phần chưa phân bổ |
| Kiểm soát | Lý do, bằng chứng còn thiếu, người rà soát, quyết định tiếp theo |

Chỉ thêm các trường định danh tối thiểu cần thiết. Danh sách phục vụ kiểm tra giá không cần chép nội dung kết quả chuyên môn hay toàn bộ hồ sơ người bệnh.

### 5.2. Đánh giá theo thứ tự có thể giải thích

1. Kiểm tra đúng dòng dịch vụ và tổ hợp áp dụng. Không có giá hoặc có nhiều giá cùng khớp thì dừng ở trạng thái cần rà soát.
2. Kiểm tra lịch và dòng dịch vụ còn hiệu lực hay đã hủy. Không biến một lịch đã hủy thành khoản cần thu do giá mới.
3. Đọc quy tắc gắn với giao dịch và điều kiện giữ giá, không thay bằng phiên bản quy tắc hiện tại một cách ngầm định.
4. Xác định mốc thời gian từ sự kiện có nguồn rõ ràng. Nếu mốc chưa xảy ra, ghi giá dự kiến thay vì giả lập rằng dịch vụ đã bắt đầu.
5. Đối chiếu các lần đổi lịch, đổi cơ sở hoặc thay dịch vụ với phạm vi được giữ giá.
6. Sinh kết quả đề xuất kèm lý do và chênh lệch; chuyển người có thẩm quyền xem xét những nhánh còn thiếu bằng chứng.
7. Chỉ sau một quyết định mô phỏng hợp lệ mới tính bảng đối chiếu tiền của từng bên. Bảng này không tự tạo giao dịch tiền.

```mermaid
flowchart TD
    A["Phiên bản giá mới được công bố"] --> B["Lập tập lịch và dòng dịch vụ có thể bị ảnh hưởng"]
    B --> C{"Đủ tổ hợp áp dụng và bằng chứng?"}
    C -->|Không| R["Chờ rà soát, ghi rõ dữ liệu thiếu"]
    C -->|Có| D{"Có giữ giá còn hiệu lực và đúng phạm vi?"}
    D -->|Có| E["Đề xuất giá theo ảnh chụp báo giá"]
    D -->|Không| F{"Đã xảy ra mốc chọn giá theo quy tắc?"}
    F -->|Chưa| G["Ghi giá dự kiến, không ghi giá chốt"]
    F -->|Rồi| H["Chọn đúng phiên bản giá tại mốc"]
    E --> I["Lưu lần xác định giá và lý do"]
    H --> I
    I --> J["Đối chiếu phần từng bên và tiền tạm nộp"]
```

Nhánh “không có giữ giá” ở sơ đồ chỉ sử dụng khi đã xác định rõ không có hoặc không còn hiệu lực. Nếu dữ liệu giữ giá đang thiếu, phải đi nhánh chờ rà soát, không coi thiếu dữ liệu là không có cam kết.

## 6. Giá thay đổi và đối chiếu tiền là hai việc khác nhau

### 6.1. Nhánh chỉ có người bệnh tự trả trong bộ dữ liệu

Để nhìn rõ ảnh hưởng của giá, trước hết giả định toàn bộ giá do người bệnh chịu, chưa có khoản nào được phân bổ hoặc hoàn trả:

| Chỉ tiêu | `LH-101`, giữ giá | `LH-102`, giá theo mốc |
|---|---:|---:|
| Giá được chọn cho 1 lần dịch vụ | 600.000 | 660.000 |
| Tiền tạm nộp hợp lệ, chưa phân bổ | 200.000 | 200.000 |
| Đề xuất phân bổ tạm nộp vào dòng này | 200.000 | 200.000 |
| Phần còn thiếu sau phân bổ mô phỏng | 400.000 | 460.000 |
| Chênh lệch so với mức đã báo | 0 | 60.000 |

Không ghi lại chứng từ 200.000 thành 260.000 để làm khớp giá mới. Chứng từ phản ánh sự kiện nhận tiền đã xảy ra; sự kiện thay đổi giá không làm tăng tiền thực nhận.

### 6.2. Nhánh có bên chi trả B, không cộng dồn với nhánh tự trả

Đây là phép tính so sánh độc lập trên cùng hai mức giá, không phải cộng thêm khoản hỗ trợ vào bảng trên. Giả định bộ dữ liệu đã có xác nhận mô phỏng riêng cho B:

- B chịu 60% giá được chọn nhưng tối đa 360.000 cho dòng `DV-A` này.
- Người bệnh chịu phần còn lại.
- Khoản 200.000 do người bệnh nộp chỉ được phân bổ vào phần của người bệnh.
- B chưa chuyển khoản tiền nào; bài không suy ra quyền lợi thật từ thẻ hay hồ sơ bảo hiểm.

```text
Phần B = min(60% × giá được chọn, 360.000)
Phần người bệnh = giá được chọn − phần B
Còn thiếu của người bệnh = phần người bệnh − tạm nộp được phân bổ
Còn thiếu của B = phần B − khoản thực nhận từ B đã phân bổ
```

| Chỉ tiêu | Giá 600.000 | Giá 660.000 |
|---|---:|---:|
| 60% giá | 360.000 | 396.000 |
| Phần B sau giới hạn | 360.000 | 360.000 |
| Phần người bệnh | 240.000 | 300.000 |
| Tạm nộp người bệnh được phân bổ | 200.000 | 200.000 |
| Người bệnh còn thiếu | 40.000 | 100.000 |
| B còn thiếu | 360.000 | 360.000 |

Tại mức 660.000, kiểm tra bảo toàn: `200.000 + 100.000 + 360.000 = 660.000`. Tiền đã nhận trong nhánh này vẫn chỉ là 200.000; 360.000 của B là phần còn chờ đối chiếu, không phải tiền đã thu.

Giá tăng 60.000 nhưng phần của B không tăng vì đã chạm giới hạn mô phỏng. Không được chia chênh lệch thành 36.000 và 24.000 chỉ vì nhìn thấy tỷ lệ 60% và 40%.

Nếu thông số của B chưa được xác nhận, để trạng thái “chờ xác minh phần chi trả”, không tự gán toàn bộ chênh lệch cho người bệnh. Giá dịch vụ có thể đã xác định được trong khi phần từng bên vẫn chưa hoàn tất.

### 6.3. Nếu khoản đã nộp lớn hơn phần người bệnh chịu

Giả sử trong một ca độc lập, giá được chọn hợp lệ là 450.000, quy tắc B vẫn như trên và tạm nộp người bệnh là 200.000:

- B chịu `60% × 450.000 = 270.000`.
- Người bệnh chịu `450.000 − 270.000 = 180.000`.
- Chỉ đề xuất phân bổ 180.000; còn 20.000 chưa phân bổ.

Ghi 20.000 là số dư cần xử lý theo quy trình riêng, không biểu diễn thành khoản “còn thiếu âm”. Không tự chuyển số dư cho lịch khác hoặc coi là đã hoàn tiền. Bài chỉ giữ lịch sử và trạng thái đề xuất, không thực hiện xử lý tiền.

## 7. Lưu được nguồn gốc của mỗi lần xác định giá

### 7.1. Không chỉ lưu hai con số cũ và mới

Một bản ghi có giá 600.000 và 660.000 chưa cho biết tại sao thay đổi, người nào xác nhận hoặc điều kiện nào đã được kiểm tra. Mỗi quyết định mô phỏng cần có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `price_decision_id` | Mã duy nhất của lần xác định giá |
| `service_line_id` | Dòng dịch vụ được xét, không chỉ mã lịch hẹn |
| `price_version_id` | Phiên bản danh mục làm nguồn cho mức giá |
| `quote_id` / `quote_version` | Báo giá làm căn cứ giữ giá nếu có |
| `rule_id` / `rule_version` | Quy tắc đã dùng để chọn giá |
| `selection_event_id` | Sự kiện nghiệp vụ được dùng làm mốc hoặc để kiểm tra thời hạn |
| `occurred_at` | Thời điểm sự kiện nghiệp vụ thực sự xảy ra |
| `recorded_at` | Thời điểm hệ thống ghi nhận sự kiện |
| `scope_snapshot` | Dịch vụ, cơ sở, nhóm, đơn vị và số lượng đã kiểm tra |
| `unit_price`, `amount` | Đơn giá và thành tiền, giữ đơn vị tiền rõ ràng |
| `reason_code`, `evidence_refs` | Lý do quyết định và tham chiếu bằng chứng |
| `reviewer`, `reviewed_at` | Người và thời điểm duyệt nếu nhánh đó cần duyệt |
| `supersedes_decision_id` | Quyết định trước bị thay thế khi có điều chỉnh được chấp nhận |

Dữ liệu tiền tạm nộp và phân bổ tiền tham chiếu quyết định giá tương ứng nhưng vẫn là bản ghi riêng. Không dùng một trường “đã trả” để thay cho lịch sử nhận tiền, phân bổ, hủy phân bổ và hoàn trả.

### 7.2. Ví dụ giải thích được giá giữ lại

```text
Lần xác định giá: DG-101-v1
Dòng dịch vụ: YC-101-1
Tổ hợp: DV-A / CS-01 / NHOM-MP / một lần / số lượng 1
Nguồn giá trong báo giá: BG-01, 600.000
Báo giá: BC-101 phiên bản 1
Quy tắc: QT-GIU-01 phiên bản 1
Sự kiện kiểm tra thời hạn: BD-101 lúc 12/06/2032 08:30+07:00
Lý do: GIU_GIA_DUNG_PHAM_VI_CON_HAN
Giá danh mục để so sánh tại thời điểm bắt đầu: BG-02, 660.000
Giá được chọn: 600.000
Chênh lệch với báo giá: 0
Chứng từ tạm nộp liên quan: TN-101, không phải căn cứ giữ giá
```

Người kiểm tra có thể đi từ `DG-101-v1` về báo giá, phiên bản quy tắc và sự kiện bắt đầu dịch vụ mà không cần đoán từ giá hiện tại trên màn hình danh mục.

### 7.3. Sự kiện đến muộn không được làm mất lịch sử

Một dịch vụ bắt đầu lúc 23:58 ngày 09/06 nhưng sự kiện chỉ được ghi nhận lúc 00:05 ngày 10/06 là ca kiểm thử riêng. Với `QT-MOC-02`, thời điểm nghiệp vụ được xác thực là đầu vào chọn giá; thời điểm hệ thống nhận dữ liệu dùng để truy vết độ trễ. Không tự đổi `occurred_at` để làm khớp một phiên bản giá mong muốn.

Nếu sự kiện đến muộn làm thay đổi kết quả đã đề xuất, giữ quyết định cũ, ghi lý do xem xét lại và tạo quyết định kế tiếp sau bước xác minh được quy định trong dữ liệu mô phỏng. Trạng thái “đang rà soát” không đồng nghĩa quyết định mới đã có hiệu lực.

Tương tự, nếu phát hiện một khoảng hiệu lực nhập sai, không sửa lịch sử hàng loạt bằng phiên bản giá vừa sửa. Cần phân biệt sửa dữ liệu nguồn với việc chấp nhận tác động đến từng dòng đã có quyết định.

## 8. Các nhánh ngoại lệ liên quan trực tiếp đến lịch và tạm nộp

### 8.1. Đổi lịch sau khi đã báo giữ giá

Nếu `LH-101` chỉ đổi từ 08:30 sang 09:30 trong ngày 12/06, cùng cơ sở và dịch vụ, dữ liệu giả lập cho phép tiếp tục xét giữ giá. Ghi một sự kiện đổi giờ liên kết lịch cũ và lịch mới, không tạo thêm một lịch hoạt động trùng mà quên đóng liên kết trước.

Nếu đổi sang ngày 16/06, điều kiện thời hạn và điều kiện đổi ngày đều cần rà soát. Không xóa `BC-101`, không viết lại thời điểm đặt lịch thành ngày mới và không tự kết luận giữ giá vô hạn vì đã nộp 200.000.

Trong một ca kiểm thử đặt trùng độc lập, hồ sơ giả lập `NB-X` gửi hai yêu cầu cho `DV-A/CS-01`, cùng khung 09:00–09:30 ngày 12/06/2032. Lần gửi lại cùng mã yêu cầu phải trả về lịch đã tạo, không tạo lịch, báo giá hoặc chứng từ thứ hai. Nếu hai mã yêu cầu khác nhau nhưng cùng người, dịch vụ và khung giờ, đưa vào cảnh báo trùng để tiếp nhận xác minh; không tự xóa lịch có báo giá giữ giá hoặc tự nhân đôi khoản tạm nộp. Ca này kiểm chứng tính nhất quán của lịch, không giả định hai lịch của hai hồ sơ khác nhau ở mục 4 là trùng.

### 8.2. Đổi dịch vụ hoặc thêm dịch vụ

Giữ giá cho `DV-A` không áp sang `DV-B` chỉ vì nằm trong cùng lượt khám. Dịch vụ thêm cần dòng yêu cầu và căn cứ giá riêng. Tiền tạm nộp còn dư cũng không tự phân bổ cho dòng thêm nếu chưa có căn cứ sử dụng khoản tiền đó trong mô hình.

### 8.3. Hủy sau khi đã tạm nộp

Lịch bị hủy cần được loại khỏi danh sách dự kiến cung cấp dịch vụ. Trong ca giả lập không phát sinh phí hủy và dịch vụ chưa bắt đầu, 200.000 vẫn là khoản đã nhận; nếu đã phân bổ thì phải có lịch sử hủy phân bổ trước khi xác định số dư cần xử lý.

Một đề xuất hoàn trả, trạng thái được duyệt và sự kiện tiền thực sự được hoàn là ba mốc khác nhau. Không ghi “đã hoàn” chỉ vì lịch chuyển sang trạng thái hủy. Không tạo thêm khoản 60.000 phải thu do giá danh mục tăng sau khi lịch đã hủy.

### 8.4. Gộp hồ sơ trùng

Nếu hai hồ sơ giả lập được xác nhận là cùng người, việc gộp cần phê duyệt thủ công và lưu vết theo quy trình riêng. Trong phạm vi bài này, phải giữ liên kết mã hồ sơ nguồn, lịch hẹn, báo giá và chứng từ tạm nộp; không đổi giá chỉ vì mã hồ sơ đích khác.

Hai chứng từ cùng số tiền không phải là chứng từ trùng. Cũng không được cộng số dư hai lần vì một chứng từ xuất hiện dưới cả mã nguồn và mã đích. Tra cứu phải truy nguyên về cùng sự kiện nhận tiền.

### 8.5. Điều chỉnh kết quả dịch vụ

Một phiên bản kết quả được sửa cần giữ quan hệ trước/sau và lý do theo quy trình kết quả. Điều đó không tự tạo một lần dịch vụ tính phí mới hoặc một lần xác định giá mới. Chỉ nếu có một sự kiện nghiệp vụ độc lập, được xác nhận thuộc phạm vi tính giá, mới đưa nó vào quy trình giá tương ứng.

## 9. Quyền truy cập và trình bày cho người sử dụng

Bảng sau là phân quyền giả lập cho bài, không phải chuẩn phân quyền bắt buộc của mọi cơ sở:

| Vai trò mô phỏng | Được xem/thực hiện | Giới hạn |
|---|---|---|
| Người quản lý danh mục | Soạn phiên bản giá, ngày hiệu lực và phạm vi áp dụng | Không tự sửa chứng từ tạm nộp hoặc ghi đè báo giá đã xác nhận |
| Người duyệt danh mục | Duyệt bản công bố theo phân công | Không mặc nhiên được duyệt mọi ngoại lệ giữ giá |
| Nhân viên lịch hẹn/tiếp nhận | Xem báo giá liên quan, trạng thái giữ giá và thông tin cần rà soát | Không xem toàn bộ hồ sơ chuyên môn để giải thích một mức giá |
| Người rà soát giá | Xem bằng chứng thuộc ca được giao, ghi quyết định và lý do | Không tự đánh dấu tiền đã thu thêm hoặc đã hoàn |
| Nhân viên đối chiếu viện phí | Xem quyết định giá, phần từng bên, nhận tiền và phân bổ | Không thay mốc bắt đầu dịch vụ nhằm chọn một mức giá khác |
| Người bệnh trên kênh giả lập | Xem lịch, giá đã báo, trạng thái dự kiến/chốt và khoản của mình | Không thấy thông tin của hồ sơ khác hoặc dữ liệu không thuộc phạm vi truy cập |
| Người kiểm tra được cấp quyền | Đọc lịch sử quyết định và bằng chứng cần thiết | Không sửa lịch sử để làm khớp kết quả mong muốn |

Trên màn hình, phân biệt rõ:

- “Giá tham khảo tại lúc đặt lịch: 600.000”.
- “Giá dự kiến tại ngày dự kiến cung cấp: 660.000, chưa chốt”.
- “Giá được giữ theo báo giá BC-101: 600.000”.
- “Tiền tạm nộp đã nhận: 200.000; đã phân bổ: 0”, nếu chưa có sự kiện phân bổ.

Một nội dung giải thích trong giao diện giả lập nên nêu mức cũ, mức đề xuất, lý do, điều kiện và tình trạng xác nhận. Nhãn “đã hiển thị thông báo” phải tách khỏi “đã được người có thẩm quyền xác nhận”. Bài không yêu cầu gửi thông báo hay liên hệ thực tế.

## Sản phẩm mẫu: bộ quyết định giá và đối chiếu đầu-cuối

**Đầu vào:** Dùng đúng hai lịch ở mục 4, độc lập theo từng hồ sơ. Báo giá `BC-101` và `BC-102` đều là phiên bản 1; hai quy tắc cũng dùng phiên bản 1. Sự kiện bắt đầu `BD-101` và `BD-102` đều xảy ra 12/06/2032 08:30+07:00, được ghi nhận lúc 08:31 cùng ngày. Bảng tài chính dưới đây chỉ dùng nhánh B ở mục 6.2, với xác nhận mô phỏng cho B đã đủ; không cộng nhánh tự trả ở mục 6.1.

**Luồng xử lý:** Ngày 08/06 lập hai hàng ứng viên ảnh hưởng khi công bố `BG-02`, chưa sửa báo giá hay tiền. Lúc tiếp nhận ngày 12/06, hệ thống lưu liên kết lượt khám/dòng dịch vụ; `YC-102-1` vẫn chỉ có dự kiến. Sau khi xác thực hai sự kiện bắt đầu, người rà soát giả lập `RS-01` kiểm tra nguồn, phạm vi, thời hạn và xác nhận bộ quyết định lúc 08:35. Bảng dưới là sản phẩm dữ liệu sau bước xác nhận, không phải lệnh tác động hệ thống thật.

| Trường đầu ra | Hồ sơ NB-101 | Hồ sơ NB-102 |
|---|---|---|
| Liên kết nghiệp vụ | LH-101 → LK-101 → YC-101-1 | LH-102 → LK-102 → YC-102-1 |
| Quyết định và trạng thái | DG-101-v1, đã xác nhận mô phỏng | DG-102-v1, đã xác nhận mô phỏng |
| Căn cứ báo giá | BC-101/v1, giữ giá | BC-102/v1, tham khảo |
| Quy tắc | QT-GIU-01/v1 | QT-MOC-02/v1 |
| Sự kiện căn cứ | BD-101; bắt đầu 08:30, ghi nhận 08:31 | BD-102; bắt đầu 08:30, ghi nhận 08:31 |
| Phạm vi kiểm tra | DV-A, CS-01, NHOM-MP, một lần, số lượng 1 | DV-A, CS-01, NHOM-MP, một lần, số lượng 1 |
| Nguồn giá được chọn | BG-01 qua ảnh chụp BC-101 | BG-02 tại mốc bắt đầu |
| Giá danh mục để so sánh tại mốc | 660.000 VND | 660.000 VND |
| Giá chọn / chênh với báo giá | 600.000 / 0 VND | 660.000 / +60.000 VND |
| Lý do | GIU_GIA_DUNG_PHAM_VI_CON_HAN | GIA_TAI_MOC_BAT_DAU |
| Người/thời điểm xác nhận | RS-01, 12/06/2032 08:35+07:00 | RS-01, 12/06/2032 08:35+07:00 |
| Bản trước bị thay thế | Không có, quyết định đầu tiên | Không có, quyết định đầu tiên |

Bằng chứng đính kèm mỗi quyết định là tham chiếu đến báo giá, quy tắc, lịch sử lịch, sự kiện bắt đầu và phiên bản danh mục tương ứng. Giữ các phiên bản đó để người kiểm tra tái lập được kết quả. Đây là mẫu nghiệp vụ nội bộ của bài, không phải tài nguyên FHIR hoàn chỉnh.

**Bảng đối chiếu sau quyết định:** Mới lập đề xuất phân bổ; chưa thực hiện phân bổ hay thu/hoàn. Vì thế phân biệt rõ phần đã phân bổ thực tế đang bằng 0 với kết quả sau phân bổ mô phỏng.

| Khoản đối chiếu, VND | NB-101 | NB-102 |
|---|---:|---:|
| Tổng giá được xác nhận mô phỏng | 600.000 | 660.000 |
| Phần B, chưa nhận tiền từ B | 360.000 | 360.000 |
| Phần người bệnh | 240.000 | 300.000 |
| Tiền người bệnh đã thực nộp, TN-101 hoặc TN-102 | 200.000 | 200.000 |
| Đã phân bổ thực tế tại thời điểm lập bảng | 0 | 0 |
| Đề xuất phân bổ từ chứng từ vào phần người bệnh | 200.000 | 200.000 |
| Người bệnh còn thiếu sau phân bổ mô phỏng | 40.000 | 100.000 |
| B còn thiếu sau phân bổ mô phỏng | 360.000 | 360.000 |
| Số dư tạm nộp chưa phân bổ sau mô phỏng | 0 | 0 |

Hai phép kiểm tra độc lập: `200.000 + 40.000 + 360.000 = 600.000` và `200.000 + 100.000 + 360.000 = 660.000`. Không gộp tiền hai hồ sơ hoặc coi đề xuất phân bổ đã là sự kiện phân bổ.

**Bốn quyết định thiết kế cần giải thích:**

1. **Chốt theo dòng dịch vụ, không theo toàn lịch:** Dịch vụ thêm hoặc đổi cơ sở có thể khác điều kiện giữ giá; liên kết đến `YC-101-1` tránh áp giá cũ cho mọi dòng trong lượt.
2. **Giữ ảnh chụp báo giá và phiên bản quy tắc:** `BG-01` đã hết hiệu lực cho chọn giá danh mục tại 12/06 nhưng vẫn là nguồn của mức được giữ trong `BC-101`. Không kéo dài hiệu lực `BG-01` để hợp thức hóa quyết định.
3. **Tách phần phải chịu, đã nhận và phân bổ:** B chịu 360.000 không có nghĩa đã nhận 360.000; hai khoản tạm nộp không chứng minh giữ giá. Tách ba lớp giúp giải thích đúng 60.000 chênh lệch và không sửa chứng từ.
4. **Lưu hai thời điểm và quan hệ thay thế:** Giờ xảy ra phục vụ quy tắc chọn giá; giờ ghi nhận cho biết độ trễ. Khi sửa bằng chứng, tạo quyết định kế tiếp được xác nhận thay vì mất bản cũ.

**Nhánh ngoại lệ:** Nếu chỉ còn nhãn “giữ giá” nhưng mất bản `BC-101`, ghi kết quả “chờ rà soát, thiếu báo giá phiên bản 1”, chưa tạo quyết định chốt thay thế 660.000. Tiền `TN-101` vẫn 200.000 chưa phân bổ. Nếu đổi ngày sang 16/06, lưu sự kiện đổi ngày và chuyển rà soát theo `QT-GIU-01`; không tự giữ giá vô hạn hoặc kết luận phải thu thêm. Nếu chưa bắt đầu `YC-102-1`, giữ 660.000 ở trạng thái dự kiến, không gắn giờ dự kiến thành sự kiện đã xảy ra.

Bộ tiêu chí nghiệm thu dùng để kiểm tra lại sản phẩm:

| Mã | Given: dữ kiện | When: hành động mô phỏng | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | BC-101/v1 đầy đủ, đúng phạm vi, bắt đầu trước hạn | Xác nhận BD-101 | DG-101-v1 chọn 600.000, nêu nguồn giữ giá; TN-101 giữ nguyên 200.000 |
| AC-02 | BC-102 chỉ tham khảo, YC-102-1 chưa bắt đầu | Nhân viên tiếp nhận mở ca | Hiển thị dự kiến 660.000, chưa có giá chốt hoặc khoản đã thu thêm |
| AC-03 | BD-102 hợp lệ lúc 08:30 ngày 12/06 | Chạy quy tắc QT-MOC-02/v1 | DG-102-v1 chọn BG-02, 660.000; chênh so với báo giá là 60.000 |
| AC-04 | Thiếu bản BC-101 nhưng có nhãn giữ giá | Đánh giá tác động giá mới | Chờ rà soát, nêu bằng chứng thiếu; không ghi đè báo giá hoặc tự áp 660.000 |
| AC-05 | Giá 660.000, B đã xác nhận chịu 60% tối đa 360.000 | Lập đối chiếu và đề xuất phân bổ TN-102 | B 360.000; người bệnh 300.000, còn thiếu mô phỏng 100.000; tiền thực nhận 200.000 |
| AC-06 | Đã xử lý BD-102 và TN-102 | Nhận lại đúng mã sự kiện | Dùng lại liên kết đã có, không nhân đôi quyết định hiện hành, dòng dịch vụ hay phân bổ |

## 10. Kịch bản kiểm chứng mô hình

| Mã | Đầu vào hoặc thay đổi giả lập | Kết quả cần quan sát |
|---|---|---|
| KT-01 | `LH-101` đúng bộ dữ liệu, bắt đầu 12/06 | Chọn 600.000; trỏ `BC-101`, `QT-GIU-01`; tiền thực nhận vẫn 200.000 |
| KT-02 | `LH-102` mới tiếp nhận lúc 08:00, chưa bắt đầu | Có dự kiến 660.000, chưa ghi giá chốt theo `QT-MOC-02` |
| KT-03 | `LH-102` bắt đầu lúc 08:30 ngày 12/06 | Chọn `BG-02`, 660.000; không giữ giá từ chứng từ tạm nộp |
| KT-04 | Sự kiện chọn giá tại đúng 10/06 00:00, không có giữ giá | Khớp `BG-02` duy nhất |
| KT-05 | `LH-101` đổi ngày sang 16/06 | Chuyển rà soát; giữ lịch sử cũ; chưa tự kết luận khoản thu thêm |
| KT-06 | Thiếu bản báo giá nhưng có nhãn “giữ giá” trên lịch | Ghi thiếu bằng chứng, không coi là không có giữ giá |
| KT-07 | Nhận lại cùng mã sự kiện bắt đầu dịch vụ | Không tạo thêm dòng dịch vụ, quyết định hiện hành hoặc phân bổ trùng |
| KT-08 | Nhánh B với giá 660.000 | B 360.000; người bệnh 300.000; sau phân bổ 200.000, người bệnh còn 100.000 |
| KT-09 | Lịch đã hủy, dịch vụ chưa bắt đầu, không có phí hủy trong ca | Không tạo chênh lệch phải thu do giá mới; khoản tạm nộp còn truy nguyên được |
| KT-10 | Có hai bản giá cùng khớp tại mốc chọn giá | Chặn chốt tự động, ghi lỗi xung đột và chờ rà soát |
| KT-11 | Nhận sự kiện bắt đầu muộn qua ranh giới hiệu lực | Giữ cả thời điểm xảy ra và thời điểm ghi nhận; quyết định được giải thích từ mốc đúng |
| KT-12 | Một phiên bản kết quả được điều chỉnh | Không tự sinh thêm dịch vụ tính giá hoặc nhân đôi khoản tạm nộp |
| KT-13 | NB-X gửi hai yêu cầu cho cùng dịch vụ và khung giờ ở mục 8.1 | Cùng mã yêu cầu trả về lịch cũ; khác mã nhưng trùng nội dung thì cảnh báo xác minh, không nhân đôi tiền |

Các dấu hiệu mô hình chưa đạt gồm: chỉ lưu giá mới nhất; sửa chứng từ nhận tiền theo mức mới; coi mọi lịch đã đặt là được giữ giá; chia chênh lệch cho các bên mà bỏ qua giới hạn; hoặc có quyết định nhưng không tìm lại được phiên bản quy tắc đã dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy đã tạm nộp 200.000 nên tự dùng giá 600.000 | Gộp sự kiện tiền với điều khoản báo giá; có thể giữ sai giá cho LH-102 | Sai: TN-102 → giá cũ. Đúng: kiểm tra BC-102 và QT-MOC-02; trước bắt đầu chỉ dự kiến, sau bắt đầu hợp lệ chọn BG-02 |
| Cập nhật mọi lịch tương lai thành 660.000 | Dùng tập ứng viên như tập phải thu; làm mất giữ giá hợp lệ của LH-101 | Lập từng hàng đánh giá, lưu BC-101/v1 và kết quả 600.000 khi đủ điều kiện; ca thiếu bằng chứng chuyển rà soát |
| Ghi chứng từ tạm nộp từ 200.000 thành 260.000 để khớp giá tăng | Không tách khoản đã nhận khỏi khoản có thể còn thiếu; báo cáo tiền bị tăng khống | Giữ TN-102 là 200.000; ghi chênh giá 60.000 vào quyết định, đối chiếu phần từng bên riêng, không tạo tiền thu thêm |
| Chia chênh lệch 60.000 theo B 36.000 và người bệnh 24.000 | Bỏ qua giới hạn 360.000; làm sai trách nhiệm theo bộ quy tắc giả lập | Tính lại trên tổng giá: B = min(396.000, 360.000); người bệnh 300.000, tăng 60.000 so với giá 600.000 |
| Chọn BG-02 vì sự kiện tới hệ thống ngày 10/06 dù xảy ra 09/06 23:58 | Nhầm giờ ghi nhận với mốc nghiệp vụ; sai phiên bản tại ranh giới | Xác minh cả hai thời điểm và múi giờ; với QT-MOC-02 dùng thời điểm bắt đầu đã xác thực, lưu bản xem xét lại nếu trước đó chọn sai |
| Hủy lịch đồng nghĩa đã hoàn toàn bộ tiền | Bỏ qua phân bổ, hủy phân bổ và bằng chứng hoàn; mất dấu số dư | Giữ chứng từ gốc, ghi sự kiện hủy; nếu có phân bổ thì lưu hủy phân bổ; chỉ ghi đã hoàn khi có sự kiện hoàn thực tế trong mô hình |
| Thiếu báo giá nhưng coi như không có giữ giá | Mặc định dữ liệu thiếu là phủ định; tự áp giá mới dù chưa đủ căn cứ | Ghi chính xác tài liệu/phiên bản thiếu và người rà soát; chặn chốt thay thế đến khi xác minh xong |
| Gộp hồ sơ rồi cộng hai lần cùng chứng từ hoặc tính phí lại khi sửa kết quả | Dùng mã hồ sơ/phiên bản kết quả như sự kiện tiền/dịch vụ mới | Giữ liên kết nguồn–đích sau duyệt gộp thủ công, đếm tiền theo mã sự kiện nhận tiền duy nhất; lưu chuỗi kết quả trước/sau mà không tự sinh dòng phí |

## Bài thực hành

Các bài độc lập; chỉ dùng số liệu của từng bài, không cộng hai lịch hay các nhánh chi trả thành một hồ sơ thanh toán. Sản phẩm là bản ghi quyết định và bảng đối chiếu giả lập, không phải lệnh điều chỉnh giá hoặc xử lý tiền trên hệ thống thật.

1. **Cơ bản, đổi giờ trong phạm vi giữ giá.** Đầu vào: LH-101/YC-101-1, BC-101/v1 giữ 600.000, QT-GIU-01/v1; đổi 08:30 sang 09:30 ngày 12/06/2032, cùng DV-A, CS-01 và số lượng 1; sự kiện bắt đầu hợp lệ đúng 09:30, TN-101 vẫn 200.000 chưa phân bổ. Đầu ra: ghi nguồn giá, giá chọn, điều kiện đã kiểm tra và danh sách liên kết lịch sử phải giữ.
2. **Phân biệt bằng chứng tiền và giữ giá.** Đầu vào: LH-102/YC-102-1 có BC-102/v1 tham khảo 600.000 và QT-MOC-02/v1; TN-102 đã nhận 200.000; tiếp nhận 12/06 08:00 nhưng chưa bắt đầu; BG-02 660.000 là giá danh mục khớp duy nhất cho ngày dự kiến. Người bệnh giả lập cho rằng đã tạm nộp nên được dùng 600.000. Đầu ra: lập bảng chứng từ chứng minh điều gì, nhãn giá lúc 08:00 và thông tin cần có để chốt. Không kết luận quyền lợi thực tế.
3. **Đối chiếu có giới hạn bên chi trả.** Đầu vào: YC-102-1 đã xác nhận mô phỏng giá 660.000; B có xác nhận chịu 60% tối đa 360.000, chưa trả tiền; TN-102 của người bệnh 200.000 chưa phân bổ. Đầu ra: bảng tổng giá, phần từng bên, tiền thực nhận, đề xuất phân bổ và phần còn thiếu sau phân bổ mô phỏng; kiểm tra tổng, giải thích vì sao 460.000 không phải toàn bộ khoản riêng người bệnh chịu.
4. **Ngoại lệ, bằng chứng giờ xảy ra đến muộn.** Đầu vào độc lập: YC-X dùng QT-MOC-02/v1, không giữ giá; quyết định DG-X-v1 đã chọn BG-02 660.000 từ giờ bắt đầu nhập sai 10/06/2032 00:05. Bằng chứng xác thực sau đó cho thấy bắt đầu thật 09/06/2032 23:58, ghi nhận hệ thống 10/06 00:05; không có tiền thu thêm. Đầu ra: mô tả trạng thái chờ rà soát, bản trước/bản kế tiếp sau xác minh, giá đúng theo hai khoảng hiệu lực mục 4; chỉ ra trường nào không được sửa hoặc xóa mất lịch sử.
5. **Tổng hợp hủy lịch, chống nhân đôi số dư.** Đầu vào độc lập: LH-H đã hủy trước khi bắt đầu; ca này không có phí hủy; chứng từ TN-H thực nhận 200.000 đã phân bổ toàn bộ cho một dòng dự kiến. Hai mã hồ sơ nguồn/đích đã được duyệt gộp thủ công, cả hai màn hình đều trỏ đúng TN-H duy nhất. Chưa có sự kiện hoàn tiền. Đầu ra: liệt kê các bản ghi cần giữ, sự kiện hủy phân bổ cần có và trạng thái số dư sau hủy phân bổ; nêu ít nhất hai kiểm tra ngăn tự thu thêm, hoàn khống hoặc đếm tiền hai lần.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Giữ 600.000**, nguồn ảnh chụp BC-101/v1 chứa BG-01, theo QT-GIU-01/v1. Kiểm tra cùng ngày, cơ sở, dịch vụ, đơn vị/số lượng và 12/06 09:30 còn trước 15/06 00:00. Giữ liên kết lịch trước/sau đổi giờ, sự kiện đổi lịch, báo giá, quy tắc và sự kiện bắt đầu; quyết định trỏ đúng YC-101-1. TN-101 giữ 200.000 chưa phân bổ vì đổi giờ không phát sinh sự kiện nhận hay phân bổ tiền.
2. TN-102 chứng minh đã nhận 200.000, chưa chứng minh giữ giá; BC-102 chỉ chứng minh mức tham khảo đã báo và QT-MOC-02 xác định mốc bắt đầu. Lúc 08:00 hiển thị “giá dự kiến 660.000, chưa chốt”, không gán 08:00 thành giờ bắt đầu. Muốn chốt cần sự kiện bắt đầu đã xác thực, thời điểm/múi giờ, phạm vi áp dụng và đúng một giá khớp. Nếu bắt đầu 12/06 đúng dữ liệu thì BG-02 660.000; không suy ra từ lời nói hoặc tạm nộp thành quyền giữ giá thật.
3. Tổng 660.000; B = min(396.000, 360.000) = **360.000**, người bệnh **300.000**. Thực nhận người bệnh 200.000, thực nhận B 0; phân bổ thực tế hiện 0, đề xuất phân bổ 200.000 vào phần người bệnh. Sau phân bổ mô phỏng, người bệnh thiếu **100.000**, B thiếu **360.000**, số dư tạm nộp 0. Kiểm tra 200.000 + 100.000 + 360.000 = 660.000. Khoản 460.000 là tổng còn thiếu của hai bên sau mô phỏng, không riêng người bệnh; giới hạn của B khiến toàn bộ chênh giá 60.000 thuộc phần người bệnh trong bộ dữ liệu này.
4. Gắn ca “chờ rà soát giờ bắt đầu”, liên kết bằng chứng mới và giữ nguyên DG-X-v1 cùng đầu vào cũ. Sau xác minh/duyệt mô phỏng theo phân quyền, tạo **DG-X-v2 chọn BG-01 600.000**, trỏ supersedes_decision_id về DG-X-v1, ghi lý do sửa mốc và người/thời điểm xác nhận. Giờ xảy ra đúng là 09/06 23:58; giờ ghi nhận vẫn 10/06 00:05. Không xóa bản cũ, sửa giờ ghi nhận hoặc sửa danh mục để che lỗi. Giảm 60.000 so với quyết định cũ chưa là sự kiện hoàn tiền vì đầu vào không có tiền thu thêm.
5. Giữ lịch hủy, dòng dự kiến, TN-H gốc, phân bổ cũ, phê duyệt gộp và ánh xạ hồ sơ nguồn–đích. Tạo bản ghi hủy phân bổ tham chiếu đúng phân bổ cũ; sau bước đó TN-H vẫn thực nhận **200.000**, phân bổ hiện hành **0**, số dư chưa phân bổ **200.000**, trạng thái cần xử lý tiếp. Đếm TN-H đúng một lần bằng định danh sự kiện nhận tiền; không đếm theo số lần hiển thị hồ sơ. Kiểm tra lịch hủy không bị quy trình giá mới sinh thêm 60.000 phải thu; không cho nhãn “đã hoàn” khi thiếu sự kiện hoàn. Nếu hủy phân bổ chưa hoàn tất, phải hiển thị đang xử lý, chưa ghi số dư như đã hoàn thành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngày công bố BG-02 khác với ngày bắt đầu hiệu lực, và mỗi ngày dùng vào việc gì?
2. Ở đúng 10/06/2032 00:00, BG-01 và BG-02 có cùng khớp theo quy ước khoảng hiệu lực của bài không?
3. Nếu giá danh mục tại mốc là 660.000, vì sao DG-101-v1 vẫn có thể chọn 600.000 mà không sửa ngày hết hiệu lực BG-01?
4. Khi B chưa xác nhận thông số chi trả nhưng giá dịch vụ đã xác định, có thể gọi toàn bộ giá trừ tiền tạm nộp là khoản người bệnh phải trả không?
5. Một lần đăng nhập hoặc nhãn “đã hiển thị thông báo” có đủ chứng minh đã chấp thuận chênh lệch giá không?
6. Với ca độc lập giá 450.000, B chịu 60% tối đa 360.000 và người bệnh đã nộp 200.000, có nên hiển thị người bệnh còn thiếu −20.000 không?
7. Khi một kết quả có phiên bản điều chỉnh, vì sao không tự tạo dòng giá mới? Người rà soát giá có cần đọc toàn bộ nội dung chuyên môn không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Công bố 08/06 cho biết thời điểm có thông tin để lập tập ứng viên ảnh hưởng; hiệu lực 10/06 00:00 xác định giá danh mục tại mốc mà quy tắc yêu cầu. Biết thông tin sớm không làm giá có hiệu lực sớm.
2. Không. Theo quy ước riêng của bài, đầu bao gồm và cuối không bao gồm nên tại mốc đó chỉ BG-02 khớp. Nếu dữ liệu vẫn cho hai giá khớp thì đó là xung đột cần rà soát, không tự chọn giá thấp hơn.
3. BC-101/v1 giữ mức trong ảnh chụp theo QT-GIU-01/v1 khi còn hạn và đúng phạm vi. Quyết định dùng căn cứ giữ giá đã xác nhận, không tuyên bố BG-01 vẫn là giá danh mục đang hiệu lực ngày 12/06.
4. Không. Cần tách trạng thái “giá đã xác định” khỏi “chờ xác minh phần chi trả”; chưa có dữ kiện để phân bổ trách nhiệm cho người bệnh và B. Tạm nộp chỉ xác nhận khoản đã nhận, không lấp được dữ liệu trách nhiệm còn thiếu.
5. Không. Đó chỉ là sự kiện truy cập/hiển thị; cần bằng chứng xác nhận và thẩm quyền theo quy tắc của tình huống. Bài không xác lập yêu cầu chấp thuận hay nghĩa vụ pháp lý thực tế.
6. Không. B = 270.000, người bệnh = 180.000; chỉ đề xuất phân bổ 180.000, còn dư chưa phân bổ 20.000. Người bệnh còn thiếu sau mô phỏng 0; số dư 20.000 cần trạng thái xử lý riêng, chưa phải đã hoàn.
7. Điều chỉnh phiên bản kết quả không chứng minh có thêm một lần dịch vụ thuộc phạm vi tính phí. Giữ chuỗi phiên bản và chỉ xét giá mới khi có sự kiện nghiệp vụ độc lập, được xác nhận; người rà soát giá chỉ xem định danh, trạng thái và bằng chứng cần thiết theo quyền, không mặc nhiên xem toàn bộ nội dung chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Từng quyết định trỏ đúng hồ sơ, lịch, lượt nếu có và dòng dịch vụ; không chốt giá chung cho mọi dòng trong lịch.
- [ ] Lưu được BC-101/BC-102 đúng phiên bản và phân biệt rõ nhãn giữ giá với tham khảo.
- [ ] Quy tắc chọn giá ghi rõ phiên bản, mốc sự kiện, múi giờ, phạm vi và hạn giữ giá; thử đúng mốc 10/06 00:00.
- [ ] Mỗi tổ hợp khớp đúng một giá tại mốc; thiếu hoặc chồng giá đều chặn chốt tự động và nêu lý do rà soát.
- [ ] Chưa có sự kiện bắt đầu thì QT-MOC-02 chỉ tạo giá dự kiến; không dùng lịch dự kiến hoặc giờ tiếp nhận thay thế.
- [ ] Kiểm chứng số 600.000/660.000, B tối đa 360.000 và người bệnh còn thiếu mô phỏng 40.000/100.000 mà không cộng hai ca.
- [ ] Chứng từ thực nhận 200.000 giữ nguyên; bảng tách phần chịu, thực nhận, phân bổ hiện hành và đề xuất phân bổ.
- [ ] Sự kiện đến muộn giữ cả giờ xảy ra và giờ ghi nhận; quyết định thay thế có lý do, bằng chứng và quan hệ với bản cũ.
- [ ] Đổi ngày ngoài phạm vi hoặc thiếu báo giá giữ giá đi nhánh rà soát; không tự thu chênh lệch hoặc giữ giá vô hạn.
- [ ] Hủy lịch giữ chứng từ, có lịch sử hủy phân bổ khi cần; không đánh dấu đã hoàn khi chưa có sự kiện hoàn.
- [ ] Gửi lại yêu cầu không nhân đôi lịch/tiền; gộp hồ sơ có duyệt thủ công, giữ ánh xạ và chỉ tính mỗi chứng từ một lần; sửa kết quả không tự sinh phí.
- [ ] Vai trò giá/tiếp nhận/đối chiếu chỉ xem và sửa phần được giao; toàn bộ mã, quy tắc giữ giá và chi trả vẫn được gắn nhãn giả lập, không hướng dẫn lâm sàng hay giao dịch thật.

## 11. Kết luận

Một thay đổi giá cần được giải thích từ đúng dòng dịch vụ, phiên bản danh mục, mốc nghiệp vụ và điều kiện giữ giá. Lịch hẹn chứng minh dự kiến cung cấp dịch vụ; chứng từ tạm nộp chứng minh tiền đã nhận. Muốn kết luận dùng giá cũ hay mới, phải có căn cứ riêng cho quyết định giá.

Mô hình tốt cho phép kiểm tra ba câu hỏi độc lập: **Vì sao chọn mức giá này? Mỗi bên chịu bao nhiêu theo dữ liệu đã xác nhận? Tiền nào đã thực nhận và đã phân bổ vào đâu?** Khi một câu chưa đủ bằng chứng, giữ trạng thái chờ rà soát thay vì tự tạo kết luận hoặc giao dịch.

## Tài liệu tham khảo

Các nguồn chính thống sau dùng để tham khảo mô hình dữ liệu và truy nguyên. Quy tắc giữ giá, khoảng hiệu lực đầu bao gồm/cuối không bao gồm, tỷ lệ 60%, giới hạn 360.000 và các quyền mô phỏng trong bài do tình huống đặt ra; không phải quy tắc pháp lý, quyền lợi bảo hiểm hoặc yêu cầu bắt buộc của FHIR. Khi triển khai thật phải làm rõ quy tắc được cơ sở phê duyệt, không suy ra từ một tài nguyên chuẩn.

1. [HL7 FHIR R5 — ChargeItemDefinition](https://hl7.org/fhir/R5/chargeitemdefinition.html). Tra cứu định nghĩa mã tính phí, phiên bản, điều kiện áp dụng và thành phần giá; hỗ trợ tách định nghĩa giá khỏi lần phát sinh dịch vụ.
2. [HL7 FHIR R5 — ChargeItem](https://hl7.org/fhir/R5/chargeitem.html). Tra cứu dữ liệu hành chính của lần phát sinh liên quan tính phí và thời điểm phát sinh; phần Boundaries and Relationships làm rõ ChargeItem không phải giao dịch chuyển tiền thực tế.
3. [HL7 FHIR R5 — Account](https://hl7.org/fhir/R5/account.html). Tra cứu phạm vi theo dõi phí và các bên chịu trách nhiệm thanh toán; không dùng sự hiện diện của Account để suy ra tỷ lệ chi trả hay tiền đã thực nhận.
4. [HL7 FHIR R5 — Provenance](https://hl7.org/fhir/R5/provenance.html). Tra cứu nguồn, hoạt động, chủ thể và phiên bản đã tạo hoặc sửa dữ liệu để thiết kế truy nguyên quyết định giá; không thay thế bước phê duyệt nghiệp vụ của tình huống.
