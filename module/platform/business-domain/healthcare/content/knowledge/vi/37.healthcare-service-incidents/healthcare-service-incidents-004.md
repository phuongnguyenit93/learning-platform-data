# RIS/PACS gián đoạn và theo dõi ca đã làm chưa bàn giao kết quả

> **Trọng tâm:** Đọc đúng hai cờ do người ra đề cấp, giữ nguyên phần chưa biết và lập sổ đối chiếu có thể giải thích được. Không biến một ô trống thành bằng chứng đã xảy ra hoặc chưa xảy ra một hoạt động ngoài bài tập.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại đúng các tổ hợp cờ hoàn thành và cờ xác nhận trong một bảng đóng.
- Phân biệt thiếu xác nhận, thiếu dữ kiện và mâu thuẫn dữ kiện.
- Giữ nhãn khoảng cách lịch sử tương đối đúng với phạm vi người ra đề đã cho.
- Giải thích vì sao một dòng được chọn hoặc loại khỏi tập cần đối chiếu.
- Ghi phiên bản kết luận mà không sửa ngược dữ kiện nguồn.

## 1. Phạm vi bài học: đối chiếu dấu vết, không thực hiện dịch vụ

Trong chương **Sự cố vận hành**, bài này dùng **RIS/PACS như một nhãn niêm phong của tình huống học tập**. Không mở nhãn để mô tả hệ thống, thiết bị, nội dung chuyên môn hoặc cách hoạt động bên trong. Từ “gián đoạn” chỉ đặt bối cảnh cho một bộ dữ liệu lịch sử đã được người ra đề đóng gói; bài không hướng dẫn xác định nguyên nhân, xử lý hay khôi phục gián đoạn.

Cụm “đã làm chưa bàn giao kết quả” trong tiêu đề được thu hẹp thành câu hỏi đối chiếu: **Trong bảng cờ giả lập đã cấp, dòng nào có cờ hoàn thành nhưng chưa có cờ xác nhận?** Người học không quan sát hoạt động thực, không kiểm tra nội dung kết quả và không thực hiện việc chuyển giao nào.

Toàn bộ mã dòng, cờ và nhãn khoảng cách trong bài đều là dữ liệu lớp học, không gắn với cá nhân hay cơ sở thật. Bài không chứa hoặc yêu cầu dữ liệu người bệnh, hình ảnh, nội dung chuyên môn, thao tác vật lý, quyết định chăm sóc, thứ tự ưu tiên cấp cứu, hướng dẫn kỹ thuật, giao dịch thanh toán hay hướng dẫn bàn giao kết quả. Các con số bên dưới chỉ đếm dòng bài tập, không đo hoạt động chuyên môn của RIS/PACS.

## 2. Đừng gộp các đối tượng nghiệp vụ thành một trạng thái

Trong phân tích nghiệp vụ y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là những loại đối tượng khác nhau. Việc nhắc đến chúng ở đây nhằm xác định **ranh giới suy luận**, không yêu cầu tạo hay truy cập bất kỳ đối tượng thật nào.

| Loại đối tượng | Ranh giới cần giữ khi đọc bảng cờ |
|---|---|
| Hồ sơ người bệnh | Không phải một dòng cờ trong bài; không suy ra danh tính, thông tin cá nhân hoặc quyền xem dữ liệu từ cờ |
| Lịch hẹn | Không dùng một nhãn lịch hẹn để thay thế cờ hoàn thành đã được cấp |
| Lượt khám | Không đồng nhất trạng thái của cả lượt với trạng thái của một dòng bài tập |
| Chỉ định | Không dùng sự tồn tại của chỉ định để suy ra hoàn thành hoặc xác nhận |
| Kết quả | Không có nội dung kết quả trong đề; cờ xác nhận không cho phép suy luận về nội dung hay thực hiện bàn giao |

Ví dụ, một dòng có `C = 1` không đủ để kết luận mọi đối tượng liên quan đã hoàn tất. Một dòng có `A = 1` cũng không đủ để xác nhận nội dung, chất lượng hoặc quyền truy cập bất kỳ tài liệu nào. Dữ kiện ở bài này chỉ có ý nghĩa trong bảng lớp học đã được định nghĩa.

Ranh giới này giúp tránh một lỗi phân tích thường gặp: nhìn thấy một dấu vết ở một đối tượng rồi lan truyền trạng thái đó sang tất cả các đối tượng khác. Đề bài không cung cấp quan hệ chi tiết giữa các đối tượng, vì thế không được tự bổ sung quan hệ để làm cho bảng có vẻ đầy đủ.

## 3. Hợp đồng dữ liệu của bài tập

### 3.1. Hai cờ chỉ được đọc từ đề

Người ra đề cấp hai cột cờ độc lập:

| Cột | Giá trị | Ý nghĩa duy nhất trong bài |
|---|---|---|
| `C` | `1` | Đề đã gắn nhãn hoàn thành cho dòng |
| `C` | `0` | Đề chưa gắn nhãn hoàn thành cho dòng |
| `C` | `?` | Đề không cung cấp giá trị cờ hoàn thành |
| `A` | `1` | Đề đã gắn nhãn có xác nhận cho dòng |
| `A` | `0` | Đề chưa gắn nhãn có xác nhận cho dòng |
| `A` | `?` | Đề không cung cấp giá trị cờ xác nhận |

