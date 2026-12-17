# Đối chứng trước và sau khi gộp hoặc tách hồ sơ người bệnh

> **Trọng tâm bài học:** Đối chứng các bản chụp trước/sau gộp hoặc tách bằng tập mã, quan hệ, chuỗi phiên bản và phạm vi được xem, thay vì chỉ so tổng số. **Nguyên tắc cốt lõi:** Chỉ xác nhận chênh lệch có phù hợp phê duyệt giả lập đã cung cấp hay không; người đối chứng không tự quyết định gộp/tách, không sửa bằng chứng và không suy rộng kết luận ngoài bộ đề.

## Mục tiêu học tập

- Phân biệt thay đổi mã tham chiếu hồ sơ với thay đổi bản thân lịch hẹn, lượt khám, chỉ định hoặc kết quả.
- Lập bảng so sánh trước/sau dựa trên phạm vi đã được duyệt trong đề bài.
- Phát hiện mất đối tượng, sai nhánh liên kết, mất phiên bản và bằng chứng nằm ngoài quyền xem.
- Viết kết luận có giới hạn: khớp dữ kiện được phép kiểm tra, có ngoại lệ, hoặc chưa đủ bằng chứng.
- Kiểm chứng riêng phép đếm tám đối tượng/chín phiên bản và lập tiêu chí nghiệm thu cho thay đổi tham chiếu trong bộ bảng.

## 1. Phạm vi của bài học

Trong vận hành cơ sở y tế, một biên bản nói “đã gộp hồ sơ” chưa chứng minh rằng lịch hẹn, lượt khám, chỉ định và kết quả vẫn được liên kết đúng. Khi một hồ sơ được tách theo quyết định đã duyệt, tổng số đối tượng có thể không đổi nhưng một kết quả vẫn có thể bị đặt vào nhánh không đúng với bảng phân bổ. Vì vậy, đối chứng cần xem cả tập đối tượng, quan hệ giữa chúng, lịch sử phiên bản và giới hạn người được xem bằng chứng.

Bài này chỉ thực hành **so sánh hai bộ bảng chụp trạng thái trước và sau do giảng viên cung cấp**. Các bản được đóng thành bộ đề cố định, có mã phân biệt; người học chỉ đọc và ghi phiếu đối chứng riêng, không thay đổi các bản chụp. Tất cả mã đều là mã hư cấu, không chứa thông tin định danh và không dùng để tìm kiếm hay truy cập bất kỳ hồ sơ thật nào. “Ảnh chụp trạng thái” ở đây là bảng dữ kiện đã chuẩn bị cho lớp học, không phải hướng dẫn lấy dữ liệu từ hệ thống.

Việc gộp hoặc tách trong tình huống chỉ xuất hiện dưới dạng **quyết định giả lập đã được người có thẩm quyền giả lập phê duyệt thủ công**. Người học không xác định hai hồ sơ có cùng một người thật hay không, không tự phê duyệt, không thay đổi hồ sơ và không vận hành công cụ quản trị. Bài không sử dụng nội dung kết quả chuyên môn và không suy luận quyết định chăm sóc.

## 2. Phân biệt đối tượng cần đối chứng

| Đối tượng | Vai trò trong bảng học tập | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Mã tham chiếu để nhóm các đối tượng trong tình huống | Một lịch hẹn hoặc toàn bộ bằng chứng xác định danh tính |
| Lịch hẹn | Một đối tượng ghi nhận nhu cầu được sắp lịch | Lượt khám đã phát sinh |
| Lượt khám | Một đối tượng thể hiện lượt tiếp nhận trong tình huống | Hồ sơ người bệnh hoặc chỉ định |
| Chỉ định dịch vụ | Một đối tượng dịch vụ gắn với lượt khám | Kết quả của dịch vụ |
| Kết quả | Một đối tượng có quan hệ với chỉ định, có thể có nhiều phiên bản | Chính chỉ định hoặc quyết định chăm sóc |

Trong bài này, các mã `R-A`, `R-B`, `R-U`, `R-C`, `R-D` chỉ là **tham chiếu mờ** của hồ sơ giả lập. Các mã bắt đầu bằng `L`, `E`, `O`, `K` lần lượt đại diện cho lịch hẹn, lượt khám, chỉ định và kết quả. Ký hiệu chỉ giúp đọc đề, không phải quy tắc đặt mã của một cơ sở y tế.

Hai điểm cần giữ riêng:

1. **Một đối tượng có nhiều phiên bản vẫn là một đối tượng.** `K-1/v1` và `K-1/v2` là hai phiên bản của `K-1`, không phải hai kết quả độc lập.
2. **Gộp tham chiếu không đồng nghĩa gộp mọi đối tượng con.** Hai lịch hẹn vẫn có thể là hai đối tượng riêng sau khi cùng được nhóm dưới một tham chiếu. Nghi vấn đặt trùng lịch phải được xem xét trong một quyết định riêng; không tự xóa lịch chỉ vì đã gộp tham chiếu hồ sơ.

## 3. Xác định đúng câu hỏi trước khi so sánh

### 3.1. Câu hỏi của đối chứng

Câu hỏi cần trả lời là:

> Trong phạm vi bảng học tập được phép xem, chênh lệch giữa bản trước và bản sau có đúng với quyết định giả lập đã duyệt hay không, và những quan hệ không được phép thay đổi có được giữ nguyên không?

Đây không phải câu hỏi “việc gộp/tách có đúng với danh tính thật không?”. Phê duyệt trong đề là đầu vào để đối chiếu, không phải điều người học phải tự xác minh bằng thông tin người bệnh.

### 3.2. Đủ bộ đầu vào

Một bộ đề đối chứng cần có:

| Thành phần | Nội dung tối thiểu trong lớp học |
|---|---|
| Phiếu phê duyệt giả lập | Mã phiếu; vai trò phê duyệt; trạng thái đã duyệt thủ công; phạm vi mã đối tượng; thay đổi được phép |
| Bản trước | Mã bản chụp; tập đối tượng; quan hệ; phiên bản; dấu nguồn trong tình huống |
| Bản sau | Cùng cách biểu diễn và cùng phạm vi so sánh với bản trước |
| Quy tắc đối chiếu | Các trường được đổi và các trường phải giữ |
| Phạm vi được xem | Nhóm nào được xem bảng nào, ở mức chi tiết nào |
| Phiếu kết luận | Chênh lệch quan sát được; căn cứ trong bộ đề; ngoại lệ hoặc giới hạn |

