# Mở ca, bàn giao quỹ và xác nhận số đầu ca

> **Trọng tâm bài học:** Xác định trạng thái đầu ca mô phỏng bằng đúng tập nhãn số có phiên bản, không chỉ bằng một tổng điểm. **Nguyên tắc cốt lõi:** Hai vai trò chỉ xác nhận cùng một đề xuất và cùng ảnh chụp đã kiểm tra; thay đổi nội dung phải được nhận diện riêng, không viết lại lịch sử.

> **Phạm vi của bài:** Toàn bộ tình huống dưới đây diễn ra trong lớp học bằng trạng thái ca mô phỏng, nhãn số có phiên bản và điểm học tập không quy đổi. Các từ “quỹ”, “bàn giao” và “số đầu ca” trong tiêu đề chỉ được dùng để đặt tên cho một bộ dữ liệu giả lập được chuyển giữa hai vai trò. Bài không mô tả thao tác với tài sản thật, giao dịch thật hoặc hoạt động chuyên môn lâm sàng.

## Mục tiêu học tập

- Phân biệt ca mô phỏng, bộ nhãn số, ảnh chụp dữ liệu và bản ghi xác nhận.
- Xác định đúng tập nhãn và phiên bản dùng để tính tổng điểm đầu ca.
- Thiết kế điều kiện chuyển trạng thái, quyền theo vai trò và dấu vết thay đổi.
- Phát hiện nhãn trùng, phiên bản cũ và thay đổi phát sinh sau thời điểm chụp dữ liệu.
- Viết tiêu chí kiểm chứng để ngăn mở ca mô phỏng khi dữ liệu hai bên chưa khớp.

## 1. Bài toán nghiệp vụ cần phân tích

Trong một bài thực hành vận hành cơ sở y tế giả lập, nhóm A kết thúc phần việc và nhóm B tiếp tục trên cùng tập dữ liệu. Nếu nhóm A nhìn một phiên bản, nhóm B nhìn phiên bản khác, cùng một con số có thể bị hiểu là hai kết quả khác nhau. Nếu chỉ lưu tổng điểm mà không lưu các nhãn cấu thành, hai bộ dữ liệu khác nhau lại có thể bị hiểu nhầm là một.

Bài học tập trung vào câu hỏi: **Làm sao chứng minh hai vai trò đã xem và xác nhận cùng một trạng thái đầu ca mô phỏng?**

Kết quả cần có là một bản ghi mở ca tham chiếu tới ảnh chụp dữ liệu bất biến, chỉ rõ ai đã xem, phiên bản nào được xem, có sai khác nào chưa xử lý và trạng thái cuối cùng của ca. Đây là thiết kế cho một mô hình học tập; các quy tắc trong bài không được suy rộng thành quy trình sử dụng tại cơ sở y tế thật.

## 2. Giữ đúng ranh giới đối tượng trong bối cảnh y tế

Các nhãn trong bài thuộc một bộ dữ liệu lớp học gắn với những lượt khám giả lập. Việc gắn tham chiếu chỉ giúp truy vết ví dụ, không làm các đối tượng trở thành một.

| Đối tượng | Ý nghĩa trong mô hình lớp học | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh giả lập | Định danh một nhân vật học tập, không có dữ liệu người thật | Lịch hẹn hoặc ca mô phỏng |
| Lịch hẹn giả lập | Một dự kiến tiếp nhận đã được tạo trong bài tập | Một lượt khám đã phát sinh |
| Lượt khám giả lập | Ngữ cảnh hoạt động được dùng làm khóa liên kết | Chỉ định, kết quả hoặc nhãn điểm |
| Chỉ định dịch vụ giả lập | Đối tượng riêng được tham chiếu từ lượt khám | Bản ghi kết quả |
| Kết quả giả lập | Một đối tượng có định danh và phiên bản riêng | Trạng thái ca hoặc tổng điểm |
| Ca mô phỏng | Khoảng trách nhiệm thao tác trong một phiên học, do đề bài định nghĩa | Lượt khám của một nhân vật |
| Nhãn số | Một thẻ dữ liệu có mã, phiên bản, số điểm và tham chiếu giả lập | Một chứng từ hoặc phương tiện giá trị thật |

Không dùng số lượng lịch hẹn để suy ra số nhãn, không dùng trạng thái kết quả để suy ra ca đã sẵn sàng. Mỗi điều kiện phải dựa trên đúng đối tượng của nó.

Nếu một bài tập khác sửa liên kết giữa hai hồ sơ giả lập, liên kết đó phải có lịch sử riêng. Không tự động gộp, đổi khóa hoặc viết lại tập nhãn đã chốt trong bài này.

## 3. Quy ước dữ liệu của lớp học

### 3.1. Điểm học tập

Đơn vị duy nhất là **điểm mô phỏng**:

- Điểm chỉ dùng để kiểm tra phép cộng và sự nhất quán của dữ liệu.
- Điểm không có tỷ giá, không quy đổi, không chuyển thành lợi ích hoặc giá trị thực.
- Trong bài này, mỗi nhãn có số điểm là số nguyên không âm.
- Không có quy tắc làm tròn, phí, tỷ lệ hay phân bổ giữa các bên.
- Nhãn có trạng thái không đủ điều kiện không được tự ý đưa vào tổng.

Nếu người học cần một trường khác với quy ước trên, phải ghi thành yêu cầu cho một bài tập riêng; không âm thầm thay cách tính trong khi đối chiếu.

### 3.2. Nhãn số có phiên bản