`0` và `?` khác nhau. `0` là một giá trị đã được cho; `?` là phần không biết. Không đổi `?` thành `0` chỉ để bảng dễ tổng hợp.

Ngay cả `A = 0` cũng chỉ nói về **nhãn trong bộ đề**, không phải chứng cứ rằng một hoạt động ngoài lớp học chắc chắn chưa từng diễn ra. Người học không được tự thu thập quan sát, tìm trong hệ thống thật, hỏi người thật hoặc suy luận thêm để điền các cờ này.

### 3.2. Nhãn khoảng cách lịch sử tương đối

Cột `G` là nhãn người ra đề gắn sẵn để so sánh tương đối giữa những dòng có `C = 1, A = 0`:

- `G1`: khoảng cách lịch sử tương đối nhỏ hơn.
- `G2`: khoảng cách lịch sử tương đối trung gian.
- `G3`: khoảng cách lịch sử tương đối lớn hơn.
- `?`: chưa được cấp nhãn khoảng cách.
- `—`: không áp dụng trong dòng của đề.

Trong bộ đề này, chỉ có quan hệ **`G1 < G2 < G3`**. Các nhãn không mang đơn vị, không quy đổi thành mốc hay thời lượng và không được cộng, trừ hoặc tính trung bình. Chúng không phải chỉ số chuyên môn, hạn xử lý, mức độ khẩn cấp hay cơ sở quyết định chăm sóc.

Dòng có `G3` không được tự động xếp trước dòng có `G1` để thực hiện bất kỳ công việc thực tế nào. Khi trình bày bảng, giữ thứ tự mã dòng; quan hệ của `G` chỉ phục vụ câu hỏi so sánh trong lớp học.

### 3.3. Đơn vị đối chiếu

Một đơn vị là **một mã dòng bài tập trong một phiên bản đề**, không phải một người, một lượt khám hay một tệp chuyên môn. Cặp `(phiên bản đề, mã dòng)` là khóa đối chiếu của bài.

Nếu cùng cặp khóa xuất hiện hai bản sao giống nhau, ghi nhận một dòng logic kèm chú thích bản sao. Nếu hai bản sao khác cờ, đánh dấu xung đột nguồn; không tự chọn bản có vẻ hợp lý hơn. Quy tắc này chỉ áp dụng cho bảng học tập, không phải quy trình gộp hồ sơ người bệnh.

## 4. Quy tắc phân loại có thể kiểm tra lại

### 4.1. Bảng quyết định

| `C` | `A` | Nhãn kết luận | Điều được phép nói |
|---|---|---|---|
| `1` | `0` | `CO_KHOANG_TRONG_CO` | Có nhãn hoàn thành và chưa có nhãn xác nhận trong đề |
| `1` | `1` | `DU_HAI_CO` | Đề có đủ cả hai nhãn |
| `0` | `0` | `NGOAI_TAP_HOAN_THANH` | Không thuộc tập đã được đề gắn nhãn hoàn thành |
| `0` | `1` | `MAU_THUAN_CO` | Hai cờ không phù hợp với quy ước nhất quán của bài tập |
| Có ít nhất một `?` | Bất kỳ | `THIEU_DU_KIEN` | Chưa đủ cờ để kết luận theo bốn hàng trên |

Quy ước nhất quán của bài tập là: cặp `C = 0, A = 1` phải được giữ riêng để giải thích, không sửa thành `1,1`. Đây là quy ước của bộ đề, không phải tuyên bố rằng mọi hệ thống nghiệp vụ thật đều dùng cùng một quan hệ trạng thái.

Quy tắc xử lý bản sao mâu thuẫn có trước bảng quyết định: nếu cặp khóa nguồn đang xung đột, gắn `XUNG_DOT_NGUON`, chưa dùng một trong các bản sao để phân loại cờ.

### 4.2. Tách kết luận cờ và khả năng so sánh khoảng cách

Một dòng có thể đủ cờ nhưng thiếu `G`. Ví dụ, `C = 1, A = 0, G = ?` vẫn được phân loại `CO_KHOANG_TRONG_CO`; chỉ riêng phép so sánh khoảng cách của dòng đó là chưa xác định.

Ngược lại, một nhãn `G3` không bù được cờ `C = ?`. Không được dùng nhãn khoảng cách để suy ngược rằng dòng chắc hẳn đã hoàn thành.

Sổ kết luận vì thế phải có hai cột riêng:

1. **Kết luận cờ:** từ `C` và `A` theo bảng quyết định.
2. **Ghi chú khoảng cách:** giữ `G` đã cấp, hoặc ghi chưa xác định/không áp dụng.

Không gom hai cột thành một nhãn như “chậm”, vì từ đó có thể che giấu thiếu dữ kiện và tạo hàm ý đánh giá mà đề không cung cấp.

### 4.3. Luồng đối chiếu trong lớp học