Nếu phiếu phê duyệt chưa chỉ rõ cách phân bổ một đối tượng khi tách, người học đánh dấu **chưa đủ bằng chứng** cho phần đó. Không lấy “đa số đối tượng đi về nhánh nào” làm căn cứ tự phân bổ phần còn lại.

### 3.3. Chỉ so sánh các bản cùng phạm vi

Nếu bản trước có tám đối tượng nhưng bản sau chỉ có bốn vì được phát cho nhóm có quyền xem hẹp hơn, chưa thể kết luận bốn đối tượng đã bị mất. Trước tiên phải biết hai bản có cùng phạm vi hay không.

Tương tự, nếu giữa hai bản có một thay đổi độc lập như hủy lịch hoặc điều chỉnh phiên bản kết quả nhưng không có trong quyết định được phát, không gộp thay đổi đó vào kết luận “do gộp/tách”. Ghi riêng phần chưa được giải thích và chuyển câu hỏi cho giảng viên. Người học không tự bổ sung giả định để làm cho bảng khớp.

## 4. Các bất biến và thay đổi được phép

“Bất biến” trong bài là dữ kiện mà quyết định giả lập yêu cầu giữ nguyên giữa hai bản chụp. Đây là tiêu chí của bộ đề, không phải khẳng định mọi quy trình thực tế đều có cùng cách biểu diễn.

| Nhóm kiểm tra | Điều cần kiểm tra trong tình huống |
|---|---|
| Tập đối tượng | Đúng các mã đã nằm trong phạm vi; không mất, không thêm và không lặp một đối tượng thành hai |
| Tham chiếu hồ sơ | Chỉ thay theo ánh xạ đã duyệt |
| Quan hệ nghiệp vụ | Lịch hẹn → lượt khám → chỉ định → kết quả không tự đổi nhánh |
| Phiên bản | Mỗi kết quả giữ đúng tập phiên bản và thứ tự phiên bản đã cho |
| Phiên bản hiện hành | Giữ đúng phiên bản được đánh dấu hiện hành trong bộ đề, trừ khi có quyết định riêng được cung cấp |
| Dấu nguồn | Vẫn phân biệt được đối tượng đến từ nhóm ban đầu nào trong tình huống |
| Giới hạn truy cập | Việc đổi tham chiếu không tự mở rộng nhóm được xem |
| Căn cứ | Mỗi chênh lệch được nối với đúng mã phê duyệt và đúng cặp bản chụp |

Đếm tổng chỉ là bước sàng lọc. Tổng tám đối tượng trước và sau vẫn có thể che một sai lệch: mất `K-1`, xuất hiện thêm một bản lặp của `K-2`. Do đó cần đối chiếu **tập mã**, rồi mới đối chiếu quan hệ và phiên bản.

## 5. Trình tự đối chứng trên giấy

```mermaid
flowchart TD
    A["Nhận bộ đề và phạm vi được xem"] --> B{"Đủ phê duyệt và hai bản cùng phạm vi?"}
    B -- Không --> C["Ghi chưa đủ bằng chứng"]
    B -- Có --> D["So tập mã và thay đổi tham chiếu"]
    D --> E["So quan hệ, phiên bản và dấu nguồn"]
    E --> F["So giới hạn được xem của từng nhóm"]
    F --> G{"Có chênh lệch ngoài quyết định?"}
    G -- Có --> H["Ghi ngoại lệ với mã đối tượng mờ"]
    G -- Không --> I["Kết luận khớp trong phạm vi đã kiểm tra"]
```

Các bước đều là đọc bảng và ghi nhận vào phiếu học tập. Không có bước thay đổi hồ sơ thật, truy cập thêm nguồn hoặc tự sửa bản sau để đạt kết quả mong muốn.

Một hàng đối chứng nên ghi được:

- Mã tiêu chí và mã đối tượng mờ.
- Dữ kiện trước, dữ kiện sau.
- Dữ kiện được mong đợi theo phiếu phê duyệt.
- Kết quả: khớp, có ngoại lệ, hoặc chưa đủ bằng chứng.
- Mã bản chụp và phần bằng chứng được phép xem.

Tránh kết luận chung “mọi thứ ổn” khi mới đối chiếu được số lượng.

## 6. Tình huống A: đối chứng trước và sau gộp giả lập

### 6.1. Phiếu phê duyệt được cung cấp

Phiếu `P-M` là chứng từ hư cấu do giảng viên tạo:

- Vai trò phê duyệt giả lập đã duyệt thủ công việc dùng `R-U` làm tham chiếu nhóm sau gộp.
- Nguồn trong bộ đề: `R-A` và `R-B`.
- Phạm vi gồm đúng tám đối tượng: `L-1`, `L-2`, `E-1`, `E-2`, `O-1`, `O-2`, `K-1`, `K-2`.
- Thay đổi được phép: tham chiếu nhóm hiện tại của tám đối tượng chuyển sang `R-U`.
- Không đổi mã đối tượng, quan hệ, dấu nguồn, tập phiên bản hoặc giới hạn được xem.
- `R-A` và `R-B` vẫn được giữ làm dấu nguồn trong bộ bảng học tập. Việc này không tạo thêm hai đối tượng nghiệp vụ và không khẳng định cách lưu trữ của hệ thống thật.

Không có dữ kiện nào trong đề cho phép người học suy ra thông tin cá nhân đứng sau các tham chiếu.

### 6.2. Bản trước `M-TRUOC`

| Mã | Loại | Tham chiếu nhóm | Quan hệ trong bộ đề | Phiên bản | Dấu nguồn |
|---|---|---|---|---|---|
| `L-1` | Lịch hẹn | `R-A` | Nhãn khung lịch `S-0` | `v1` | `R-A` |
| `L-2` | Lịch hẹn | `R-B` | Nhãn khung lịch `S-0` | `v1` | `R-B` |
| `E-1` | Lượt khám | `R-A` | Gắn với `L-1` | `v1` | `R-A` |
| `E-2` | Lượt khám | `R-B` | Gắn với `L-2` | `v1` | `R-B` |
| `O-1` | Chỉ định | `R-A` | Thuộc `E-1` | `v1` | `R-A` |
| `O-2` | Chỉ định | `R-B` | Thuộc `E-2` | `v1` | `R-B` |
| `K-1` | Kết quả | `R-A` | Thuộc `O-1` | `v1 → v2`; `v2` hiện hành | `R-A` |
| `K-2` | Kết quả | `R-B` | Thuộc `O-2` | `v1` hiện hành | `R-B` |

Dấu `v1 → v2` chỉ cho biết chuỗi phiên bản trong tình huống. Đề không cung cấp giá trị hay nội dung chuyên môn của bất kỳ kết quả nào.