Một nhãn mẫu gồm:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| Mã nhãn | `TAG-04` | Định danh ổn định của nhãn trong bộ bài tập |
| Phiên bản | `v4` | Một phiên bản cụ thể, không ghi đè phiên bản cũ |
| Điểm mô phỏng | `20` | Đại lượng học tập để cộng trong ảnh chụp đã chọn |
| Mã lượt khám giả lập | `LK-MP-104` | Liên kết ngữ cảnh, không chứa danh tính thật |
| Trạng thái nhãn | `HOP_LE` | Đủ điều kiện trong bộ quy tắc lớp học |
| Phiên bản tiền nhiệm | `TAG-04@v3` | Nguồn truy vết khi nhãn được điều chỉnh |
| Mã lý do phiên bản | `SUA_DU_LIEU_MAU` | Giải thích thay đổi ở cấp dữ liệu học tập |

Hai dòng `TAG-04@v3` và `TAG-04@v4` là hai phiên bản của cùng một nhãn, không phải hai nhãn độc lập. Một ảnh chụp đầu ca chỉ chọn một phiên bản của mỗi mã nhãn.

### 3.3. Ảnh chụp và bản ghi mở ca

**Ảnh chụp dữ liệu** là danh sách bất biến các cặp `mã nhãn@phiên bản` thuộc phạm vi một bài tập tại một mốc chốt. Nó có:

- Mã bộ dữ liệu và mã ảnh chụp có phiên bản.
- Danh sách thành viên đầy đủ.
- Số lượng mã nhãn phân biệt.
- Tổng điểm mô phỏng được tính từ danh sách đó.
- Dấu định danh nội dung để nhận biết chính xác bộ dữ liệu đã xem.

Dấu định danh nội dung giúp kiểm tra hai bên có cùng dữ liệu; nó không tự chứng minh dữ liệu đúng về mặt nghiệp vụ. Người học vẫn phải kiểm tra phạm vi, thành viên và quy tắc chọn phiên bản.

**Bản ghi mở ca** lưu quyết định của hai vai trò đối với một ảnh chụp cụ thể. Bản ghi không sở hữu lại các nhãn và không được âm thầm thay nội dung ảnh chụp.

## 4. Các vai trò và giới hạn thao tác

| Vai trò lớp học | Có thể làm trong mô hình | Không thể làm trong mô hình |
|---|---|---|
| Người bàn giao mô phỏng | Đề xuất ảnh chụp, xem chi tiết, xác nhận đã xem đúng bộ dữ liệu | Xác nhận thay người nhận, sửa lịch sử đã chốt |
| Người nhận ca mô phỏng | Xem ảnh chụp, ghi nhận sai khác, xác nhận phần xem xét của mình | Tự thay bộ nhãn rồi giữ nguyên xác nhận cũ |
| Người điều phối lớp học | Đánh dấu cần làm lại, tạo nhánh sửa dữ liệu mẫu theo quy tắc bài tập | Xóa dấu vết để làm cho kết quả trông như chưa từng sai |
| Người quan sát | Xem bản tổng hợp được cấp trong bài tập | Thay đổi dữ liệu hoặc xác nhận ca |

Hai vai trò xác nhận phải là hai tài khoản học tập khác nhau. Một người được đổi vai giữa các bài thực hành nhưng không được đóng cả hai vai xác nhận trên cùng một bản ghi mở ca.

Quyền được cấp theo bài tập và ca mô phỏng. Việc biết mã lượt khám giả lập không tự cấp quyền xem toàn bộ bộ dữ liệu. Giao diện chỉ cần hiển thị mã mô phỏng, không cần thông tin định danh của người thật.

Trong bài này, “xác nhận” chỉ có nghĩa là tài khoản học tập đã xem và chấp nhận tính nhất quán của bộ dữ liệu nêu trong bản ghi. Không gán cho thao tác đó các hệ quả ngoài phạm vi bài tập.

## 5. Mô hình trạng thái của ca

| Trạng thái | Ý nghĩa | Điều kiện đi tiếp |
|---|---|---|
| `CHUAN_BI` | Chưa có ảnh chụp được đề xuất | Có ảnh chụp hợp lệ và xác định đủ hai vai trò |
| `CHO_DOI_CHIEU` | Hai bên đang xem một ảnh chụp xác định | Hoàn tất kiểm tra thành viên, phiên bản và điểm |
| `TAM_DUNG_SAI_KHAC` | Có sai khác chưa được giải thích | Xử lý sai khác và trình lại đúng ảnh chụp cần xác nhận |
| `CHO_XAC_NHAN` | Kiểm tra dữ liệu đã khớp, đang chờ đủ xác nhận | Hai xác nhận độc lập cùng tham chiếu một nội dung |
| `DANG_HOAT_DONG_MO_PHONG` | Bài tập đã chấp nhận trạng thái đầu ca | Các thay đổi sau đó đi qua bản ghi sự kiện riêng |
| `HUY_BAN_NHAP` | Bản nháp không được tiếp tục | Không tái sử dụng xác nhận của bản nháp này |

Quy tắc quan trọng:

1. Không đi thẳng từ `CHUAN_BI` sang `DANG_HOAT_DONG_MO_PHONG`.
2. Tổng điểm khớp chưa đủ để rời trạng thái có sai khác.
3. Nếu thay ảnh chụp khi đang chờ xác nhận, tất cả xác nhận trên ảnh chụp cũ không còn dùng được cho đề xuất mới.
4. Bản ghi đã hoạt động không được sửa ngược thành “chưa từng có sai khác”.
5. Gửi lặp cùng một yêu cầu xác nhận không được tạo thêm bản ghi mở ca hoặc nhân đôi xác nhận.

Không đặt quy tắc “hết thời gian thì tự coi là đã đồng ý”. Trường hợp thiếu một xác nhận, mô hình giữ trạng thái chờ hoặc cho phép hủy bản nháp có lưu lý do.