```mermaid
flowchart TD
    S["Đọc một dòng từ đề đã đóng gói"] --> K{"Khóa nguồn có xung đột?"}
    K -->|Có| X["Giữ riêng: xung đột nguồn"]
    K -->|Không| U{"Có cờ chưa biết?"}
    U -->|Có| T["Giữ riêng: thiếu dữ kiện"]
    U -->|Không| D["Đối chiếu bảng quyết định C và A"]
    D --> R["Ghi kết luận cờ"]
    R --> G["Giữ nguyên nhãn G hoặc phần chưa biết"]
    G --> V["Ghi phiên bản và lý do kết luận"]
```

Sơ đồ mô tả cách làm bài trên bảng giả lập. Không có bước truy cập hệ thống, kiểm tra nội dung chuyên môn hoặc thực hiện chuyển giao kết quả.

## 5. Sản phẩm mẫu: sổ đối chiếu bộ đề niêm phong `DE-A`

### 5.1. Dữ kiện được cấp trước

Người ra đề công bố bảng dưới đây. Mọi giá trị đều do người ra đề đặt sẵn; người học chỉ đọc và đối chiếu.

| Mã dòng | `C` | `A` | `G` |
|---|---|---|---|
| `L01` | `1` | `1` | `—` |
| `L02` | `1` | `0` | `G2` |
| `L03` | `1` | `0` | `G1` |
| `L04` | `0` | `0` | `—` |
| `L05` | `0` | `1` | `—` |
| `L06` | `1` | `?` | `?` |
| `L07` | `1` | `0` | `G3` |
| `L08` | `1` | `1` | `—` |
| `L09` | `1` | `0` | `?` |
| `L10` | `?` | `0` | `?` |

Bộ đề không có dữ liệu cá nhân, nội dung kết quả, trạng thái lịch hẹn hoặc thông tin viện phí. Những phần đó nằm ngoài khả năng kết luận. Không được bổ sung chúng bằng giả định.

### 5.2. Yêu cầu phân tích

1. Lập sổ kết luận cho đủ mười mã dòng, giữ thứ tự từ `L01` đến `L10`.
2. Chỉ ra tập có khoảng trống cờ đã biết chắc theo quy tắc của đề.
3. Tách tập thiếu dữ kiện và tập mâu thuẫn.
4. So sánh tương đối `G` ở những dòng đủ điều kiện, không quy đổi nhãn ra thời gian hay mức ưu tiên.
5. Viết một kết luận ngắn nêu cả kết quả và giới hạn.

### 5.3. Điểm thiết kế của sổ đối chiếu

Sổ đầu ra giữ đủ dữ kiện để người khác kiểm tra lại nhưng không sao chép thêm thông tin ngoài đề:

| Trường | Mục đích |
|---|---|
| Phiên bản đề | Xác định bộ nhãn đang dùng, ở đây là `DE-A` |
| Mã dòng | Theo dõi đúng dòng bài tập |
| `C`, `A`, `G` nguồn | Giữ nguyên giá trị đã cấp |
| Kết luận cờ | Một trong các nhãn tại bảng quyết định |
| Ghi chú khoảng cách | Nhãn tương đối hoặc lý do chưa xác định |
| Lý do | Chỉ ra cặp cờ trực tiếp làm căn cứ |
| Phiên bản sổ | Phân biệt kết luận hiện hành với bản đã thay thế |

Không thêm cột tên, mã cá nhân, liên kết nội dung chuyên môn, địa chỉ đích nhận hay số tiền. Không có trường “người phải xử lý ngay”, vì bài không đưa ra thứ tự xử lý ngoài đời.

**Vì sao chọn thiết kế này:**