Tổng có **tám đối tượng nghiệp vụ và chín phiên bản**: sáu đối tượng không phải kết quả có mỗi đối tượng một phiên bản, `K-1` có hai phiên bản, `K-2` có một phiên bản. Hai tham chiếu nhóm `R-A`, `R-B` không nằm trong phép đếm tám đối tượng này.

`S-0` là nhãn lớp học, không phải thời gian hẹn thật. Hai lịch cùng nhãn làm phát sinh câu hỏi về khả năng đặt trùng, nhưng **không đủ để kết luận trùng hoặc để loại một lịch**. Phiếu `P-M` không cho phép thay đổi lịch hẹn.

### 6.3. Bản sau `M-SAU`

| Mã | Tham chiếu nhóm sau | Quan hệ trong bộ đề | Phiên bản | Dấu nguồn |
|---|---|---|---|---|
| `L-1` | `R-U` | Nhãn khung lịch `S-0` | `v1` | `R-A` |
| `L-2` | `R-U` | Nhãn khung lịch `S-0` | `v1` | `R-B` |
| `E-1` | `R-U` | Gắn với `L-1` | `v1` | `R-A` |
| `E-2` | `R-U` | Gắn với `L-2` | `v1` | `R-B` |
| `O-1` | `R-U` | Thuộc `E-1` | `v1` | `R-A` |
| `O-2` | `R-U` | Thuộc `E-2` | `v1` | `R-B` |
| `K-1` | `R-U` | Thuộc `O-1` | `v1 → v2`; `v2` hiện hành | `R-A` |
| `K-2` | `R-U` | Thuộc `O-2` | `v1` hiện hành | `R-B` |

### 6.4. Kết quả đối chứng

| Tiêu chí | Quan sát từ hai bản | Kết luận |
|---|---|---|
| Tập mã | Giữ đúng tám mã trong phạm vi `P-M` | Khớp |
| Ánh xạ tham chiếu | Tám đối tượng đều sang `R-U` | Khớp `P-M` |
| Quan hệ | Hai chuỗi `L-1 → E-1 → O-1 → K-1` và `L-2 → E-2 → O-2 → K-2` giữ nguyên | Khớp |
| Phiên bản | Vẫn chín phiên bản; `K-1/v2` hiện hành | Khớp |
| Dấu nguồn | Bốn đối tượng nguồn `R-A`, bốn đối tượng nguồn `R-B` | Khớp |
| Nghi vấn trùng lịch | Cả `L-1`, `L-2` vẫn cùng nhãn `S-0` | Ghi nhận câu hỏi riêng; không thay đổi lịch |

Mẫu kết luận phù hợp:

> Với phạm vi tám đối tượng trong `P-M`, so sánh `M-TRUOC` và `M-SAU` cho thấy thay đổi tham chiếu phù hợp bảng đã duyệt; tập mã, quan hệ, chín phiên bản và dấu nguồn được giữ nguyên. Hai lịch cùng nhãn `S-0` vẫn là hai đối tượng riêng, chưa có căn cứ xử lý nghi vấn trùng lịch. Kết luận này chỉ áp dụng cho bộ bảng học tập được cung cấp.

Đây chưa phải kết luận về giới hạn được xem. Phần đó cần đối chiếu riêng ở mục 8; không được suy ra từ việc tám đối tượng cùng có tham chiếu `R-U`.

## 7. Tình huống B: đối chứng trước và sau tách giả lập

### 7.1. Không coi tách là “đảo ngược tự động”

Một quyết định tách cần bảng phân bổ riêng. Không thể chỉ nhìn dấu nguồn rồi mặc định rằng mọi đối tượng phải trở về nhóm ban đầu. Trong tình huống này, giảng viên **đã cung cấp phê duyệt thủ công `P-S` với bảng phân bổ cụ thể**, nên người học có căn cứ để so sánh.

Bản trước tách `T-TRUOC` có nội dung đúng bằng `M-SAU`. Đây là một mốc chụp khác được ghi rõ trong bộ đề, không phải ghép hai bản bất kỳ vì chúng có tổng số giống nhau.

Phiếu `P-S` chỉ cho phép thay đổi tham chiếu nhóm như sau:

| Đối tượng thuộc phạm vi | Tham chiếu trước | Tham chiếu sau đã duyệt |
|---|---|---|
| `L-1`, `E-1`, `O-1`, `K-1` | `R-U` | `R-C` |
| `L-2`, `E-2`, `O-2`, `K-2` | `R-U` | `R-D` |

Mỗi mã trong mỗi hàng đều là một đối tượng phải kiểm riêng. Phiếu không cho phép đổi mã, đổi quan hệ, bỏ phiên bản hay thay đổi giới hạn được xem.

### 7.2. Bản sau `T-SAU`

| Mã | Tham chiếu nhóm sau | Quan hệ trong bộ đề | Phiên bản | Dấu nguồn |
|---|---|---|---|---|
| `L-1` | `R-C` | Nhãn khung lịch `S-0` | `v1` | `R-A` |
| `L-2` | `R-D` | Nhãn khung lịch `S-0` | `v1` | `R-B` |
| `E-1` | `R-C` | Gắn với `L-1` | `v1` | `R-A` |
| `E-2` | `R-D` | Gắn với `L-2` | `v1` | `R-B` |
| `O-1` | `R-C` | Thuộc `E-1` | `v1` | `R-A` |
| `O-2` | `R-D` | Thuộc `E-2` | `v1` | `R-B` |
| `K-1` | `R-C` | Thuộc `O-1` | `v1 → v2`; `v2` hiện hành | `R-A` |
| `K-2` | `R-D` | Thuộc `O-2` | `v1` hiện hành | `R-B` |

Kết quả đối chứng mong đợi:

- `R-C` có bốn đối tượng, tổng năm phiên bản; `R-D` có bốn đối tượng, tổng bốn phiên bản.
- Hợp của hai tập đối tượng vẫn là đúng tám mã trước tách; không mã nào đồng thời nằm trong cả hai nhánh của **bộ đề này**.
- Hai chuỗi quan hệ giữ nguyên. `K-1` vẫn thuộc `O-1`; không đổi sang `O-2` chỉ vì đối chiếu thấy tên loại đối tượng giống nhau.
- Lịch sử `K-1/v1 → K-1/v2` vẫn cùng đối tượng và cùng nhánh được duyệt; không chia hai phiên bản sang hai hồ sơ khác nhau.
- Dấu nguồn vẫn là `R-A` hoặc `R-B`, khác với tham chiếu hiện tại `R-C` hoặc `R-D`.