```mermaid
flowchart TD
    A["CHUAN_BI: xác định ca và hai vai trò"] --> B["CHO_DOI_CHIEU: xem ảnh chụp đã chốt"]
    B --> C{"Phạm vi, thành viên và tổng đều khớp?"}
    C -->|Không| D["TAM_DUNG_SAI_KHAC: ghi vấn đề cụ thể"]
    D -->|Đã xử lý và trình xem lại| B
    C -->|Có| E["CHO_XAC_NHAN: xem cùng nội dung đề xuất"]
    E --> F{"Đủ hai xác nhận hợp lệ cùng đề xuất?"}
    F -->|Chưa đủ| E
    F -->|Đủ| G["DANG_HOAT_DONG_MO_PHONG: giữ bản đầu ca"]
    E -->|Đổi nội dung đề xuất| B
    B -->|Hủy bản nháp có lý do| H["HUY_BAN_NHAP: giữ lịch sử"]
    E -->|Hủy bản nháp có lý do| H
```

Sơ đồ chỉ mô tả trạng thái dữ liệu của bài học. Nhánh đổi đề xuất quay về đối chiếu và không mang theo xác nhận cũ; nhánh đang chờ không tự chuyển thành đã đồng ý.

## 6. Luồng đối chiếu trong lớp học

### Bước 1: Xác định phạm vi

Chọn đúng mã bài tập, mã ca, hai tài khoản theo vai trò và bộ dữ liệu đầu vào. Kiểm tra ca này chưa có một bản ghi mở ca đang hoạt động khác trong cùng bài tập.

Đầu ra là một đề xuất có khóa định danh rõ ràng, chẳng hạn `BD-MP-07@v1`. Không dùng tên hiển thị hoặc ghi chú tự do làm khóa liên kết.

### Bước 2: Chốt ảnh chụp đề xuất

Bộ dữ liệu mẫu tạo ảnh chụp `SNAP-MP-07@v12`. Ảnh chụp liệt kê chính xác các phiên bản được chọn.

Không diễn giải “phiên bản hiện hành” là “phiên bản mới nhất nhìn thấy khi người dùng mở màn hình”. Trong bài này, phiên bản được dùng là phiên bản nằm trong ảnh chụp đã chốt. Đây là cách để hai người xem ở hai thời điểm khác nhau vẫn có thể kiểm tra cùng một nội dung.

### Bước 3: Đối chiếu ở ba lớp

- **Phạm vi:** đúng bài tập, đúng ca, đúng ảnh chụp.
- **Thành viên:** đủ nhãn, không trùng mã, không lẫn phiên bản ngoài danh sách.
- **Đại lượng:** số nhãn phân biệt và tổng điểm tính lại khớp số tổng hợp.

Cần kiểm tra cả ba lớp. Một bộ gồm bốn nhãn khác có tổng 100 điểm không thể thay cho bộ bốn nhãn đã đề xuất chỉ vì tổng bằng nhau.

### Bước 4: Ghi nhận sai khác nếu có

Sai khác phải gắn với đối tượng cụ thể:

- Nhãn nào thừa hoặc thiếu.
- Phiên bản nào đang bị dùng sai.
- Giá trị quan sát là gì.
- Giá trị trong ảnh chụp là gì.
- Ai ghi nhận, tại phiên bản bản ghi nào.

Ghi “không khớp” mà không có khóa tham chiếu sẽ không đủ để người khác tái hiện vấn đề. Không sửa số tổng hợp bằng tay chỉ để làm biến mất cảnh báo.

### Bước 5: Xác nhận cùng nội dung

Mỗi tài khoản xác nhận một bộ gồm mã ca, mã bản ghi, mã ảnh chụp và dấu định danh nội dung. Mô hình chỉ cho chuyển sang hoạt động khi:

- Không còn sai khác chưa xử lý.
- Có đủ hai tài khoản khác nhau đúng vai trò.
- Hai xác nhận cùng tham chiếu chính xác ảnh chụp đang được đề xuất.
- Phiên bản bản ghi không thay đổi kể từ khi từng tài khoản xem xét.
- Không có bản ghi mở ca hoạt động cạnh tranh.

Nếu một điều kiện thất bại, giữ trạng thái phù hợp và chỉ ra điều kiện cần xem lại. Không dùng thông báo “thành công” khi chỉ một phần kiểm tra đã qua.

Ở đây, phiên bản cần hai bên xem là **phiên bản nội dung đề xuất**: phạm vi, ảnh chụp và phân vai. Sự kiện xác nhận được nối vào lịch sử riêng, không tự sửa nội dung ấy; chỉ cần một trong các thành phần nội dung thay đổi thì phải có phiên bản đề xuất mới và lượt xem xét mới.

### Bước 6: Giữ bằng chứng dữ liệu

Bản ghi đã chấp nhận giữ nguyên danh sách tham chiếu, kết quả kiểm tra và hai xác nhận. Sự kiện phát sinh muộn được ghi riêng, không ghép ngược vào ảnh chụp cũ.

Người học cần phân biệt câu hỏi “lúc mở ca mô phỏng đã xem gì?” với câu hỏi “bộ dữ liệu mẫu mới nhất là gì?”. Hai câu hỏi này có thể trả về hai phiên bản khác nhau và đều đúng theo phạm vi của chúng.

## 7. Sản phẩm mẫu: một tổng điểm, hai nguồn sai khác

### 7.1. Dữ kiện gốc

Bài tập `BT-MP-07` có ca `CA-MP-07`. Người bàn giao là tài khoản `HV-A`, người nhận là `HV-B`. Hai tài khoản chỉ thao tác trên dữ liệu hư cấu.

Ảnh chụp được đề xuất là `SNAP-MP-07@v12`:

| Thành viên ảnh chụp | Lượt khám giả lập | Trạng thái | Điểm mô phỏng |
|---|---|---|---:|
| `TAG-01@v3` | `LK-MP-101` | `HOP_LE` | 40 |
| `TAG-02@v1` | `LK-MP-102` | `HOP_LE` | 25 |
| `TAG-03@v2` | `LK-MP-103` | `HOP_LE` | 15 |
| `TAG-04@v4` | `LK-MP-104` | `HOP_LE` | 20 |

Số nhãn phân biệt là 4. Tổng điểm:

```text
40 + 25 + 15 + 20 = 100 điểm mô phỏng
```

Trong lịch sử còn có `TAG-04@v3` với 18 điểm. Phiên bản này không phải thành viên của ảnh chụp v12.

### 7.2. Sai khác thứ nhất: cộng cả phiên bản cũ

Màn hình của HV-B hiển thị năm dòng và tổng 118 điểm vì lấy thêm `TAG-04@v3`.

Không kết luận ảnh chụp phải có 118 điểm. Lỗi cần ghi là màn hình đã lấy sai tập thành viên: một mã nhãn xuất hiện với hai phiên bản. Danh sách bốn mã nhãn phân biệt cũng không đủ chứng minh đúng vì màn hình đang có năm dòng.

Bản ghi chuyển sang `TAM_DUNG_SAI_KHAC`. Trong mô hình lớp học, phần hiển thị phải được làm lại theo danh sách thành viên của v12. Sau đó hai bên xem lại:

- Bốn dòng, tương ứng bốn mã nhãn.
- Chỉ có `TAG-04@v4`, không có `TAG-04@v3`.
- Tổng 100 điểm.
- Cùng mã ảnh chụp và cùng dấu định danh nội dung.

Bằng chứng xử lý giữ nguyên mã lỗi và kết quả kiểm tra lại. Không xóa sự kiện sai chỉ vì màn hình đã đúng.

### 7.3. Sai khác thứ hai: dữ liệu mới xuất hiện trong lúc chờ

Sau khi chốt v12, bộ dữ liệu mẫu sinh `TAG-03@v3` với 17 điểm và một ảnh chụp mới `SNAP-MP-07@v13`. Giả sử ba nhãn còn lại không đổi:

```text
Tổng của v12: 40 + 25 + 15 + 20 = 100 điểm mô phỏng
Tổng của v13: 40 + 25 + 17 + 20 = 102 điểm mô phỏng
```

Quy ước riêng của bài tập này là **tiếp tục mở ca mô phỏng trên v12 đã chốt**. V13 được ghi nhận là thay đổi đến sau mốc chụp và để xem xét ở một sự kiện học tập tiếp theo. Không dùng một xác nhận trên v12 ghép với một xác nhận trên v13.

Nếu giảng viên đặt một đề bài khác yêu cầu dùng v13, đó là một đề xuất mới có phiên bản bản ghi mới và cần hai xác nhận mới. Không sửa nhãn 15 thành 17 bên trong v12.

### 7.4. Kết quả hợp lệ của tình huống

Sau khi xử lý lỗi hiển thị, HV-A và HV-B cùng xác nhận `SNAP-MP-07@v12` trên phiên bản đề xuất đang hiệu lực. Ca chuyển sang `DANG_HOAT_DONG_MO_PHONG` với:

- Bộ thành viên gồm đúng bốn cặp mã và phiên bản ở bảng gốc.
- Số đầu ca là 100 điểm mô phỏng.
- Lịch sử thể hiện lỗi chọn phiên bản và lần kiểm tra lại.
- Một tham chiếu riêng tới sự kiện có v13, không làm thay đổi ảnh chụp đầu ca.

Kết quả này chỉ chứng minh mô hình đã giữ được sự nhất quán của trạng thái đầu ca trong bài tập.

### 7.5. Bản đầu ra hoàn chỉnh để nghiệm thu trên lớp

Bảng sau cụ thể hóa bản ghi `BD-MP-07@v1` sau khi xử lý sai khác hiển thị và trước mọi thay đổi nội dung đề xuất. Việc sửa màn hình cho đúng v12 không thay thành viên của v12. `ND-MP-07-12` là mã nhận diện nội dung hư cấu được gán cho đúng danh sách mẫu, không phải một giá trị băm đã tính hay bằng chứng xác thực ngoài bài tập.

| Thành phần đầu ra | Giá trị phải đọc lại được |
|---|---|
| Phạm vi | Bài tập `BT-MP-07`, ca `CA-MP-07` |
| Nội dung đề xuất | `BD-MP-07@v1`, tham chiếu `SNAP-MP-07@v12`, mã nội dung `ND-MP-07-12` |
| Thành viên đã đối chiếu | `TAG-01@v3 = 40`; `TAG-02@v1 = 25`; `TAG-03@v2 = 15`; `TAG-04@v4 = 20` điểm mô phỏng |
| Kết quả kiểm tra | 4 dòng, 4 mã phân biệt, tổng 100 điểm; đúng phạm vi và đủ điều kiện nhãn |
| Sai khác đã xử lý | `SK-MP-07-01`: màn hình lấy thêm `TAG-04@v3 = 18`; sau khi làm lại, không còn dòng thừa; giữ cả ghi nhận lỗi và kết quả kiểm tra lại |
| Xác nhận bàn giao | `XN-MP-A`: `HV-A`, vai trò bàn giao, `BD-MP-07@v1`, `SNAP-MP-07@v12`, `ND-MP-07-12` |
| Xác nhận nhận ca | `XN-MP-B`: `HV-B`, vai trò nhận ca, cùng ba tham chiếu nội dung như `XN-MP-A` |
| Điều kiện còn lại | Hai tài khoản còn quyền trong bài tập; không còn sai khác mở; không có bản ghi hoạt động cạnh tranh |
| Trạng thái kết thúc | `DANG_HOAT_DONG_MO_PHONG`; đọc lại ảnh chụp vẫn thấy tổng 100 điểm |
| Thay đổi đến sau | Sự kiện `SK-MP-07-02` tham chiếu `SNAP-MP-07@v13`, tổng 102 điểm; không là thành viên hoặc xác nhận của bản đầu ca v12 |