1. Tách cờ nguồn khỏi kết luận để người soát bài kiểm chứng từng phép phân loại, thay vì phải tin một nhãn tổng hợp không có căn cứ.
2. Dùng khóa gồm phiên bản đề và mã dòng để không lẫn hai bộ nhãn khác nhau; phiên bản sổ phân biệt lần ghi kết luận với nguồn mà nó dựa vào. Cách giữ quan hệ nguồn và bản sửa đổi tham chiếu khái niệm truy nguyên dữ liệu của [W3C PROV-DM](https://www.w3.org/TR/prov-dm/), không mô tả hệ thống niêm phong.
3. Giữ `G` riêng để việc thiếu nhãn khoảng cách không làm mất một kết luận cờ vẫn hợp lệ. Đây là hai câu hỏi khác nhau, không phải một điểm đánh giá gộp.
4. Coi thiếu dữ kiện và xung đột là đầu ra hợp lệ để sổ có thể hoàn chỉnh mà không bịa cờ. Nhánh bản sao xung đột và nhánh thay thế nguồn tại mục 6 minh họa hai ngoại lệ độc lập của thiết kế này.

### 5.4. Ví dụ hoàn chỉnh: từ bảng nguồn đến sổ kết luận

<details>
<summary>Mở sổ kết luận mẫu cho DE-A</summary>

Đầu sổ ghi **phiên bản đề `DE-A`, phiên bản sổ `SO-A-1`**; hai giá trị này áp dụng cho mọi dòng dưới đây. Cột nguồn giữ nguyên từng ô của bảng tại mục 5.1, còn hai cột cuối là phần người học lập.

| Mã dòng | `C` nguồn | `A` nguồn | `G` nguồn | Kết luận cờ | Ghi chú khoảng cách và lý do |
|---|---|---|---|---|---|
| `L01` | `1` | `1` | `—` | `DU_HAI_CO` | `C=1, A=1`; `G` không áp dụng |
| `L02` | `1` | `0` | `G2` | `CO_KHOANG_TRONG_CO` | `C=1, A=0`; giữ `G2` |
| `L03` | `1` | `0` | `G1` | `CO_KHOANG_TRONG_CO` | `C=1, A=0`; giữ `G1` |
| `L04` | `0` | `0` | `—` | `NGOAI_TAP_HOAN_THANH` | `C=0, A=0`; không suy ra điều gì ngoài bộ đề |
| `L05` | `0` | `1` | `—` | `MAU_THUAN_CO` | `C=0, A=1`; giữ nguyên cả hai cờ |
| `L06` | `1` | `?` | `?` | `THIEU_DU_KIEN` | `A=?`; không coi là `A=0`; `G` chưa xác định |
| `L07` | `1` | `0` | `G3` | `CO_KHOANG_TRONG_CO` | `C=1, A=0`; giữ `G3` |
| `L08` | `1` | `1` | `—` | `DU_HAI_CO` | `C=1, A=1`; `G` không áp dụng |
| `L09` | `1` | `0` | `?` | `CO_KHOANG_TRONG_CO` | `C=1, A=0`; khoảng cách chưa xác định |
| `L10` | `?` | `0` | `?` | `THIEU_DU_KIEN` | `C=?`; không suy ngược từ `A=0`; `G` chưa xác định |

Tập có khoảng trống cờ là `{L02, L03, L07, L09}`. Tập thiếu dữ kiện là `{L06, L10}`. Tập mâu thuẫn là `{L05}`. Hai dòng đủ hai cờ là `L01, L08`; một dòng ngoài tập hoàn thành là `L04`.

Kiểm tra độ phủ trên bảng học tập: `4 + 2 + 1 + 2 + 1 = 10` dòng. Đây chỉ là phép kiểm tra không bỏ sót hoặc đếm trùng dòng, không phải thống kê chuyên môn.

Chỉ so sánh được ba nhãn đã cho: `L03(G1) < L02(G2) < L07(G3)`. `L09` vẫn thuộc tập khoảng trống cờ nhưng không được đặt vào quan hệ này. Quan hệ so sánh không tạo ra lịch, hạn xử lý hoặc thứ tự thực hiện công việc.

Kết luận mẫu: “Trong DE-A có bốn dòng mang cặp cờ 1/0; một trong bốn dòng chưa có nhãn khoảng cách. Có hai dòng thiếu cờ và một dòng mâu thuẫn cần được giữ riêng trong bài đối chiếu. Bảng không cho phép kết luận về hoạt động hoặc nội dung ngoài lớp học.”

</details>

## 6. Ngoại lệ và lưu vết kết luận

### 6.1. Không có nhãn khác với nhãn không có xác nhận

Ở `L06`, người học không biết `A`; ở `L02`, đề đã cho `A=0`. Nếu gom hai dòng vào cùng tập chỉ vì đều chưa thấy `A=1`, sổ sẽ lẫn lộn giữa bằng chứng nguồn và phỏng đoán.

Cách ghi phù hợp là giữ `L06` trong tập thiếu dữ kiện, đồng thời ghi rõ lý do. Không điền cờ hộ người ra đề. Nếu đề không bổ sung gì, kết luận “chưa đủ dữ kiện” là một kết quả hợp lệ, không phải việc chưa làm xong.

### 6.2. Hai bản sao cùng khóa

Giả sử người ra đề đưa thêm một phiếu ngoại lệ có hai bản sao `DE-A/L02`:

- Bản thứ nhất: `C=1, A=0, G2`.
- Bản thứ hai: `C=1, A=1, G=—`.

Đây là **nhánh bài tập độc lập**, không cộng thêm vào bảng mười dòng ở mục 5. Hai bản sao xung đột, vì vậy kết luận cho khóa này trong nhánh ngoại lệ là `XUNG_DOT_NGUON`. Không lấy bản thứ hai chỉ vì trông có vẻ hoàn chỉnh hơn; cũng không giữ bản thứ nhất chỉ vì nó phù hợp với tiêu đề bài.

Để bài tập đi tiếp, người ra đề phải cấp một phiên bản nguồn rõ ràng. Người học không tự quyết định cờ đúng và không tìm chứng cứ ngoài lớp học.

### 6.3. Một phiên bản đề thay thế

Giả sử ở một nhánh độc lập khác, người ra đề công bố `DE-B`, xác định rõ đây là bản thay thế cho `DE-A` và chỉ đổi nhãn của `L06` thành `A=0, G=G2`. Người học có thể tạo **phiên bản sổ mới**, vẫn giữ sổ đã đối chiếu với `DE-A`.

Ví dụ dòng lưu vết:

| Đối tượng học tập | Bản trước | Bản sau | Căn cứ thay đổi |
|---|---|---|---|
| Kết luận `L06` | `DE-A`: thiếu dữ kiện | `DE-B`: có khoảng trống cờ, `G2` | Phiếu thay thế do người ra đề cấp |

Đây là thay đổi **nhãn bài tập**, không mô tả một sự kiện thực tế hay một bước bàn giao. Không viết “đã khắc phục” hoặc “đã bàn giao” để giải thích việc sửa sổ. Việc thay một nhãn không chứng minh có thay đổi nào bên ngoài bộ đề.

Trong nhánh `DE-B`, tập khoảng trống cờ có thêm `L06` so với nhánh `DE-A`; kết quả của hai phiên bản phải trình bày tách biệt, không cộng dồn thành một bộ mới.

### 6.4. Hoàn thành bài đối chiếu không phải đóng một sự cố thật

Một sổ học tập có thể được chấp nhận khi mọi dòng có vị trí rõ ràng và mọi điểm chưa biết được ghi đúng. Không bắt buộc biến mọi dòng thành `DU_HAI_CO`. Việc tô hết thành trạng thái thuận lợi sẽ làm mất giá trị của bài đối chiếu.

“Đã hoàn thành bài” chỉ có nghĩa đã áp dụng nhất quán quy tắc trên nguồn được cấp. Nó không chứng minh trạng thái vận hành, nội dung chuyên môn, bàn giao hay phục hồi của bất kỳ hệ thống thật nào.

## 7. Vai trò và quyền trong phạm vi lớp học

| Vai trò | Có thể làm với dữ liệu bài tập | Không được tự làm |
|---|---|---|
| Người ra đề | Cấp cờ, nhãn `G`, phiên bản nguồn và phiếu thay thế | Gọi dữ liệu giả lập là bằng chứng của cơ sở thật |
| Người học | Đọc bảng được giao, ghi kết luận, nêu thiếu hoặc mâu thuẫn | Tự thêm cờ, truy cập dữ liệu thật, thực hiện nghiệp vụ ngoài bài |
| Người soát bài | Đối chiếu sổ với đúng phiên bản đề, chỉ ra quy tắc bị áp dụng sai | Sửa nguồn để đáp án của người học thành đúng |
| Người duyệt học liệu | Xác nhận bài làm đáp ứng yêu cầu lớp học | Coi việc duyệt bài là xác nhận về kết quả hoặc hoạt động thực tế |

Quyền đọc bảng giả lập không tạo ra quyền xem dữ liệu người bệnh hoặc nội dung chuyên môn. Tương tự, quyền sửa lời giải không tạo ra quyền đổi các cờ nguồn. Tách hai quyền này giúp người học giải thích được nguồn của từng kết luận mà không cần dữ liệu cá nhân.

Về tài chính, không cờ nào trong bài xác định bên chịu viện phí, nghĩa vụ bảo hiểm hoặc tình trạng thu tiền. Nếu thiếu một bộ dữ kiện tài chính riêng thì phải ghi **ngoài phạm vi kết luận**, không coi “hoàn thành” là “đã thu tiền” hay “có xác nhận” là “được bảo hiểm chi trả”. Bài không thực hiện thanh toán hoặc điều chỉnh số tiền.

## 8. Tiêu chí chấp nhận sổ học tập

- Mỗi khóa nguồn hợp lệ xuất hiện đúng một lần trong sổ logic.
- Các giá trị `C`, `A`, `G` khớp nguyên vẹn với phiên bản đề được nêu.
- Dòng thiếu cờ, dòng mâu thuẫn và dòng có khoảng trống cờ không bị trộn lẫn.
- Dòng thiếu `G` không bị loại khỏi tập khoảng trống cờ nếu đã đủ `C=1, A=0`.
- Mọi quan hệ so sánh `G` đều dùng nhãn đã cấp và chỉ có ý nghĩa tương đối.
- Mỗi kết luận có lý do từ cờ nguồn; mỗi sửa đổi có căn cứ phiên bản.
- Sổ không chứa dữ liệu cá nhân, nội dung chuyên môn hoặc chỉ dẫn thực hiện nghiệp vụ ngoài lớp học.
- Kết luận cuối không khẳng định về hệ thống hay dịch vụ thật.

## Lỗi thường gặp và cách sửa

| Bẫy | Vì sao sai trong bài này | Cách sửa bài làm |
|---|---|---|
| Coi `A=?` là `A=0` | Làm mất khác biệt giữa chưa biết và giá trị đã cấp | Giữ `THIEU_DU_KIEN`, nêu cờ thiếu |
| Coi `A=1` là mọi việc đã xong | Vượt quá ý nghĩa nhãn xác nhận | Chỉ kết luận theo cặp cờ và phạm vi đề |
| Dùng `G3` để suy ra `C=1` | Nhãn khoảng cách không thay cờ nguồn | Không suy ngược; giữ phần chưa biết |
| Bỏ `L09` vì thiếu `G` | Lẫn phân loại cờ với so sánh khoảng cách | Giữ trong tập khoảng trống, đánh dấu `G` chưa biết |
| Sửa `0,1` thành `1,1` | Xóa mâu thuẫn do đề cố ý đưa vào | Giữ `MAU_THUAN_CO` và lý do |
| Tính trung bình `G1`, `G2`, `G3` | Các nhãn chỉ có thứ tự, không có khoảng cách số | Chỉ phát biểu quan hệ tương đối đã cho |
| Đổi nhãn `G` thành mức khẩn cấp | Đưa vào một quyết định không có trong dữ kiện | Chỉ trình bày theo mã dòng và ghi nhãn nguyên vẹn |
| Trộn `DE-A` với `DE-B` | Không còn xác định được kết luận dựa vào nguồn nào | Tách hai sổ và giữ liên hệ phiên bản thay thế |
| Chép thêm mã cá nhân cho dễ tra cứu | Không cần thiết, vượt khỏi dữ liệu lớp học | Chỉ dùng mã dòng vô danh đã cấp |
| Đánh dấu đóng hết để báo cáo đẹp | Che mất phần chưa biết và mâu thuẫn | Chấp nhận một sổ hoàn chỉnh vẫn có dòng chưa đủ dữ kiện |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ dùng dữ liệu do người ra đề cấp ngay trong từng bài. Không lấy cờ từ bài khác để bù ô chưa biết; sản phẩm nộp là bảng và lời giải lớp học, không phải thao tác trên hệ thống.

### Bài 1. Phân loại một bảng đóng

Dùng bộ đề `DE-C` dưới đây, độc lập với mọi nhánh ở trên. Không cộng các dòng này vào `DE-A` hoặc `DE-B`.

| Mã dòng | `C` | `A` | `G` |
|---|---|---|---|
| `Q01` | `1` | `0` | `G1` |
| `Q02` | `1` | `?` | `?` |
| `Q03` | `0` | `1` | `—` |
| `Q04` | `1` | `0` | `?` |
| `Q05` | `1` | `1` | `—` |

**Yêu cầu:**

1. Phân loại năm dòng theo bảng quyết định.
2. Nêu tập có khoảng trống cờ và tập thiếu dữ kiện.
3. Có so sánh được khoảng cách tương đối giữa `Q01` và `Q04` không? Vì sao?
4. Người học viết “`Q03` chắc đã hoàn thành vì có xác nhận”. Hãy sửa câu này.
5. Viết một kết luận không quá ba câu, chỉ dựa vào bộ đề.

<details>
<summary>Đáp án gợi ý Bài 1 — DE-C</summary>

1. `Q01`: `CO_KHOANG_TRONG_CO`, giữ `G1`; `Q02`: `THIEU_DU_KIEN`; `Q03`: `MAU_THUAN_CO`; `Q04`: `CO_KHOANG_TRONG_CO`, khoảng cách chưa xác định; `Q05`: `DU_HAI_CO`.
2. Tập khoảng trống cờ: `{Q01, Q04}`. Tập thiếu dữ kiện: `{Q02}`. `Q03` phải ở tập mâu thuẫn, không gộp vào hai tập này.
3. Không. `Q04` thiếu nhãn `G`; việc cả hai cùng có cặp cờ `1,0` không cho phép tự tạo quan hệ khoảng cách.
4. Câu phù hợp: “`Q03` có cặp cờ `C=0, A=1`, mâu thuẫn theo quy ước DE-C; giữ nguyên cờ và không suy ra hoàn thành.”
5. Kết luận mẫu: “DE-C có hai dòng mang cặp cờ 1/0, trong đó một dòng chưa có nhãn khoảng cách. Một dòng thiếu cờ, một dòng mâu thuẫn và một dòng đủ hai cờ. Kết luận chỉ áp dụng cho nhãn lớp học, không mô tả hoạt động thực tế.”

</details>

### Bài 2. Đối chiếu bản sao cùng khóa

Đầu vào do người ra đề cấp là bốn bản sao của bộ đề `DE-D`:

| Nhãn bản sao | Mã dòng | `C` | `A` | `G` |
|---|---|---|---|---|
| `P1` | `R01` | `1` | `0` | `G1` |
| `P2` | `R01` | `1` | `0` | `G1` |
| `P3` | `R02` | `1` | `0` | `G2` |
| `P4` | `R02` | `1` | `1` | `—` |

Yêu cầu: lập sổ logic theo khóa `(DE-D, mã dòng)`; nêu bản sao nào là căn cứ cho mỗi dòng; chỉ rõ kết luận cờ hoặc lý do chưa áp dụng bảng quyết định. Viết một câu giải thích vì sao không được đếm cả bốn bản sao thành bốn dòng logic.

<details>
<summary>Đáp án gợi ý Bài 2 — DE-D</summary>

| Khóa nguồn | Căn cứ | Kết luận trong sổ | Giải thích |
|---|---|---|---|
| `DE-D/R01` | `P1`, `P2` cùng `1,0,G1` | `CO_KHOANG_TRONG_CO`, giữ `G1` | Hai bản sao giống nhau nên chỉ có một dòng logic, ghi đủ hai nhãn bản sao |
| `DE-D/R02` | `P3`: `1,0,G2`; `P4`: `1,1,—` | `XUNG_DOT_NGUON`; chưa xác định ghi chú khoảng cách thống nhất | Cờ nguồn khác nhau nên quy tắc xung đột áp dụng trước bảng quyết định; giữ cả hai bản sao, không chọn một bản |

Bốn bản sao chỉ đại diện hai khóa logic. Đếm theo bản sao sẽ vừa đếm trùng `R01`, vừa che xung đột ở `R02`. Không đưa `R02` vào tập khoảng trống cờ hay tập đủ hai cờ cho đến khi đề có nguồn thay thế rõ ràng; không tự tìm nguồn ngoài bài.

</details>

### Bài 3. Tách kết luận cờ khỏi so sánh nhãn khoảng cách

Đầu vào là bộ đề độc lập `DE-E`:

| Mã dòng | `C` | `A` | `G` |
|---|---|---|---|
| `T01` | `1` | `0` | `G2` |
| `T02` | `1` | `0` | `?` |
| `T03` | `1` | `0` | `G1` |
| `T04` | `?` | `0` | `G3` |

Yêu cầu: lập bảng kết luận theo thứ tự mã dòng; viết tập khoảng trống cờ và quan hệ so sánh `G` duy nhất có đủ căn cứ. Sửa nhận xét “T04 có khoảng cách lớn nhất nên đưa vào tập khoảng trống cờ và đặt đầu danh sách xử lý”. Đáp án phải giữ nguyên `G3` được cấp mà không dùng nó để suy ngược cờ.

<details>
<summary>Đáp án gợi ý Bài 3 — DE-E</summary>

| Mã dòng | Kết luận cờ | Ghi chú khoảng cách |
|---|---|---|
| `T01` | `CO_KHOANG_TRONG_CO`, vì `C=1, A=0` | Giữ `G2` |
| `T02` | `CO_KHOANG_TRONG_CO`, vì `C=1, A=0` | Chưa xác định do `G=?` |
| `T03` | `CO_KHOANG_TRONG_CO`, vì `C=1, A=0` | Giữ `G1` |
| `T04` | `THIEU_DU_KIEN`, vì `C=?` | Lưu `G3` nguồn; không đưa vào phép so sánh dành cho dòng có `C=1, A=0` |

Tập khoảng trống cờ là `{T01, T02, T03}`. Quan hệ có đủ căn cứ là `T03(G1) < T01(G2)`; `T02` thiếu `G`, còn `T04` thiếu cờ. Câu sửa: “T04 có nhãn nguồn G3 nhưng chưa đủ cờ để phân loại khoảng trống; không suy ra thứ tự xử lý nào”. Lưu nhãn nguồn khác với được phép dùng nhãn ấy cho mọi phép so sánh.

</details>

### Bài 4. Thiết kế sổ và tiêu chí chấp nhận cho nguồn thay thế

Người ra đề cấp hai phiên bản độc lập với các bài trước; `DE-F2` được xác định rõ là bản thay thế `DE-F1`:

| Phiên bản đề | Mã dòng | `C` | `A` | `G` |
|---|---|---|---|---|
| `DE-F1` | `U01` | `1` | `?` | `?` |
| `DE-F1` | `U02` | `1` | `1` | `—` |
| `DE-F2` | `U01` | `1` | `0` | `G2` |
| `DE-F2` | `U02` | `1` | `1` | `—` |

Yêu cầu: thiết kế hai sổ `SO-F1` và `SO-F2`, mỗi sổ giữ phiên bản đề, mã dòng, ba giá trị nguồn, kết luận và lý do; thêm một dòng lưu vết phần thay đổi. Viết hai tiêu chí Given–When–Then để người soát bài kiểm tra rằng không sửa ngược nguồn và không cộng hai phiên bản thành một tập. Kết luận phải nêu rõ đổi nhãn bài tập không chứng minh thay đổi hoạt động thực tế.

<details>
<summary>Đáp án gợi ý Bài 4 — DE-F1 và DE-F2</summary>

| Sổ | Nguồn | Mã dòng | `C` | `A` | `G` | Kết luận và lý do |
|---|---|---|---|---|---|---|
| `SO-F1` | `DE-F1` | `U01` | `1` | `?` | `?` | `THIEU_DU_KIEN`: thiếu cờ `A`; khoảng cách chưa xác định |
| `SO-F1` | `DE-F1` | `U02` | `1` | `1` | `—` | `DU_HAI_CO`: đủ cặp `1,1`; `G` không áp dụng |
| `SO-F2` | `DE-F2` | `U01` | `1` | `0` | `G2` | `CO_KHOANG_TRONG_CO`: cặp `1,0`; giữ `G2` |
| `SO-F2` | `DE-F2` | `U02` | `1` | `1` | `—` | `DU_HAI_CO`: đủ cặp `1,1`; `G` không áp dụng |

Dòng lưu vết: `U01 | SO-F1/DE-F1: THIEU_DU_KIEN | SO-F2/DE-F2: CO_KHOANG_TRONG_CO, G2 | căn cứ: bản thay thế do người ra đề cấp`. `U02` không đổi cờ nhưng vẫn có dòng trong sổ mới để kiểm tra độ phủ nguồn mới.

- **Given** `SO-F1` dựa trên `DE-F1` có `A=?` ở `U01`, **When** người học lập `SO-F2` theo `DE-F2`, **Then** `SO-F1` và ba giá trị nguồn của nó vẫn giữ nguyên; kết luận mới chỉ nằm ở sổ gắn với `DE-F2`. Điều này ngăn việc viết đè khiến mất căn cứ cũ.
- **Given** hai đề mỗi đề có hai mã dòng, **When** người soát bài đọc tập khoảng trống cờ, **Then** tập của `DE-F1` là rỗng, tập của `DE-F2` là `{U01}`; không tạo một tập bốn dòng logic dùng chung phiên bản. Điều này giữ đơn vị đối chiếu đúng với khóa đã định nghĩa.

Kết luận: Nhãn mới làm thay đổi lời giải cho `U01` trong `DE-F2`, không thay đổi lời giải đã lưu cho `DE-F1`. Sổ không chứng minh hoạt động, bàn giao hoặc phục hồi thực tế nào.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn không thể thay cho cờ `C` trong bài?
2. Điểm khác nhau giữa `A=0` và `A=?` là gì?
3. Một dòng có `C=1, A=0, G=?` thiếu toàn bộ khả năng kết luận hay chỉ thiếu một phần?
4. Vì sao `G3` không cho phép quyết định dòng nào cần xử lý trước?
5. Hai bản sao cùng khóa khác cờ phải được ghi nhận thế nào?
6. Khi nào một bài đối chiếu được xem là hoàn thành dù vẫn còn dòng thiếu dữ kiện?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Lịch hẹn là loại đối tượng khác; đề chỉ cho phép dùng cờ `C` đã cấp để phân loại hoàn thành.
2. `0` là giá trị nhãn đã được cấp, còn `?` là không biết giá trị. Cả hai đều không cho phép suy luận về hoạt động ngoài bộ đề.
3. Vẫn đủ phân loại `CO_KHOANG_TRONG_CO`; chỉ chưa thể đặt dòng vào quan hệ khoảng cách tương đối.
4. `G` chỉ là nhãn lịch sử tương đối, không chứa quy tắc ưu tiên, mức khẩn cấp, thời hạn hay thông tin chăm sóc.
5. Gắn `XUNG_DOT_NGUON`, giữ các bản sao để giải thích, không tự chọn một bản làm đúng.
6. Khi đã đối chiếu đủ dòng, áp dụng đúng quy tắc, chỉ rõ phần chưa biết, giữ nguồn và phiên bản; không cần ép mọi dòng thành đủ hai cờ.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi chỉ dùng cờ và nhãn do người ra đề cấp.
- [ ] Tôi không dùng nhãn RIS/PACS để suy ra hoạt động bên trong.
- [ ] Tôi không nhập nhằng hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả.
- [ ] Tôi giữ riêng giá trị `0`, giá trị `?` và xung đột nguồn.
- [ ] Tôi phân biệt kết luận cờ với khả năng so sánh `G`.
- [ ] Tôi không đổi nhãn khoảng cách thành thời lượng, hạn xử lý hoặc mức ưu tiên.
- [ ] Tôi giữ phiên bản nguồn và căn cứ thay đổi kết luận.
- [ ] Tôi không thêm dữ liệu cá nhân, nội dung chuyên môn, hướng dẫn bàn giao hoặc giao dịch tiền.
- [ ] Tôi không dùng kết quả bài học để khẳng định trạng thái vận hành hoặc chăm sóc thật.

**Kết luận:** Giá trị của bài phân tích không nằm ở việc biến mọi dòng thành “đã xong”, mà ở khả năng nói đúng điều bộ cờ cho phép và giữ rõ điều bộ cờ chưa cho biết. Trong phạm vi niêm phong này, sản phẩm là một sổ đối chiếu lớp học có nguồn và phiên bản, không phải quyết định hay hướng dẫn vận hành hệ thống RIS/PACS.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây chỉ làm cơ sở tra cứu cho bảng giả lập, chú thích chất lượng dữ liệu và truy nguyên phiên bản. Chúng không định nghĩa ý nghĩa của RIS/PACS trong bài; các cờ `C`, `A`, `G` và bảng quyết định là quy ước do người ra đề đặt, không phải chuẩn ngành hay chỉ dẫn áp dụng vào hệ thống thật.

1. [W3C — Model for Tabular Data and Metadata on the Web](https://www.w3.org/TR/tabular-data-model/). Tra mục 4 về bảng, dòng, cột và ô để kiểm tra cấu trúc sổ có giữ riêng dữ kiện nguồn và chú thích hay không; không dùng để suy diễn giá trị ô chưa biết.
2. [W3C — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/). Tra mục 5.2 về quan hệ dẫn xuất và bản sửa đổi để phân biệt sổ dựa trên đề cũ với sổ dựa trên đề thay thế; chỉ tham chiếu khái niệm truy nguyên, không triển khai kỹ thuật.
3. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/). Tài liệu Working Group Note; tra phần chú thích chất lượng và nguồn gốc chú thích để diễn đạt thiếu dữ kiện hoặc xung đột có căn cứ. Không coi nhãn lớp học là kết luận về chất lượng chuyên môn hoặc trạng thái dịch vụ thật.