Điều kiện “không nằm trong cả hai nhánh” là ràng buộc riêng của `P-S`. Không suy rộng thành quy tắc cho mọi tình huống trao đổi hoặc tham chiếu dữ liệu y tế.

### 7.3. Các ngoại lệ đối chứng có thể quan sát

Các dòng sau là **biến thể sai của đề để thảo luận**, không phải chỉ dẫn tạo ra sai lệch:

| Biến thể được phát thêm | Vì sao chưa thể chấp nhận | Cách ghi vào phiếu học tập |
|---|---|---|
| `L-2` ở `R-C`, còn `E-2` ở `R-D` | `L-2` không theo phân bổ `P-S`; chuỗi quan hệ bị chia khác với quyết định | Ngoại lệ ánh xạ của `L-2`; dẫn chiếu `P-S` và bản chụp biến thể |
| `K-1` chỉ còn `v2` | Có tám đối tượng nhưng chỉ còn tám phiên bản; thiếu bằng chứng về `v1` | Ngoại lệ phiên bản của `K-1`; không suy ra nội dung phiên bản thiếu |
| `K-2` đổi quan hệ sang `O-1` | Tổng số và tham chiếu nhóm có thể vẫn đúng nhưng quan hệ đã đổi ngoài phạm vi | Ngoại lệ quan hệ `K-2 → O-1` |
| Không thấy `K-2` trong bản chỉ phát cho nhóm xem lịch | Nhóm đó vốn không được xem kết quả | Chưa đủ bằng chứng để kết luận mất `K-2`; không yêu cầu mở thêm nội dung ngoài quyền |
| Bảng phân bổ không liệt kê `O-2` | Thiếu căn cứ cho nhánh đích của đối tượng đó | Chưa đủ bằng chứng cho `O-2`; không tự lấy nhánh của đối tượng khác thay thế phê duyệt |

Kết quả đối chứng không phải lệnh sửa. Người học ghi rõ ngoại lệ cho giảng viên xem xét, không tự điều chỉnh dữ kiện trong bản sau.

## 8. Đối chứng giới hạn được xem là một phần độc lập

Bộ bài sử dụng ba phạm vi tài liệu lớp học. Đây là giới hạn phát tài liệu, không phải mô tả tài khoản hay cách cấu hình hệ thống.

| Nhóm giả lập | Được xem | Không được xem |
|---|---|---|
| Nhóm đối chiếu lịch | Mã lịch hẹn, tham chiếu nhóm và nhãn khung lịch của các lịch trong phạm vi được phát | Bảng chỉ định, bảng kết quả và chuỗi phiên bản kết quả |
| Nhóm đối chiếu quan hệ | Các mã mờ, loại đối tượng, quan hệ, dấu nguồn và nhãn phiên bản trong đúng bộ đề được duyệt | Thông tin định danh, nội dung chuyên môn của chỉ định/kết quả; dữ kiện ngoài bộ đề |
| Nhóm tổng hợp kết luận | Mã phiếu phê duyệt, mã cặp bản chụp, số đếm tổng hợp và tiêu chí khớp/ngoại lệ/chưa đủ | Bảng chi tiết không được phát cho nhóm và nội dung ngoài phạm vi tổng hợp |

Các giới hạn này không đổi giữa các bản trước và sau. Bộ tài liệu giả lập không chứa thông tin định danh hoặc nội dung chuyên môn để bất kỳ nhóm nào phải tìm thêm.

Đối với tình huống A và B, giảng viên cung cấp thêm phiếu `Q-TRUOC` và `Q-SAU` có cùng ba dòng phạm vi ở bảng trên. Người học đối chiếu hai phiếu và ghi: **khớp phạm vi phát tài liệu theo bộ đề**. Nếu thiếu một trong hai phiếu, phần quyền xem là “chưa đủ bằng chứng”, dù các bảng quan hệ đã khớp.

Không suy luận rằng người từng xem một phần của `R-A` được xem mọi thứ dưới `R-U`, hoặc rằng một nhóm được nhận cả hai nhánh sau tách chỉ vì trước đó đã xem một báo cáo tổng hợp. Đổi mã nhóm không tự tạo thêm quyền. Bằng chứng phù hợp cho nhóm tổng hợp là số lượng và kết quả tiêu chí, không phải bản sao toàn bộ bảng chi tiết.

## 9. Ghi dấu vết của việc đối chứng

Một phiếu kết luận lớp học có thể dùng cấu trúc:

| Trường | Ví dụ hư cấu |
|---|---|
| Mã đối chứng | `DC-T-01` |
| Căn cứ phê duyệt | `P-S`, trạng thái đã duyệt thủ công trong đề |
| Cặp bản chụp | `T-TRUOC`, `T-SAU` |
| Phạm vi | Tám mã đối tượng theo `P-S` |
| Quyền xem bằng chứng | Nhóm đối chiếu quan hệ; không có nội dung định danh/chuyên môn |
| Tập đối tượng | Tám trước, tám sau; tập mã trùng khớp |
| Phiên bản | Chín trước, chín sau; chuỗi `K-1` giữ nguyên |
| Ánh xạ | Bốn đối tượng sang `R-C`, bốn sang `R-D`, đúng bảng đã duyệt |
| Quan hệ và nguồn | Hai chuỗi quan hệ, hai dấu nguồn giữ nguyên |
| Phạm vi phát tài liệu | `Q-TRUOC` khớp `Q-SAU` |
| Kết luận | Khớp trong phạm vi tài liệu được kiểm tra |
| Giới hạn | Không kết luận danh tính thật hoặc bất kỳ quyết định chăm sóc nào |

Nếu có ngoại lệ, thay kết luận bằng mã đối tượng mờ và tiêu chí chưa đạt. Không điền tên hay chi tiết nội dung của người bệnh để làm cho phiếu “dễ hiểu hơn”.

Một phiếu mới dùng để ghi nhận lần đối chứng sau khi giảng viên phát bộ bảng khác. Giữ rõ mã cặp bản chụp để không nhầm kết luận của bộ cũ với bộ mới. Bài không hướng dẫn sửa hay xóa nhật ký và không yêu cầu thao tác trên bất kỳ hệ thống thật nào.

## 10. Sản phẩm mẫu: bộ kết luận đầu-cuối cho tình huống A và B

### 10.1. Đầu vào và sản phẩm bàn giao