Chuỗi kiểm chứng đầu-cuối là: đề xuất v12 → phát hiện màn hình 118 → tạm dừng và giữ sai khác → làm lại màn hình đúng bốn thành viên → ghi nhận v13 riêng → đối chiếu lại v12 → hai tài khoản xác nhận cùng nội dung → đọc lại bản đầu ca 100 điểm. Các bản ghi sự kiện là dấu vết học tập, không thay thế danh sách thành viên của ảnh chụp.

### 7.6. Vì sao chọn thiết kế này?

1. **Khóa tham chiếu gồm mã và phiên bản:** `TAG-04` riêng lẻ chưa cho biết dùng 18 hay 20 điểm. Tham chiếu `TAG-04@v4` giữ kết quả đọc lại ổn định; cách phân biệt đọc bản hiện tại và bản cụ thể có thể tra ở [HL7 FHIR R4 RESTful API](https://www.hl7.org/fhir/R4/http.html).
2. **Tách nội dung đề xuất khỏi sự kiện xem xét:** Thêm xác nhận thứ nhất không làm thay ảnh chụp mà tài khoản thứ hai cần xem. Đổi ảnh chụp hoặc phân vai mới là đổi nội dung và bắt đầu lượt xem xét mới; đây là quy tắc riêng của mô hình lớp học.
3. **Đối chiếu thành viên trước khi chấp nhận tổng:** Tổng 100 chỉ mô tả một thuộc tính. Kiểm tra đúng bốn tham chiếu ngăn một tập khác có cùng tổng được coi là cùng trạng thái đầu ca.
4. **Giữ nguồn gốc thay đổi thay vì xóa lỗi:** Tham chiếu tới phiên bản tiền nhiệm, sự kiện và tài khoản giúp giải thích kết quả sau sửa. Khái niệm nguồn gốc dữ liệu được mô tả trong [HL7 FHIR R4 Provenance](https://www.hl7.org/fhir/R4/provenance.html) và [W3C PROV-Overview](https://www.w3.org/TR/prov-overview/); tên nhãn và các điều kiện hai xác nhận ở đây không phải quy định từ các chuẩn đó.

## 8. Các quy tắc và tiêu chí kiểm chứng cần chốt

| Mã | Quy tắc của bài tập | Ví dụ kiểm chứng |
|---|---|---|
| QC-01 | Một ca chỉ có một bản ghi mở ca đang hoạt động | Hai đề xuất cạnh tranh không thể cùng trở thành bản ghi hoạt động |
| QC-02 | Mỗi ảnh chụp chọn tối đa một phiên bản cho một mã nhãn | Từ chối ảnh chụp chứa đồng thời `TAG-04@v3` và `TAG-04@v4` |
| QC-03 | Phạm vi và danh sách thành viên là điều kiện độc lập với tổng | Tổng bằng 100 nhưng thay một mã nhãn vẫn không đạt |
| QC-04 | Hai xác nhận phải cùng nội dung và khác tài khoản | HV-A xác nhận hai lần không thay cho HV-B |
| QC-05 | Thay đề xuất làm mất hiệu lực xác nhận cũ đối với đề xuất mới | Chuyển từ v12 sang v13 phải yêu cầu xem lại |
| QC-06 | Ảnh chụp đã chốt không bị viết lại | V13 xuất hiện nhưng đọc lại v12 vẫn thấy tổng 100 |
| QC-07 | Yêu cầu lặp không nhân đôi kết quả | Gửi lại cùng thao tác chỉ trả về xác nhận đã có |
| QC-08 | Mọi thay đổi có lý do và phiên bản tiền nhiệm | Người quan sát lần theo được vì sao xuất hiện bản ghi mới |

Một số tiêu chí theo cấu trúc điều kiện, hành động, kết quả:

- **Khi** đề xuất trỏ tới v12 và màn hình có thêm `TAG-04@v3`, **nếu** HV-B yêu cầu xác nhận, **thì** không chuyển ca sang hoạt động; hiển thị sai khác ở danh sách thành viên.
- **Khi** HV-A đã xác nhận v12, **nếu** đề xuất đổi sang v13, **thì** xác nhận cũ chỉ còn giá trị lịch sử cho đề xuất cũ.
- **Khi** hai vai trò cùng xác nhận v12 và các điều kiện đều đạt, **nếu** một yêu cầu xác nhận được gửi lặp, **thì** hệ thống không tạo thêm ca hoặc ảnh chụp.
- **Khi** người quan sát mở bản tổng hợp, **thì** họ chỉ xem được dữ liệu mô phỏng được cấp và không thấy nút xác nhận có hiệu lực.

## 9. Ngoại lệ và cách giữ tính nhất quán

### Không có nhãn nào

Một danh sách rỗng không giống một danh sách chưa tải được. Trong bài này, ảnh chụp rỗng hợp lệ có số nhãn bằng 0, tổng bằng 0 và dấu định danh nội dung của danh sách rỗng. Lỗi tải dữ liệu phải có trạng thái lỗi riêng, không biến thành tổng 0.

### Không đọc được một phiên bản được tham chiếu

Nếu ảnh chụp có `TAG-02@v1` nhưng màn hình không lấy được phiên bản đó, bản ghi vẫn chờ. Không tự dùng `TAG-02@v2` để lấp chỗ thiếu.

### Một tài khoản không còn quyền trong bài tập

Kiểm tra quyền tại lúc xác nhận. Nếu quyền của một vai trò đã hết, không chấp nhận thao tác mới từ vai trò đó. Việc phân vai lại phải được ghi nhận trong đề xuất mới; không đổi tên người trên xác nhận lịch sử.

### Hai người cùng sửa bản nháp

Mỗi lần cập nhật phải dựa trên phiên bản bản nháp mà người đó đã xem. Nếu bản nháp đã đổi, người sửa sau cần đọc lại. Không dùng quy tắc “ghi sau thắng” đối với ảnh chụp được đề xuất và các xác nhận.

### Cần sửa sau khi ca mô phỏng đã hoạt động

Giữ bản ghi đầu ca để trả lời câu hỏi lịch sử. Tạo sự kiện điều chỉnh dữ liệu học tập có tham chiếu bản ghi cũ, lý do và phiên bản mới. Không đặt lại thời điểm hoặc xóa chuỗi phiên bản để che đi thay đổi.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong bài tập | Cách sửa thiết kế |
|---|---|---|
| Chỉ lưu tổng điểm | Không phân biệt hai bộ nhãn có cùng tổng | Lưu ảnh chụp cùng toàn bộ tham chiếu thành viên |
| Dùng phiên bản mới nhất tại lúc mở màn hình | Hai vai trò có thể nhìn dữ liệu khác nhau | Gắn màn hình với ảnh chụp cụ thể |
| Dùng một ô “đã bàn giao” | Không biết ai xem phiên bản nào | Tách xác nhận theo vai trò, tài khoản và nội dung |
| Cho sửa trực tiếp ảnh chụp đã chốt | Mất khả năng đọc lại trạng thái đầu ca | Thêm phiên bản hoặc sự kiện, giữ bản cũ |
| Coi lỗi tải là tập rỗng | Có thể chấp nhận sai tổng 0 | Tách trạng thái lỗi, đang tải và rỗng hợp lệ |
| Chỉ kiểm tra số dòng | Có thể bỏ sót việc thay mã hoặc phiên bản | Kiểm tra tập thành viên, tính duy nhất và tổng |
| Dùng dữ liệu người thật để bài tập “giống thực tế” | Vượt nhu cầu của bài học | Chỉ dùng định danh và nội dung hư cấu |

## Bài thực hành

Các bài dưới đây độc lập; không cộng điểm hoặc dùng xác nhận từ ca khác. Chỉ thiết kế bản ghi trên giấy hoặc mô hình dữ liệu lớp học.

### Bài 1. Lập trạng thái đầu ca không có sai khác

Đề xuất `BD-MP-09@v1` cho `BT-MP-09/CA-MP-09` trỏ đến `SNAP-MP-09@v1`, gồm `K-A@v1 = 7`, `K-B@v2 = 0`, `K-C@v1 = 13` điểm mô phỏng. Ba nhãn đều `HOP_LE`; tài khoản `HV-C` bàn giao và `HV-D` nhận ca đều còn quyền, cùng xem đúng ảnh chụp. Không có sai khác hoặc bản ghi hoạt động cạnh tranh.

**Đầu ra:** Ghi số dòng, số mã phân biệt và tổng; nêu các tham chiếu mỗi xác nhận cần có; mô tả trạng thái sau xác nhận thứ nhất và sau xác nhận thứ hai. Giải thích nhãn 0 điểm có được bỏ khỏi danh sách hay không.

### Bài 2. Tổng bằng nhau nhưng thành viên sai

Dùng một ca mới `CA-MP-08`, không cộng dữ liệu của ca 07 vào ca này.

Ảnh chụp `SNAP-MP-08@v2` gồm `T-A@v1 = 12`, `T-B@v3 = 8` và `T-C@v1 = 10` điểm mô phỏng. Tổng chuẩn là 30 điểm. Màn hình người nhận hiển thị `T-A@v1 = 12`, `T-B@v2 = 6`, `T-C@v1 = 10` và `T-D@v1 = 2`, cũng tổng 30 điểm. T-D không thuộc ảnh chụp v2.

Hãy thực hiện trên giấy hoặc mô hình dữ liệu lớp học:

1. Liệt kê các sai khác về thành viên và phiên bản.
2. Nêu vì sao tổng 30 không đủ để xác nhận.
3. Chọn trạng thái ca phù hợp khi sai khác chưa xử lý.
4. Viết điều kiện để hai tài khoản có thể xác nhận lại.
5. Đề xuất dấu vết cần giữ sau khi màn hình đã hiển thị đúng.

### Bài 3. Phân biệt ảnh chụp rỗng và chưa đọc được

Trong `BT-MP-10/CA-MP-10`, nguồn dữ liệu trả thành công `SNAP-MP-10@v1` có danh sách rỗng đã chốt, mã nội dung của danh sách rỗng và số mã phân biệt 0. Một bài khác `BT-MP-11/CA-MP-11` tham chiếu `SNAP-MP-11@v2`, nhưng nguồn dữ liệu trả lỗi tải, chưa trả danh sách thành viên. Hai bài không liên quan nhau.

**Đầu ra:** Lập bảng quyết định cho hai ca gồm: có thể kết luận tổng hay chưa, có đủ điều kiện dữ liệu để trình xác nhận hay không, thông báo cho người học và bằng chứng còn thiếu. Không suy ra quyền hoặc đủ hai xác nhận chỉ từ kết quả tải dữ liệu.

### Bài 4. Đổi đề xuất khi đã có một xác nhận

Trong `BT-MP-12/CA-MP-12`, `BD-MP-12@v1` trỏ đến `SNAP-MP-12@v1`, gồm `M-A@v1 = 9`, `M-B@v1 = 11` điểm. Tài khoản `HV-E` bàn giao đã xác nhận đề xuất v1. Đề bài yêu cầu thay bằng `BD-MP-12@v2` trỏ đến `SNAP-MP-12@v2`, gồm `M-A@v1 = 9`, `M-B@v2 = 12`; các nhãn đều `HOP_LE`. `HV-F` nhận ca gửi thao tác trên v1 từ màn hình cũ; sau đó hai tài khoản còn quyền cùng đọc v2, đối chiếu khớp và gửi xác nhận mới. Không có bản ghi hoạt động cạnh tranh. Một yêu cầu xác nhận mới của `HV-F` được gửi lặp với cùng mã yêu cầu và cùng nội dung.

**Đầu ra:** Lập chuỗi quyết định cho thao tác cũ, hai xác nhận mới và yêu cầu lặp; ghi hai tổng độc lập; mô tả dấu vết giữ lại và viết ba tiêu chí Given–When–Then cho đổi đề xuất, xác nhận đủ và gửi lặp. Không chuyển xác nhận của `HV-E` trên v1 sang v2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 3 dòng, 3 mã phân biệt, tổng `7 + 0 + 13 = 20` điểm. Mỗi xác nhận gắn bài tập, ca, nội dung `BD-MP-09@v1`, `SNAP-MP-09@v1`, mã nhận diện nội dung, tài khoản và vai trò. Sau xác nhận hợp lệ thứ nhất vẫn `CHO_XAC_NHAN`; sau xác nhận hợp lệ của vai còn lại mới `DANG_HOAT_DONG_MO_PHONG`. Không bỏ `K-B@v2`: giá trị 0 không làm nhãn biến mất khỏi tập thành viên đã chốt, nên bỏ nó vẫn là sai khác dữ liệu.

**Bài 2.** Màn hình thiếu đúng tham chiếu `T-B@v3`, dùng sai `T-B@v2` và thừa `T-D@v1`. Có bốn dòng thay vì ba, dù tổng cùng bằng 30 vì chênh lệch `8 - 6 = 2` bị che bởi nhãn thừa 2 điểm. Ca giữ `TAM_DUNG_SAI_KHAC`; chỉ trình xem xét lại sau khi hiển thị đúng ba thành viên của v2, tổng 30, cùng nội dung đề xuất, quyền hợp lệ và không còn sai khác mở. Hai tài khoản khác nhau phải xác nhận nội dung hiện hành; giữ lỗi, giá trị quan sát, tập đúng và kết quả kiểm tra lại để tái hiện được vấn đề.

**Bài 3.**

| Ca | Kết luận dữ liệu | Trình xác nhận | Thông báo và bằng chứng |
|---|---|---|---|
| `CA-MP-10` | Danh sách rỗng hợp lệ, tổng 0 | Có thể chuyển sang bước kiểm tra điều kiện xác nhận, không tự coi đã được xác nhận | Hiển thị “Ảnh chụp rỗng hợp lệ”; giữ tham chiếu v1, kết quả tải và mã nội dung; vẫn cần quyền, phân vai và hai xác nhận |
| `CA-MP-11` | Chưa biết thành viên và tổng | Chưa đủ điều kiện dữ liệu; giữ ở bước đối chiếu | Hiển thị “Chưa tải được ảnh chụp”; giữ lỗi và đúng tham chiếu v2 cần đọc lại, không hiển thị tổng 0 như kết quả đã biết |

Hai kết quả khác nhau vì tập rỗng là một dữ kiện đã xác minh, còn lỗi tải là thiếu dữ kiện, không phải một tập có giá trị bằng 0.

**Bài 4.** Tổng v1 là `9 + 11 = 20`, tổng v2 là `9 + 12 = 21` điểm, không cộng hai tổng. Thao tác của `HV-F` trên v1 không áp dụng cho đề xuất đang là v2; trả thông báo cần xem lại. Xác nhận cũ của `HV-E` được giữ cho v1 nhưng không đếm vào v2. Sau khi cả hai xem, đối chiếu và xác nhận v2 hợp lệ, ca mới hoạt động với 21 điểm. Yêu cầu lặp cùng mã và nội dung trả lại kết quả xác nhận đã có, không tạo xác nhận thứ ba hoặc bản ghi ca mới. Lịch sử giữ v1, xác nhận cũ, lý do chuyển v2, thao tác cũ bị từ chối và hai xác nhận mới.

- **Given** v1 đã có xác nhận của `HV-E`, **When** đổi nội dung đề xuất sang v2, **Then** quay lại đối chiếu v2 và không tính xác nhận của v1 cho v2, vì nội dung được xem đã khác.
- **Given** v2 đối chiếu đạt và chưa có ca hoạt động cạnh tranh, **When** hai tài khoản khác nhau đúng vai và còn quyền xác nhận cùng nội dung v2, **Then** chuyển ca sang `DANG_HOAT_DONG_MO_PHONG` với 21 điểm, vì đủ mọi điều kiện của đề xuất hiện hành.
- **Given** yêu cầu xác nhận của `HV-F` trên v2 đã thành công, **When** nhận lại cùng mã yêu cầu và nội dung, **Then** trả kết quả cũ và giữ nguyên số xác nhận, vì gửi lại không là một quyết định mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã nhãn ổn định chưa đủ để xác định giá trị trong ảnh chụp?
2. Hai bên có cùng tổng, cùng số dòng nhưng khác một mã nhãn thì đã xem cùng dữ liệu chưa? Vì sao?
3. Dấu định danh nội dung có thay thế được việc kiểm tra nhãn đủ điều kiện và đúng phạm vi không?
4. Vì sao lịch hẹn giả lập và ca mô phỏng phải có định danh riêng dù cùng xuất hiện trong một bài tập?
5. Nếu dữ liệu mẫu có phiên bản mới sau khi chốt ảnh chụp, bản đầu ca cũ có nhất thiết sai không?
6. Một tài khoản gửi hai lần và hai tài khoản xác nhận cùng nội dung khác nhau ở điểm nào?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Mã nhãn xác định đối tượng, còn phiên bản xác định trạng thái cụ thể của đối tượng. `TAG-04@v3` có 18 điểm và `TAG-04@v4` có 20 điểm nên chỉ ghi `TAG-04` không đủ để đọc lại chính xác.
2. Chưa. Số dòng và tổng là các đại lượng tổng hợp, không chứng minh hai tập tham chiếu bằng nhau; khác mã nghĩa là khác thành viên dù các đại lượng trùng nhau.
3. Không. Nó hỗ trợ nhận diện nội dung đang so sánh; một tập sai phạm vi vẫn có thể được nhận diện nhất quán, nên phải kiểm tra điều kiện nghiệp vụ riêng.
4. Lịch hẹn mô tả dự kiến tiếp nhận của nhân vật học tập, còn ca mô phỏng là phạm vi thao tác của nhóm trong phiên học. Dùng chung khóa sẽ làm lẫn điều kiện sẵn sàng và liên kết giữa các đối tượng.
5. Không nhất thiết. Nếu đề bài tiếp tục dùng ảnh chụp đã chốt như v12, bản đầu ca vẫn đúng đối với mốc ấy; phiên bản đến sau được ghi riêng. Nếu thay đề xuất thì phải xem xét lại chứ không sửa ảnh chụp cũ.
6. Gửi lặp bởi một tài khoản chỉ là lại cùng một xác nhận. Hai tài khoản khác nhau đúng vai, cùng nội dung đề xuất và còn quyền mới đáp ứng điều kiện hai vai độc lập của mô hình; số lần nhấn không thay cho số người xác nhận.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi dữ liệu đều hư cấu; điểm không có tỷ giá, không quy đổi hoặc dùng ngoài bài tập.
- [ ] Mã ca, mã bài tập, ảnh chụp và bản ghi đề xuất tách biệt; không dùng khóa lượt khám thay cho khóa ca.
- [ ] Mỗi thành viên ảnh chụp ghi đủ mã và phiên bản; không chứa hai phiên bản của cùng mã nhãn.
- [ ] Đọc lại đúng tập thành viên, số dòng, số mã phân biệt và tổng; có kiểm thử tổng trùng nhưng tập sai.
- [ ] Nhãn 0 điểm vẫn được đối chiếu nếu thuộc ảnh chụp; ảnh chụp rỗng hợp lệ khác lỗi tải dữ liệu.
- [ ] Hai tài khoản đúng vai còn quyền cùng xác nhận đúng phiên bản nội dung và ảnh chụp; không đếm thao tác gửi lặp.
- [ ] Đổi ảnh chụp hoặc phân vai tạo đề xuất mới và không mang xác nhận cũ sang đề xuất mới.
- [ ] Sai khác chưa xử lý hoặc thiếu một xác nhận không thể dẫn tới trạng thái hoạt động mô phỏng.
- [ ] Hai đề xuất cạnh tranh không thể cùng hoạt động cho một ca trong một bài tập.
- [ ] Sửa dữ liệu và thay đổi đến sau có tham chiếu lịch sử; bản đầu ca đã chốt vẫn đọc lại được.
- [ ] Bốn bài tập và sáu câu tự kiểm tra có đáp án tương ứng được ẩn; sơ đồ có cả nhánh sai khác và hủy bản nháp.
- [ ] Nội dung chỉ là trạng thái ca, nhãn số và điểm lớp học; không được chuyển thành hướng dẫn hoạt động thực tế ngoài phạm vi này.

## 10. Kết luận

Trọng tâm của mở ca trong mô hình này là định nghĩa được **một trạng thái đầu vào có thể đọc lại và được hai vai trò xác nhận trên cùng nội dung**. Tổng điểm chỉ là một phép kiểm tra trong số đó.

Một thiết kế rõ ràng phải trả lời được: đây là ca nào, ảnh chụp nào, gồm những nhãn và phiên bản nào, ai đã xác nhận, sai khác được xử lý ra sao và thay đổi đến sau được ghi ở đâu. Toàn bộ kết luận chỉ áp dụng cho trạng thái ca, nhãn số và điểm không quy đổi trong bài tập lớp học.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu định danh phiên bản và nguồn gốc dữ liệu. Bộ nhãn, điểm, tên trạng thái và điều kiện xác nhận của bài là quy ước lớp học, không phải một mô hình FHIR hoàn chỉnh hay quy trình vận hành thực tế.

1. [HL7 FHIR R4 — RESTful API](https://www.hl7.org/fhir/R4/http.html): Tra mục Resource Metadata and Versioning, vread và history để phân biệt định danh tài nguyên, trạng thái hiện tại và một phiên bản cụ thể.
2. [HL7 FHIR R4 — Provenance](https://www.hl7.org/fhir/R4/provenance.html): Tra Scope and Usage, Boundaries and Relationships để mô tả hoạt động tạo hoặc sửa một phiên bản và các đối tượng, tác nhân liên quan.
3. [W3C — PROV-Overview](https://www.w3.org/TR/prov-overview/): Bản tổng quan không mang tính quy phạm, giúp chọn tài liệu PROV để tra quan hệ giữa dữ liệu, hoạt động, tác nhân và nguồn gốc thay đổi.