Giảng viên phát trọn bộ bảng cố định ở mục 6–8: P-M, M-TRUOC, M-SAU cho tình huống A; P-S, T-TRUOC, T-SAU cho tình huống B; cùng Q-TRUOC, Q-SAU. Hai phiếu P-M, P-S đều có phê duyệt giả lập thủ công. Người lập phiếu thuộc nhóm đối chiếu quan hệ, chỉ xem mã mờ, quan hệ, dấu nguồn và nhãn phiên bản. Nhóm tổng hợp chỉ nhận các dòng tổng hợp dưới đây, không nhận lại bảng mã đối tượng chi tiết.

Trình tự từ đầu đến cuối: ghi đúng cặp bản chụp và phiếu căn cứ; kiểm sự tương đồng phạm vi; so từng mã và ánh xạ; so quan hệ, phiên bản, dấu nguồn; đối chiếu hai phiếu giới hạn xem; lập phiếu chi tiết theo mục 9 rồi rút gọn đúng phần được bàn giao. Kết quả bàn giao hoàn chỉnh cho nhóm tổng hợp:

| Mã đối chứng | Căn cứ và cặp bản | Tập đối tượng / phiên bản | Ánh xạ, quan hệ và nguồn | Giới hạn xem | Kết luận và phần tách riêng |
|---|---|---|---|---|---|
| DC-M-01 | P-M; M-TRUOC → M-SAU | 8 → 8 đối tượng; 9 → 9 phiên bản; tập mã và nhãn hiện hành khớp | 8 đối tượng cùng tham chiếu đích theo P-M; 2 chuỗi và 2 dấu nguồn giữ nguyên | Q-TRUOC khớp Q-SAU | Khớp trong bộ đề; còn câu hỏi trùng nhãn lịch, không nằm trong quyết định gộp |
| DC-T-01 | P-S; T-TRUOC → T-SAU | 8 → 8 đối tượng; 9 → 9 phiên bản; hai nhánh có 4/5 và 4/4 đối tượng/phiên bản | Bảng phân bổ P-S khớp; 2 chuỗi và 2 dấu nguồn giữ nguyên | Q-TRUOC khớp Q-SAU | Khớp trong bộ đề; không xác nhận danh tính thật hoặc quyền thao tác |

Hai dòng trên là **hai lần so sánh của cùng bộ tám đối tượng**, không phải 16 đối tượng mới hay 18 phiên bản độc lập. Nhóm tổng hợp không cần nhận các mã mờ chi tiết để đọc kết luận; mã phê duyệt và mã cặp bản chụp đủ để phân biệt căn cứ của mỗi dòng.

### 10.2. Bộ tiêu chí nghiệm thu có thể kiểm tra

| Mã | Given: dữ kiện đã có trong bộ đề | When: đối chiếu trên giấy | Then: kết quả phải ghi |
|---|---|---|---|
| AC-01 | P-M đã duyệt, hai bản M cùng phạm vi | So từng mã, không chỉ so tổng | Đúng 8 mã được giữ, tham chiếu đích khớp P-M, không đồng nhất hai lịch thành một |
| AC-02 | Mỗi cặp có đủ nhãn phiên bản trước/sau | So từng tập phiên bản và nhãn hiện hành | 9 phiên bản được giữ; K-1 vẫn có v1, v2 với v2 hiện hành |
| AC-03 | P-S có bảng phân bổ riêng cho cả 8 mã | So ánh xạ và quan hệ trong hai bản T | Hai nhánh lần lượt có 4 đối tượng/5 phiên bản và 4 đối tượng/4 phiên bản; không chia lịch sử K-1 sang nhánh khác |
| AC-04 | Hai phiếu Q đều được cung cấp | So ba dòng phạm vi tài liệu | Mỗi nhóm giữ đúng phần được nhận; cùng mã đích không làm các phạm vi nhập làm một |
| AC-05 | Một biến thể bảng được giảng viên phát có chênh lệch | So với đúng phiếu và đúng bản trước đi kèm | Ghi mã tiêu chí ngoại lệ trên phiếu riêng, không sửa bản chụp hay đưa ra lệnh sửa hồ sơ |
| AC-06 | Có một đầu vào bắt buộc không được phát | Xác định phần nào thiếu căn cứ | Ghi “chưa đủ bằng chứng” cho phần đó, vẫn tách riêng các quan sát có thể kiểm chứng |

### 10.3. Lý do chọn thiết kế và nhánh ngoại lệ

1. **Tách tập đối tượng khỏi tập phiên bản:** con số 8/9 giúp phát hiện mất một phiên bản dù không mất đối tượng. Chỉ so “số kết quả” sẽ bỏ qua lịch sử K-1/v1.
2. **Tách tham chiếu hiện tại khỏi dấu nguồn:** chuyển sang R-U rồi R-C/R-D không xóa được căn cứ về nhóm ban đầu. Dấu nguồn cũng không thay thế bảng phân bổ P-S.
3. **Tách kiểm quan hệ khỏi kiểm số đếm:** một đối tượng ở đúng nhánh nhưng nối sai chỉ định vẫn phải là ngoại lệ; tổng 8/9 không cứu được quan hệ sai.
4. **Tách phiếu chi tiết khỏi dòng tổng hợp:** người đọc kết luận không mặc nhiên được xem toàn bộ bằng chứng. Phần quyền xem phải có căn cứ Q riêng, không suy ra từ phiếu P.

**Nhánh ngoại lệ độc lập:** giảng viên phát thêm biến thể T-SAU-X thay cho T-SAU, các dữ kiện giữ nguyên trừ hàng K-1 chỉ liệt kê v2 hiện hành. Đây là bảng đóng sẵn để học, không phải yêu cầu tạo hay sửa sai lệch. Đối chiếu T-TRUOC → T-SAU-X vẫn có 8 đối tượng nhưng chỉ 8 phiên bản; nhánh R-C có 4 đối tượng/4 phiên bản. Phiếu đối chứng ghi ngoại lệ AC-02 tại K-1 vì v1 không có trong bản sau cùng phạm vi, không suy luận nội dung v1. Nhóm tổng hợp nhận dòng: “P-S; T-TRUOC/T-SAU-X; 8/8 đối tượng, 9/8 phiên bản; có ngoại lệ phiên bản, chưa nghiệm thu toàn bộ bộ bảng”. Không ghép dòng này với kết luận khớp của T-SAU.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên phiếu học tập |
|---|---|---|
| “Cùng tổng số là đạt” | Dùng tổng thay cho tập mã nên bỏ sót một mã mất và một mã lặp | So tập mã rồi mới so quan hệ, phiên bản và quyền xem; ghi riêng số hàng và số mã duy nhất nếu có hàng lặp |
| “Đã gộp thì hai lịch trở thành một” | Đồng nhất thay đổi tham chiếu với thay đổi đối tượng, làm kết luận mất một lịch mà không có căn cứ | Giữ L-1 và L-2 là hai đối tượng; ghi nghi vấn trùng nhãn thành câu hỏi riêng, không quyết định loại lịch |
| “Còn phiên bản hiện hành là đủ” | Đếm đối tượng thay cho lịch sử nên không phát hiện K-1 thiếu v1 | Ghi cả tập v1/v2 và nhãn hiện hành v2; so từng phiên bản được cung cấp |
| “Tách theo dấu nguồn luôn đúng” | Xem dấu nguồn như phiếu phê duyệt phân bổ, bỏ qua quyết định của chính bộ đề | Dẫn đúng hàng P-S cho từng mã; nếu thiếu hàng thì ghi chưa đủ bằng chứng, không tự chọn nhánh |
| “Hai tham chiếu cùng mã đích thì hai nhóm xem như nhau” | Dùng mã nhóm thay cho phạm vi tài liệu, làm kết luận vô tình mở rộng người nhận bằng chứng | So Q-TRUOC/Q-SAU riêng; nhóm tổng hợp chỉ nhận số đếm, tiêu chí và mã căn cứ |
| “Không được xem đồng nghĩa dữ liệu bị mất” | So hai bản khác quyền xem khiến phần bị lược theo vai trò bị coi là mất | Chỉ kết luận mất khi bản cùng phạm vi có chênh lệch mã; ngoài phạm vi thì ghi giới hạn bằng chứng |
| “Người đối chứng có thể sửa luôn bản sau” | Trộn nhiệm vụ quan sát với thay đổi đầu vào nên không còn chứng cứ gốc để kiểm | Giữ nguyên các bản được phát; chỉ ghi ngoại lệ vào phiếu riêng, không đưa ra lệnh sửa hồ sơ |
| “Phiếu ghi đạt xác nhận hai hồ sơ thuộc cùng một người” | Suy rộng sự khớp của bảng thành xác nhận danh tính thật, vượt vai trò lớp học | Viết “khớp với quyết định giả lập trong cặp bản đã nêu”; không xác định danh tính hoặc quyết định gộp/tách thật |

## Bài thực hành

Bốn bài dưới đây độc lập, xếp từ nhận diện chênh lệch đến lập sản phẩm đối chứng tổng hợp. Mỗi bài dùng bộ bảng cố định đã được giảng viên đóng sẵn, mã mờ và phê duyệt giả lập thủ công; người học chỉ ghi đáp án trên phiếu riêng, không sửa bản trước/sau. Nhóm đối chiếu quan hệ chỉ xem mã, quan hệ và nhãn phiên bản; bài 3 dành riêng cho nhóm đối chiếu lịch có phạm vi hẹp hơn. Không sử dụng thông tin định danh, nội dung chuyên môn hoặc dữ kiện ngoài bộ đề.

### Bài 1. Không chỉ nhìn số lượng

Giảng viên phát một bộ bảng khác, độc lập với tình huống tám đối tượng ở trên. Không cộng dồn số liệu hai tình huống.

Bộ nhỏ trước tách `N-TRUOC` gồm bốn đối tượng dưới tham chiếu `R-X`:

- `L-7/v1`: lịch hẹn.
- `E-7/v1`: lượt khám gắn với `L-7`.
- `O-7/v1`: chỉ định thuộc `E-7`.
- `K-7/v1 → K-7/v2`: kết quả thuộc `O-7`; `v2` hiện hành.

Phiếu `P-N` do vai trò phê duyệt giả lập duyệt thủ công quy định cả bốn đối tượng sang `R-Y`, giữ nguyên quan hệ, tập phiên bản và giới hạn xem. Tham chiếu `R-Z` không nhận đối tượng nào trong bộ nhỏ này. Hai bản cùng phạm vi và người học được xem các mã mờ cùng nhãn phiên bản, không có nội dung kết quả.

Bản sau `N-SAU` có đủ bốn mã, tất cả đều ở `R-Y`, quan hệ giữ nguyên. Riêng `K-7` chỉ liệt kê `v2` hiện hành. Hai phiếu phạm vi phát tài liệu trước/sau đều được cung cấp và không có chênh lệch.

Yêu cầu:

1. Đếm số đối tượng và số phiên bản trước/sau.
2. Chỉ ra tiêu chí nào khớp, tiêu chí nào có ngoại lệ.
3. Viết kết luận hai câu, không suy luận nội dung của phiên bản thiếu và không đề nghị thay đổi hồ sơ.
4. Nếu thiếu phiếu `P-N`, phần kết luận nào phải chuyển sang “chưa đủ bằng chứng”?

### Bài 2. Tổng số hàng che mất một mã

Phiếu P-H đã được vai trò phê duyệt giả lập duyệt thủ công: bốn đối tượng L-H, E-H, O-H, K-H chuyển tham chiếu R-H → R-I; không đổi mã, quan hệ hay phiên bản. Nhóm đối chiếu quan hệ nhận hai bản cùng phạm vi H-TRUOC/H-SAU và hai phiếu phạm vi phát tài liệu khớp nhau. Mỗi đối tượng trong bản trước có đúng một phiên bản v1.

| Bản được phát | Các hàng theo thứ tự, với quan hệ đã cho |
|---|---|
| H-TRUOC; mọi hàng ở R-H | L-H/v1 mang nhãn lịch S-H; E-H/v1 gắn L-H; O-H/v1 thuộc E-H; K-H/v1 thuộc O-H |
| H-SAU; mọi hàng ở R-I | L-H/v1 mang nhãn lịch S-H; E-H/v1 gắn L-H; O-H/v1 thuộc E-H; O-H/v1 thuộc E-H |

Yêu cầu: lập bảng số hàng/số mã duy nhất của từng bản, chỉ rõ mã vắng và mã lặp, rồi viết hai dòng kết luận giới hạn. Phân biệt “hai bản có bốn hàng” với “hai bản có cùng bốn đối tượng”; không suy ra sự tồn tại hoặc tình trạng của đối tượng trong bất kỳ nguồn thật nào.

### Bài 3. Kết luận theo phạm vi được xem

Nhóm đối chiếu lịch chỉ được phát hai mã L-Q1, L-Q2, tham chiếu và nhãn lịch. Phiếu P-Q đã được duyệt thủ công trong lớp cho phép đúng hai mã này chuyển R-Q → R-QZ, giữ nhãn S-Q1 và S-Q2. Hai bản cố định QL-TRUOC/QL-SAU cùng phạm vi được phát như sau:

| Mã | Tham chiếu trước / sau | Nhãn lịch trước / sau |
|---|---|---|
| L-Q1 | R-Q / R-QZ | S-Q1 / S-Q1 |
| L-Q2 | R-Q / R-QZ | S-Q2 / S-Q2 |

Phiếu phạm vi phát tài liệu QL-PHAMVI-TRUOC xác nhận nhóm chỉ xem hai dòng lịch này; không có QL-PHAMVI-SAU trong bộ đề. Không phát bảng lượt khám, chỉ định hay kết quả. Một dòng kết luận được cho sẵn để đánh giá: “Toàn bộ đối tượng và quyền xem sau chuyển tham chiếu đều khớp”.

Yêu cầu: phân loại ba mệnh đề “ánh xạ hai lịch khớp”, “toàn bộ đối tượng nghiệp vụ khớp”, “giới hạn xem trước/sau khớp”; nêu căn cứ hoặc phần thiếu cho từng mệnh đề. Viết lại dòng kết luận trong hai câu, không yêu cầu mở thêm nội dung ngoài quyền.

### Bài 4. Lập phiếu tổng hợp khi số đếm đúng nhưng quan hệ sai

Bộ độc lập V-TRUOC/V-SAU có sáu đối tượng trong bảng dưới. Vai trò phê duyệt giả lập đã duyệt thủ công P-V: E-V, O-V, K-V sang R-M; E-W, O-W, K-W sang R-N; giữ mã, quan hệ, dấu nguồn và tập phiên bản. Cả sáu mã trước đều mang tham chiếu R-J; dấu nguồn là R-J và không đổi. Nhóm đối chiếu quan hệ được nhận đủ bảng nhãn mờ sau, không có nội dung chuyên môn. Hai phiếu phạm vi phát tài liệu trước/sau được cung cấp và khớp nhau.

| Mã, loại | Quan hệ trong V-TRUOC | Tham chiếu trong V-SAU | Quan hệ trong V-SAU | Phiên bản trước và sau |
|---|---|---|---|---|
| E-V, lượt khám | Không nêu đối tượng cha trong bộ đề | R-M | Không nêu đối tượng cha trong bộ đề | v1 |
| O-V, chỉ định | Thuộc E-V | R-M | Thuộc E-V | v1 |
| K-V, kết quả | Thuộc O-V | R-M | Thuộc O-W | v1 → v2; v2 hiện hành |
| E-W, lượt khám | Không nêu đối tượng cha trong bộ đề | R-N | Không nêu đối tượng cha trong bộ đề | v1 |
| O-W, chỉ định | Thuộc E-W | R-N | Thuộc E-W | v1 |
| K-W, kết quả | Thuộc O-W | R-N | Thuộc O-W | v1 hiện hành |

Yêu cầu:

1. Lập phiếu có mã đối chứng tự đặt, P-V, đúng cặp bản, số đối tượng/phiên bản, kết quả ánh xạ, quan hệ, dấu nguồn, phạm vi xem và kết luận.
2. Viết ba tiêu chí Given–When–Then riêng cho tập mã, quan hệ và người nhận bằng chứng.
3. Viết một dòng chỉ có số đếm và kết quả tiêu chí cho nhóm tổng hợp. Không đưa mã đối tượng chi tiết sang nhóm này và không viết lệnh sửa dữ liệu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

1. Có bốn đối tượng ở cả hai bản. Trước có năm phiên bản, sau có bốn phiên bản.
2. Tập mã, quan hệ, nhãn hiện hành, ánh xạ theo `P-N` và phạm vi phát tài liệu khớp. Tập phiên bản của `K-7` có ngoại lệ vì không thấy `v1` trong bản sau cùng phạm vi.
3. Ví dụ: “So sánh `N-TRUOC` với `N-SAU` theo `P-N` cho thấy tập đối tượng, ánh xạ và quan hệ khớp, nhưng tập phiên bản của `K-7` chưa khớp vì bản sau không liệt kê `v1`. Ghi nhận ngoại lệ này trong phạm vi bộ bảng học tập; không kết luận về nội dung phiên bản thiếu.”
4. Không có `P-N` thì chưa đủ căn cứ xác nhận ánh xạ `R-X → R-Y` là phù hợp phê duyệt. Vẫn có thể mô tả chênh lệch quan sát được giữa hai bản, nhưng không gọi toàn bộ việc tách là đạt.

### Bài 2

| Bản | Số hàng | Số mã duy nhất |
|---|---|---|
| H-TRUOC | 4 | 4 |
| H-SAU | 4 | 3 |

K-H vắng khỏi bản sau cùng phạm vi; O-H lặp một hàng, không trở thành hai đối tượng. Ví dụ kết luận: “Theo P-H, H-TRUOC/H-SAU có cùng bốn hàng nhưng tập mã không khớp vì không thấy K-H và O-H xuất hiện lặp. Các mã hiện diện đều có tham chiếu đích R-I, nhưng chưa thể nghiệm thu tập đối tượng; đây chỉ là nhận xét về hai bảng lớp học”. Đếm hàng không thay thế đếm mã duy nhất.

### Bài 3

- **Ánh xạ hai lịch khớp:** xác nhận trong phạm vi được xem, vì cả L-Q1/L-Q2 đổi đúng R-Q → R-QZ theo P-Q và giữ nhãn.
- **Toàn bộ đối tượng nghiệp vụ khớp:** chưa đủ bằng chứng, vì chỉ được phát hai dòng lịch, không có phạm vi toàn bộ các loại đối tượng để so.
- **Giới hạn xem trước/sau khớp:** chưa đủ bằng chứng, vì thiếu phiếu QL-PHAMVI-SAU; không suy ra quyền từ việc vẫn xem được hai dòng.

Kết luận hai câu: “Trong hai dòng lịch được phát của QL-TRUOC/QL-SAU, ánh xạ theo P-Q và nhãn lịch khớp. Chưa đủ bằng chứng về toàn bộ đối tượng nghiệp vụ hoặc sự khớp của giới hạn xem trước/sau do phạm vi quan sát hẹp và thiếu phiếu phạm vi sau”. Không cần xem nội dung bị giới hạn để viết kết luận này.

### Bài 4

Một phiếu đáp án phù hợp:

| Trường | Kết quả đối chứng trên bộ đề |
|---|---|
| Mã / căn cứ / cặp bản | DC-V-01 / P-V đã duyệt thủ công / V-TRUOC → V-SAU |
| Tập mã và phiên bản | 6 → 6 mã duy nhất, tập mã khớp; 7 → 7 phiên bản, K-V/v2 hiện hành được giữ |
| Ánh xạ | Ba mã nhóm V sang R-M, ba mã nhóm W sang R-N; khớp P-V |
| Quan hệ | Có ngoại lệ: K-V thuộc O-V trước nhưng thuộc O-W sau, trong khi P-V yêu cầu giữ nguyên |
| Dấu nguồn | R-J cho cả sáu đối tượng, không đổi |
| Phạm vi xem | Hai phiếu phạm vi khớp; nhóm quan hệ xem chi tiết mờ, nhóm tổng hợp không nhận bảng chi tiết |
| Kết luận | Có ngoại lệ quan hệ, không nghiệm thu toàn bộ; không đánh giá nội dung kết quả hoặc yêu cầu sửa hồ sơ |

Ba tiêu chí mẫu:

1. **Given** hai bản cùng phạm vi và P-V, **When** so từng mã duy nhất, **Then** ghi khớp sáu mã và bảy phiên bản, không dùng tổng thay cho tập mã.
2. **Given** P-V giữ quan hệ, **When** so cha của mỗi chỉ định/kết quả, **Then** ghi ngoại lệ quan hệ tại K-V; số đếm và ánh xạ đúng không xóa ngoại lệ này.
3. **Given** nhóm tổng hợp chỉ nhận số đếm và trạng thái tiêu chí, **When** lập dòng bàn giao, **Then** không kèm mã đối tượng hoặc bản sao bảng chi tiết.

Dòng tổng hợp: “P-V; V-TRUOC/V-SAU: 6/6 đối tượng, 7/7 phiên bản; tập mã, ánh xạ, phiên bản, dấu nguồn và phạm vi xem khớp; quan hệ có ngoại lệ; chưa nghiệm thu toàn bộ”. Không nêu K-V hoặc O-W trong dòng gửi cho nhóm tổng hợp vì giới hạn đã cho.

</details>

## Câu hỏi tự kiểm tra

1. Một phiếu phê duyệt giả lập là căn cứ kiểm tra điều gì, và có xác nhận được hai hồ sơ thuộc cùng một người thật không?
2. Vì sao dấu nguồn R-A vẫn có giá trị khi tham chiếu hiện tại đã là R-C?
3. T-TRUOC được đề xác nhận bằng M-SAU; vì sao phiếu đối chứng vẫn phải ghi đúng mã cặp bản của lần tách?
4. Vì sao các đối tượng cùng mang R-U không làm hai nhóm giả lập có cùng phạm vi được xem?
5. Hai lịch có cùng nhãn S-0 có đủ để người đối chứng loại một lịch không?
6. Nếu v2 vẫn được đánh dấu hiện hành, điều đó có tự chứng minh rằng toàn bộ lịch sử phiên bản đã được giữ không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Phiếu là căn cứ về phạm vi và thay đổi được phép trong bộ đề, để so chênh lệch trước/sau với quyết định được cung cấp. Nó không xác nhận danh tính thật; người học không nhận nhiệm vụ quyết định gộp/tách.
2. R-A ghi lại nhóm nguồn trong tình huống, còn R-C mô tả tham chiếu hiện tại sau tách. Giữ tách hai ý nghĩa giúp đối chứng nguồn mà không tự coi nguồn là bảng phân bổ được duyệt.
3. Mỗi cặp đi với một phiếu và một lần so sánh cụ thể. Dù một bản có dữ kiện giống nhau, ghi sai cặp có thể gán kết luận gộp cho lần tách hoặc cho một biến thể ngoại lệ khác.
4. Phạm vi được xem do hai phiếu Q và vai trò trong bộ đề quy định riêng, không do mã tham chiếu đích quyết định. Nhóm tổng hợp không được nhận bảng chi tiết chỉ vì các đối tượng đã cùng một nhóm.
5. Không. S-0 chỉ là nhãn lớp học, không phải căn cứ đủ về đặt trùng và P-M không cho phép thay đổi lịch; chỉ ghi câu hỏi ngoài phạm vi quyết định đã có.
6. Không. Nhãn hiện hành và tập lịch sử là hai tiêu chí khác nhau: còn v2 không chứng minh vẫn có v1 trong bảng sau. Chỉ so các nhãn được phát, không suy luận nội dung chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Đang đọc bảng lớp học được cung cấp, không dùng dữ liệu hoặc hồ sơ thật.
- [ ] Có phê duyệt giả lập thủ công và danh sách đối tượng thuộc phạm vi.
- [ ] Hai bản trước/sau cùng phạm vi, cùng cách biểu diễn và có mã phân biệt.
- [ ] Phân biệt được tham chiếu hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả.
- [ ] So đủ tập mã, không chỉ tổng số.
- [ ] So ánh xạ theo quyết định đã duyệt, không tự phân bổ.
- [ ] So quan hệ và toàn bộ chuỗi phiên bản được cung cấp.
- [ ] Giữ dấu nguồn tách biệt với tham chiếu hiện tại.
- [ ] Đối chiếu riêng phạm vi được xem trước/sau; không mở rộng tài liệu cho nhóm khác.
- [ ] Nêu rõ ngoại lệ hoặc phần chưa đủ bằng chứng bằng mã mờ.
- [ ] Kết luận gắn với đúng cặp bản chụp, không suy rộng sang danh tính hoặc chăm sóc.
- [ ] Không sửa hồ sơ, không sửa bằng chứng và không thực hiện thao tác gộp/tách thật.

## Tài liệu tham khảo

Các nguồn dưới đây giúp phân biệt sự kiện, nguồn gốc phiên bản và vai trò ở mức khái niệm. Các phiếu P/Q, mã mờ, sơ đồ và bảng phân bổ trong bài là thiết kế lớp học, không phải quy trình hay yêu cầu triển khai của các chuẩn.

1. [HL7 FHIR R4: AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html)
   Tra cứu ý nghĩa bản ghi sự kiện và giới hạn người sử dụng bằng chứng; không đồng nhất nhật ký với kết luận đối chứng đã hoàn tất.
2. [HL7 FHIR R4: Provenance, Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html)
   Tra cứu nguồn gốc và liên hệ đến phiên bản, để phân biệt chuỗi nguồn gốc với một bản ghi sự kiện.
3. [W3C: PROV Overview](https://www.w3.org/TR/prov-overview/)
   Tra cứu khái niệm thực thể, hoạt động và vai trò chịu trách nhiệm, dùng để đọc căn cứ nguồn gốc của bộ bằng chứng học tập.
