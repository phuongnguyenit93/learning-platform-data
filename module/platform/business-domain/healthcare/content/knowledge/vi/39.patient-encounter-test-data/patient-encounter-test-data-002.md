# Bộ người bệnh cùng tên, dùng chung số điện thoại và đổi giấy tờ

> **Trọng tâm:** Nhãn giống nhau chỉ tạo một tình huống cần xem xét. Trong bộ đề này, kết luận NB01 và NB02 cùng định danh đã được fixture xác nhận độc lập và có phê duyệt thủ công được cấp sẵn. NB03 có nhãn trùng nhưng khác định danh, tuyệt đối không được gộp vào nhóm đó.

## Mục tiêu học tập

Sau khi làm bài, người học có thể:

- Phân biệt nhãn hiển thị, mã liên hệ, dòng phiên bản giấy tờ giả lập và kết luận định danh do fixture cấp.
- Lập ba quyết định đúng: NB01–NB02 chỉ gộp khi đủ xác minh và phê duyệt; NB01–NB03 không gộp; NB02–NB03 không gộp.
- Giữ nguyên nguồn của LK7/K1 tại NB01, LK2/K0 và một khoản 100000 điểm độc lập tại NB02 qua mọi bước.
- Chứng minh khung nhìn gộp không nhân đôi lượt khám, kết quả hoặc điểm; khi tách, các liên kết gốc được khôi phục đúng.
- Nêu rõ người được xem, đề xuất, duyệt và thực hiện thay đổi trong mô hình phân quyền của bài.

## 1. Phạm vi bộ dữ liệu

Bài này xây dựng bộ dữ liệu giấy để kiểm chứng **liên kết hồ sơ người bệnh trong nghiệp vụ vận hành**, không hướng dẫn nhận diện một người thật. Người học phân tích dữ liệu giả lập, ghi quyết định trên bảng và đối chiếu trạng thái trước, sau gộp, sau tách. Không cần phần mềm, tài khoản hay kết nối đến hệ thống bên ngoài.

Cụm “cùng tên, dùng chung số điện thoại và đổi giấy tờ” trong tiêu đề được biểu diễn hoàn toàn bằng **nhãn hiển thị, mã liên hệ kín và mã phiên bản kín**. Không điền tên thật, số điện thoại, số giấy tờ, ảnh, địa chỉ hoặc dữ liệu cá nhân thật. Không tra cứu hồ sơ công khai để thử xác minh, không tạo quy trình so khớp người thật.

“Fixture” ở đây là bộ dữ kiện cố định do đề bài cấp, kèm kết luận và quyền thực hiện mô phỏng. Người học không tự chế thêm bằng chứng hay ký thay người duyệt. Các quy ước trong bài là thiết kế kiểm thử lớp học, không phải thủ tục xác minh danh tính của một cơ sở y tế thực tế.

Các mã lịch LH7, YC1, YC2 và M1 thuộc nhánh lịch riêng của bối cảnh thực hành chung, không được đưa vào ca định danh này để phát sinh thêm lịch hay lượt khám. Bài giữ trọng tâm ở NB01/NB02/NB03 và các liên kết nguồn đã cấp.

## 2. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Bản ghi nguồn NB01, NB02 hoặc NB03 | Một bản ghi chắc chắn tương ứng một người khác biệt |
| Nhãn hiển thị | Chuỗi HT-A dùng trên thẻ giấy | Trùng nhãn đồng nghĩa cùng định danh |
| Mã liên hệ | LL-A hoặc LL-B, không có nội dung liên hệ | Mã liên hệ là bằng chứng quyết định để gộp |
| Phiên bản giấy tờ giả lập | GT0 và GT1 trong dòng phiên bản được cấp sẵn | Quy tắc đọc, xác thực hay đối chiếu giấy tờ thật |
| Lịch hẹn | Đối tượng ghi nhận việc dự kiến sử dụng một khoảng lịch; không có bản ghi lịch hẹn được giao trong bộ này | LK7 hoặc LK2 là mã lịch hẹn |
| Lượt khám | LK7 hoặc LK2, chỉ xét liên kết hành chính với hồ sơ nguồn | Hai lượt của cùng định danh phải hợp nhất thành một lượt |
| Chỉ định dịch vụ | Đối tượng riêng; bộ này không cấp bản ghi chỉ định | K1 hoặc K0 tự động là một chỉ định |
| Kết quả | K1 và K0 là mã đối tượng kín, không có nội dung chuyên môn | Gộp hồ sơ cho phép sửa, hợp nhất hoặc suy diễn nội dung kết quả |
| Điểm mô phỏng | Một khoản độc lập 100000 điểm gắn nguồn NB02 | Đây là tiền, đơn giá, quyền lợi bảo hiểm hoặc lời khuyên tài chính |

Trong bài, LK7 liên kết K1 và LK2 liên kết K0 chỉ để quan sát tính toàn vẹn tham chiếu. Không gán loại xét nghiệm, chẩn đoán, thuốc, kho cấp phát hoặc quy trình chuyên môn cho các mã này. Không suy ra phạm vi truy cập từ ký hiệu K1, K0 hay bất kỳ mã kín nào khác.

## 3. Dữ kiện cố định trước khi thao tác

### 3.1. Ba thẻ hồ sơ nguồn

| Hồ sơ nguồn | Nhãn hiển thị | Mã liên hệ kín | Dấu vết phiên bản tại nguồn | Kết luận định danh do fixture cấp |
|---|---|---|---|---|
| NB01 | HT-A | LL-A | Tham chiếu lịch sử GT0 | Cùng định danh với NB02, đã được xác minh độc lập |
| NB02 | HT-A | LL-B | Tham chiếu GT1 | Cùng định danh với NB01, đã được xác minh độc lập |
| NB03 | HT-A | LL-A | Không thuộc dòng GT0 → GT1 được cấp cho NB01/NB02 | Khác định danh với NB01 và NB02; không được gộp |

Hai điểm cố ý đặt cạnh nhau:

1. **NB01 và NB02 có mã liên hệ khác nhau nhưng cùng định danh đã được xác nhận.** Không được bác bỏ kết luận đã cấp chỉ vì LL-A khác LL-B.
2. **NB03 trùng HT-A và LL-A với NB01 nhưng khác định danh.** Không được dùng sự trùng nhãn để vượt qua kết luận “không gộp”. NB03 cũng không được nhập vào NB02 thông qua nhóm gộp NB01/NB02.

HT-A không phải tên người; LL-A và LL-B không phải số điện thoại được che một phần. Chúng là nhãn bất kỳ trên phiếu giấy. Việc nhiều thẻ cùng tham chiếu LL-A không biểu thị sự đồng ý chia sẻ thông tin hay quyền đại diện.

### 3.2. Dòng phiên bản GT0 → GT1

Fixture đã cấp dòng phiên bản được phê duyệt **GT0 → GT1** cho cùng định danh của NB01/NB02. GT0 là tham chiếu lịch sử; GT1 là phiên bản kế tiếp trong phạm vi mô phỏng này.

- Không xóa dấu vết GT0 để làm cho hai thẻ “trông giống nhau”.
- Không sửa tham chiếu nguồn NB01 thành GT1 nhằm giả tạo bằng chứng ban đầu.
- Không cấp GT1 cho NB03 vì NB03 có cùng nhãn hiển thị.
- Không dùng riêng sự xuất hiện GT0/GT1 để tự kết luận hai hồ sơ cùng định danh. Kết luận ấy đến từ xác minh độc lập đã cấp trong fixture.
- Một dòng phiên bản được hai thẻ tham chiếu không trở thành hai sự kiện thay đổi giấy tờ khác nhau.

Bài không cung cấp số giấy tờ, cơ quan cấp, phương pháp kiểm tra hay cách truy vấn dữ liệu thật. Khi phiếu bài tập không có xác nhận cần thiết, trạng thái đúng là “chờ dữ kiện/duyệt”, không phải tự đi tìm dữ liệu bên ngoài.

### 3.3. Liên kết nguồn và khoản điểm độc lập

| Mã đối tượng | Loại | Liên kết nguồn phải giữ | Dữ kiện dùng để kiểm chứng |
|---|---|---|---|
| LK7 | Lượt khám | NB01 | Liên kết K1 |
| K1 | Kết quả kín | LK7, nguồn NB01 | Chỉ có một đối tượng K1 trong fixture |
| LK2 | Lượt khám | NB02 | Liên kết K0 |
| K0 | Kết quả kín | LK2, nguồn NB02 | Chỉ có một đối tượng K0 trong fixture |
| Đ-NB02 | Khoản điểm mô phỏng độc lập | NB02 | 100000 điểm, ghi nhận đúng một lần |

Đ-NB02 chỉ là nhãn để gọi khoản độc lập được đề bài cấp. **100000 điểm là đơn vị không quy đổi**, không phải VND hay loại tiền nào khác, không đại diện giá dịch vụ và không dùng để tư vấn tài chính, pháp lý hoặc y tế. Không phân bổ khoản này sang NB01 hay NB03. Không cộng với dữ liệu của một ca học khác.

Fixture không cấp bên thanh toán, bên chịu trách nhiệm hay tỷ lệ chi trả. Vì vậy người học chỉ được kiểm chứng **giữ nguyên liên kết và không nhân đôi điểm**, không tự xác định phần viện phí người bệnh, cơ sở hoặc bên bảo hiểm phải chịu. Nếu một yêu cầu mở rộng cần các phần đó, phải có bảng phân bổ giả lập riêng được cấp trước; gộp hồ sơ không tạo ra bảng phân bổ.

NB03 không được cấp các đối tượng LK7, LK2, K1, K0 hoặc Đ-NB02. Điều này chỉ mô tả giới hạn bộ đề, không phải nhận định về lịch sử nghiệp vụ của một người thật.

## 4. Thiết kế bảng quyết định, không thiết kế máy so khớp

Người học xử lý ba cặp hồ sơ trên giấy. Không viết thuật toán tìm người, không đặt ngưỡng tự gộp theo tên hoặc liên hệ.

| Cặp được xem xét | Dấu hiệu dễ gây nhầm | Dữ kiện quyết định đã cấp | Quyết định hợp lệ |
|---|---|---|---|
| NB01 – NB02 | Cùng HT-A nhưng khác LL-A/LL-B | Cùng định danh đã xác minh độc lập; chung dòng GT0 → GT1 được duyệt | Chỉ thực hiện gộp khi phê duyệt thủ công đúng cặp đã được cấp |
| NB01 – NB03 | Cùng HT-A và LL-A | Khác định danh | Không gộp |
| NB02 – NB03 | Cùng HT-A; NB03 có liên hệ trùng với NB01 | Khác định danh; NB03 không thuộc dòng phiên bản đã cấp | Không gộp, kể cả qua nhóm NB01/NB02 |

Kết luận cùng định danh và quyền thực hiện gộp là hai điều kiện riêng:

- **Xác minh độc lập được cấp:** cho biết đề bài khẳng định điều gì về NB01/NB02.
- **Phê duyệt thủ công được cấp:** cho biết việc gộp đúng cặp đó có được thực hiện trong lượt thử hay chưa.

Nếu thiếu phê duyệt, không được tạo bản gộp dù kết luận cùng định danh đã có. Nếu có một phiếu ghi nhầm cặp NB01–NB03, không được thực hiện vì nó mâu thuẫn dữ kiện “khác định danh”; cần dừng để người cấp đề sửa tình huống. Người học không tự sửa nội dung xác minh hoặc mở rộng phê duyệt sang NB03.

### Luồng đối chiếu trên phiếu giấy

Sơ đồ biểu diễn việc đọc kết luận và phê duyệt có sẵn, không phải máy so khớp danh tính. Mỗi nhánh bắt đầu từ một bản chụp dữ kiện độc lập.

```mermaid
flowchart TD
    A["Bản chụp thẻ nguồn và liên kết gốc"] --> B["Đọc kết luận định danh do đề cấp"]
    B --> C{"Kết luận cho cặp đang xét?"}
    C -->|Khác định danh| D["Không gộp NB03 với NB01 hoặc NB02"]
    C -->|Chưa có kết luận| E["Chờ người cấp đề bổ sung dữ kiện"]
    C -->|Cùng định danh NB01 và NB02| F{"Có phê duyệt đúng cặp?"}
    F -->|Chưa có| G["Chờ phê duyệt và giữ bảng nguồn"]
    F -->|Đã có| H["Lập GR-A chỉ gồm NB01 và NB02"]
    H --> I["Đối chiếu nguồn, phiên bản, số đếm và phiếu quyền"]
    I --> J{"Nhánh khôi phục được cấp phép?"}
    J -->|Không| K["Giữ trạng thái sau gộp đã đối chiếu"]
    J -->|Có| L["Khôi phục liên kết gốc và giữ dấu vết"]
```

Nếu phiếu phê duyệt mâu thuẫn kết luận khác định danh, dùng nhánh dừng ở bảng quyết định, không coi phê duyệt là cách bỏ qua dữ kiện. Không có bước tra cứu hoặc thử trên hệ thống thật.

## 5. Biểu diễn gộp mà vẫn giữ nguồn

### 5.1. Ba lớp cần theo dõi

1. **Lớp bản ghi nguồn:** NB01, NB02, NB03 và các liên kết tại mục 3.3. Lớp này không bị ghi đè để phục vụ trình bày.
2. **Lớp quan hệ đã duyệt:** một sự kiện gộp mô phỏng liên kết NB01 với NB02, dẫn chiếu xác minh và phê duyệt do đề bài cấp.
3. **Lớp khung nhìn tổng hợp:** thẻ GR-A hiển thị các đối tượng thuộc hai nguồn đã duyệt, kèm nhãn nguồn của từng đối tượng. GR-A không phải một người bệnh mới hoặc một lượt khám mới.

Quy ước GR-A là nhãn trình bày của bài, không thay thế mã NB01/NB02 trong dấu vết nguồn. Một cách ghi phiếu sau gộp:

```text
GR-A: khung nhìn đã gộp theo phê duyệt NB01 + NB02
  NB01 -> LK7 -> K1
  NB02 -> LK2 -> K0
  NB02 -> Đ-NB02: 100000 điểm, độc lập, một lần

NB03: ngoài GR-A
  Không nhận LK7, LK2, K1, K0 hoặc Đ-NB02 từ thao tác này

Dòng phiên bản đã cấp cho định danh NB01/NB02: GT0 -> GT1
Nguồn NB01 vẫn giữ tham chiếu lịch sử GT0
Nguồn NB02 vẫn giữ tham chiếu GT1
```

Khung nhìn có thể cho phép tìm thấy LK7 và LK2 từ GR-A theo quyền được cấp trong bài. Điều đó không có nghĩa LK7 đổi nguồn sang NB02 hoặc LK2 đổi nguồn sang NB01. Người học phải ghi được cả “đang xem qua GR-A” và “đối tượng có nguồn nào”.

### 5.2. Các số đếm bất biến

Chỉ đếm các đối tượng được cấp trong bộ đề này:

| Chỉ số kiểm chứng | Trước gộp | Sau gộp đúng | Sau tách khôi phục |
|---|---:|---:|---:|
| Bản ghi nguồn NB01/NB02/NB03 | 3 | 3 | 3 |
| Lượt khám phân biệt trong fixture | 2 | 2 | 2 |
| Kết quả phân biệt trong fixture | 2 | 2 | 2 |
| Khoản điểm độc lập Đ-NB02 | 1 | 1 | 1 |
| Giá trị Đ-NB02 | 100000 điểm | 100000 điểm | 100000 điểm |
| Số lần tham chiếu nguồn của LK7 bị thay sang NB02/NB03 | 0 | 0 | 0 |
| Số lần tham chiếu nguồn của LK2 bị thay sang NB01/NB03 | 0 | 0 | 0 |

Không cộng số đếm của thẻ nguồn với số đếm trên GR-A. Đó là hai cách nhìn cùng các đối tượng, không phải các lượt phát sinh mới. Hai kết quả có mã K1 và K0 vẫn là hai đối tượng khác nhau, không phải bản trùng chỉ vì các nguồn đã được xác nhận cùng định danh.

## 6. Sản phẩm mẫu: kịch bản giấy từ trước gộp đến khôi phục

### Bước A. Lập ảnh chụp trạng thái ban đầu

Chép ba thẻ hồ sơ nguồn và năm dòng đối tượng ở mục 3.3 vào bảng làm bài. Kiểm tra có đúng LK7/K1 ở NB01, LK2/K0 và Đ-NB02 ở NB02. Đánh dấu GT0 → GT1 là dòng phiên bản đã cấp; không tạo dữ liệu giấy tờ mới.

**Điều kiện đạt:** bảng nguồn đúng hoàn toàn, chưa có GR-A, NB03 chưa nhận đối tượng của hai nguồn kia.

### Bước B. Xem xét theo đúng dữ kiện

Điền bảng quyết định cho ba cặp ở mục 4. Phiếu xác minh độc lập và phê duyệt thủ công cho NB01/NB02 là đầu vào do đề bài cấp, không phải kết quả người học tự tạo từ HT-A, LL-A hoặc LL-B.

**Điều kiện đạt:** chỉ NB01/NB02 đủ điều kiện gộp trong lượt có phê duyệt. NB03 bị loại rõ ràng, không ở trạng thái “có thể gộp tự động sau”.

### Bước C. Ghi sự kiện gộp mô phỏng

Trên phiếu sự kiện, ghi tối thiểu:

- Cặp nguồn: NB01, NB02; đối tượng ngoài phạm vi: NB03.
- Tham chiếu xác minh độc lập và phê duyệt đúng cặp đã được cấp.
- Vai trò đề xuất, vai trò duyệt và vai trò thực hiện trong lớp học.
- Trạng thái trước và sau: từ hai thẻ nguồn rời sang khung nhìn GR-A có hai thành viên.
- Liên kết nguồn, hai kết quả và khoản điểm phải giữ nguyên.

Không ghi GT1 là một kết quả mới và không tạo thêm Đ-NB02 khi lập GR-A.

**Điều kiện đạt:** mỗi đối tượng xuất hiện đúng một lần khi đếm theo mã phân biệt; nguồn không đổi; phê duyệt không bao trùm NB03.

### Bước D. Kiểm chứng truy cập sau gộp

Dùng phiếu vai trò tại mục 7 để kiểm tra người chỉ được xem NB01 không tự động thấy dữ liệu nguồn NB02 do có GR-A. Không đưa nội dung K1/K0 vào phiếu; chỉ dùng quyền nhìn thấy mã đối tượng để đối chiếu.

**Điều kiện đạt:** truy cập tuân theo phạm vi được cấp trên phiếu. Gộp hồ sơ không đồng thời cấp thêm quyền.

### Bước E. Kiểm chứng tách/khôi phục

Trong nhánh thử khôi phục đã được người cấp đề cho phép, đánh dấu sự kiện gộp không còn hiệu lực đối với khung nhìn hiện tại; giữ lại sự kiện và lý do để truy vết. Không xóa lịch sử gộp để làm như chưa từng xảy ra.

Khôi phục trình bày theo nguồn:

```text
NB01 -> LK7 -> K1
NB02 -> LK2 -> K0
NB02 -> Đ-NB02: 100000 điểm, độc lập, một lần
NB03 -> không nhận liên kết từ ca gộp
GR-A -> không còn là khung nhìn gộp đang hiệu lực
```

Tách trong bài là kiểm chứng khả năng khôi phục liên kết tổng hợp; không tự phủ nhận kết luận định danh đã cấp và không xóa dòng GT0 → GT1. NB01 vẫn giữ tham chiếu lịch sử GT0, NB02 giữ tham chiếu GT1. Nếu muốn thay đổi kết luận xác minh, đó là một tình huống mới cần dữ kiện và phê duyệt riêng, ngoài phạm vi bài này.

**Điều kiện đạt:** bảng nguồn trở lại đúng như bước A; có dấu vết gộp và khôi phục; số đối tượng và Đ-NB02 không thay đổi. Lượt thử không có yêu cầu khôi phục được phép thì dừng ở trạng thái sau gộp, không tự tách.

### Sản phẩm đã điền và điều kiện nghiệm thu

**Đầu vào của ca mẫu:** nguyên bộ thẻ ở mục 3; xác minh độc lập và phê duyệt thủ công đúng NB01/NB02 đã được cấp; nhánh khôi phục cũng được phép. Không dùng biến thể thiếu phê duyệt của TC02 để thay đầu vào ca này.

Hai dòng sau là phiếu sự kiện đã điền theo nhánh hợp lệ; các tham chiếu xác minh/phê duyệt đều chỉ trỏ đến phiếu kín có sẵn trong đề, không do người học tự ký tạo:

| Phiếu sự kiện | Căn cứ và vai trò mô phỏng | Chuyển trạng thái đã ghi | Dấu vết và đối tượng giữ nguyên |
|---|---|---|---|
| Gộp được phép | Phiếu xác minh và phê duyệt NB01/NB02 đã cấp; người lập đề xuất, người duyệt, người thực hiện đúng phạm vi phiếu lớp học | Chưa có GR-A → GR-A có đúng NB01 và NB02; NB03 ngoài nhóm | NB01 → LK7 → K1; NB02 → LK2 → K0; Đ-NB02 tại NB02 một lần 100000 điểm; GT0 → GT1 và tham chiếu tại hai nguồn không đổi |
| Khôi phục được phép | Phiếu cho phép nhánh khôi phục đã cấp; người thực hiện mô phỏng theo đúng nhánh | GR-A có hiệu lực → GR-A không còn là khung nhìn gộp hiện hành; bảng nguồn trở về bước A | Giữ phiếu gộp và phiếu khôi phục để giải thích quá trình; giữ LK7/K1, LK2/K0, Đ-NB02 và dòng phiên bản như trước gộp |

Các mã trong hai khối trạng thái ở mục 5.1 và bước E là **bảng liên kết đầu ra hoàn chỉnh** tương ứng với hai dòng sự kiện trên. Mọi số đếm phải khớp bảng bất biến ở mục 5.2; phiếu quyền ở mục 7 không thay đổi. Phiếu sự kiện không chứa nội dung K1/K0 hoặc giấy tờ thật.

**Bốn lựa chọn thiết kế và lý do:**

1. **Tách kết luận định danh khỏi phê duyệt thao tác:** NB01/NB02 đã cùng định danh vẫn có thể ở trạng thái chờ, vì kết luận không tự cấp quyền thực hiện gộp.
2. **Dùng khung nhìn thay cho ghi đè nguồn:** GR-A giúp trình bày hai nguồn mà LK7/K1 và LK2/K0 vẫn có đường trở về nguồn ban đầu, cần cho nhánh khôi phục.
3. **Tách dòng phiên bản khỏi đối tượng nghiệp vụ:** GT0 → GT1 không tạo K1/K0 mới và không làm Đ-NB02 tăng; nhờ vậy có thể đối chiếu độc lập lịch sử phiên bản với số đối tượng.
4. **Giữ dấu vết khi kết thúc quan hệ tổng hợp:** trạng thái hiện hành sau khôi phục khác trạng thái sau gộp nhưng người đối chiếu vẫn giải thích được cả hai; không sửa kết luận định danh hoặc mở rộng phiếu quyền.

| Tiêu chí | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC01 | Đủ đầu vào ca mẫu NB01/NB02 | Lập và đối chiếu GR-A | Đúng hai thành viên; hai lượt, hai kết quả và một khoản 100000 điểm; mỗi đối tượng giữ nguồn |
| AC02 | NB03 khác định danh nhưng trùng HT-A/LL-A | Có đề xuất đưa NB03 vào nhóm | Ghi không gộp; không thêm thành viên, không chuyển đối tượng; chỉ ra kết luận fixture làm căn cứ |
| AC03 | Lượt thử độc lập chỉ có xác minh NB01/NB02, chưa cấp phê duyệt | Đối chiếu điều kiện thực hiện | Ghi chờ phê duyệt, không lập GR-A hiệu lực; toàn bộ bảng nguồn giữ nguyên |
| AC04 | Ca mẫu đã gộp và nhánh khôi phục được phép | Đối chiếu phiếu khôi phục | Bảng nguồn đúng bước A; GR-A hết hiệu lực hiện hành; giữ hai sự kiện và GT0 → GT1; không nhân bản điểm/kết quả |
| AC05 | Phiếu người xem chỉ cấp NB01, LK7, K1 | Đọc phiếu trình bày sau gộp | Tập mã được thấy vẫn chỉ như phiếu đã cấp; không thêm NB02, LK2, K0 hay Đ-NB02 |

Nếu xuất hiện một phê duyệt ghi NB01/NB03, kết quả mẫu là **dừng vì mâu thuẫn đề** và để người cấp đề sửa, không sửa định danh hay thực hiện gộp. Đây là nhánh ngoại lệ khác với chờ thiếu phê duyệt; cả hai đều không tạo GR-A mới.

## 7. Phân quyền trong mô hình lớp học

Các vai trò dưới đây là quy ước thiết kế phiếu kiểm chứng, không mô tả chức danh hoặc quyền mặc định của một cơ sở thực.

| Vai trò | Được làm trong bài | Giới hạn |
|---|---|---|
| Người xem có phạm vi NB01 | Xem các nhãn được cấp của NB01, LK7, K1 | Không tự xem NB02, LK2, K0, Đ-NB02 chỉ vì hồ sơ đã gộp |
| Người lập đề xuất | Ghi cặp cần xem xét, dẫn chiếu dữ kiện đã cấp | Không tự xác minh người thật, không tự duyệt gộp |
| Người duyệt mô phỏng | Đối chiếu đề xuất với phiếu xác minh/phê duyệt đã cấp | Không mở rộng sang NB03 hoặc tạo dữ kiện còn thiếu |
| Người thực hiện mô phỏng | Cập nhật quan hệ gộp hoặc khôi phục trong phạm vi đã được cho phép | Không sửa nguồn đối tượng, nội dung kết quả hoặc khoản điểm |
| Người đối chiếu | So bảng trước/sau và dấu vết trong phạm vi được cấp | Không mặc định được xem mọi dữ liệu chỉ vì có nhiệm vụ kiểm tra |

Thay vì suy đoán quyền từ tên vai trò, mỗi phiếu nêu rõ tập mã được phép thấy. Một người chỉ có phạm vi NB01 thì GR-A không làm phạm vi ấy trở thành NB01 + NB02. Tương tự, nhãn liên hệ chung LL-A không cấp cho NB03 quyền xem dữ liệu NB01.

Không có thao tác gửi tin, gọi điện, liên hệ người dùng thật hoặc chia sẻ hồ sơ trong bài. Không có bài tập vượt quyền; người học chỉ ghi “cho phép/không cho phép” trên phiếu mô phỏng.

## 8. Ma trận kiểm chứng các nhầm lẫn chính

| Mã ca | Đầu vào/biến thể trên phiếu giấy | Kết quả mong đợi | Bằng chứng cần ghi |
|---|---|---|---|
| TC01 | Đầy đủ dữ kiện xác minh và phê duyệt cho NB01/NB02 | Tạo GR-A gồm NB01, NB02; không có NB03 | Phiếu quyết định, quan hệ thành viên, tham chiếu duyệt |
| TC02 | NB01/NB02 cùng định danh nhưng phiếu lượt thử ghi chưa cấp phê duyệt gộp | Chờ phê duyệt; không tạo GR-A | Trạng thái chờ, bảng nguồn không đổi |
| TC03 | Đề xuất NB01/NB03 vì cùng HT-A và LL-A | Từ chối gộp do khác định danh | Dẫn chiếu kết luận fixture; NB03 đứng riêng |
| TC04 | Đề xuất kéo NB03 vào GR-A qua sự trùng HT-A | Từ chối mở rộng nhóm | Thành viên GR-A vẫn đúng NB01/NB02 |
| TC05 | Người học cho rằng khác LL-A/LL-B là đủ để loại NB01/NB02 | Sửa nhận định; quyết định dựa vào xác minh đã cấp và phê duyệt | Bảng quyết định đúng, không sửa mã liên hệ để “làm khớp” |
| TC06 | Hiển thị GT1 sau gộp | Giữ được dòng GT0 → GT1 và tham chiếu lịch sử tại nguồn | Không mất GT0, không gán GT1 sang NB03 |
| TC07 | Đối chiếu các đối tượng sau gộp | Có LK7/K1 nguồn NB01, LK2/K0 nguồn NB02 | Hai lượt, hai kết quả, không nhân bản |
| TC08 | Đối chiếu Đ-NB02 ở thẻ nguồn và GR-A | Một khoản 100000 điểm, không phải hai khoản | Cùng mã khoản, cùng nguồn NB02, không cộng hai màn nhìn |
| TC09 | Nhánh khôi phục được phép sau TC01 | Trở về liên kết nguồn ban đầu, giữ lịch sử | Ảnh chụp trước/sau khôi phục và sự kiện liên quan |
| TC10 | Phiếu người xem chỉ có phạm vi NB01, GR-A đang hiệu lực | Không tự hiện đối tượng chỉ thuộc NB02 | Tập mã nhìn thấy không mở rộng vì gộp |

Mỗi biến thể dùng lại bản chụp ban đầu hoặc trạng thái tiền đề được nêu rõ. TC02 là một lượt riêng thiếu phê duyệt, không phải hành động rút phê duyệt thật khỏi TC01. Không cộng dồn điểm, kết quả hay lịch sử giữa các lượt thử độc lập.

## 9. Bộ đầu ra cần bàn giao

Bài làm hoàn chỉnh gồm năm phiếu ngắn, có thể đối chiếu mà không cần hỏi lại người làm:

- **Phiếu dữ kiện gốc:** ba hồ sơ, dòng GT0 → GT1, liên kết nguồn và khoản điểm độc lập.
- **Phiếu quyết định:** ba cặp, kết luận, tham chiếu xác minh/phê duyệt được cấp hoặc trạng thái chờ.
- **Phiếu sau gộp:** thành viên GR-A, nguồn từng đối tượng, quyền xem và số đếm không đổi.
- **Phiếu khôi phục:** chỉ lập trong nhánh được phép; ghi liên kết trở về nguồn cùng dấu vết lịch sử.
- **Phiếu đối chiếu:** kết quả TC01–TC10, sai lệch nếu có và cách sửa bảng giấy.

Tiêu chí chấp nhận xuyên suốt là **không quyết định từ nhãn trùng, không gộp NB03, không mất nguồn, không nhân đôi kết quả hoặc điểm và không mở rộng quyền truy cập do gộp**. Mọi hoạt động chỉ nằm trong phân tích quy trình hành chính giả lập; không có hướng dẫn chẩn đoán, điều trị hay xử lý thông tin định danh thật.

## Lỗi thường gặp và cách sửa

### Lỗi 1. “Cùng tên và liên hệ thì chắc chắn một người”

**Biểu hiện và cách sửa:** Sai ngay tại NB03. Sửa bằng cách tách cột dấu hiệu hiển thị khỏi cột kết luận định danh đã cấp. Dòng “khác định danh” phải thắng suy đoán từ HT-A/LL-A; không có ngoại lệ tự gộp trong bộ này.

**Nguyên nhân/hệ quả:** Lấy dấu hiệu trình bày thay cho kết luận định danh sẽ kéo NB03, vốn khác định danh, vào sai nhóm.

### Lỗi 2. “Khác liên hệ thì không thể cùng định danh”

**Biểu hiện và cách sửa:** NB01/NB02 là phản ví dụ đã được xác minh độc lập. Không thay LL-B thành LL-A cho đẹp bảng. Cần giữ nguyên hai nhãn nguồn và dẫn chiếu kết luận được cấp.

**Nguyên nhân/hệ quả:** Đồng nhất mã liên hệ với định danh sẽ loại nhầm cặp NB01/NB02 hoặc làm người học sửa sai nhãn nguồn.

### Lỗi 3. “GT1 mới hơn nên có thể xóa GT0”

**Biểu hiện và cách sửa:** Xóa GT0 làm mất khả năng giải thích thẻ nguồn ban đầu. Cách sửa là biểu diễn phiên bản kế tiếp bằng quan hệ GT0 → GT1, giữ tham chiếu lịch sử, không sao chép hay chỉnh sửa dữ liệu giấy tờ thật.

**Nguyên nhân/hệ quả:** Coi phiên bản kế tiếp là bản thay thế mọi lịch sử khiến đối chiếu trước gộp và sau khôi phục không còn đúng.

### Lỗi 4. “Gộp người bệnh thì cũng gộp hai lượt và hai kết quả”

**Biểu hiện và cách sửa:** Gộp ở đây chỉ tạo quan hệ giữa hồ sơ nguồn. LK7 không biến thành LK2; K1 không biến thành K0. Sửa bằng bảng đối tượng riêng theo mã, giữ chuỗi nguồn của từng đối tượng.

**Nguyên nhân/hệ quả:** Nhầm hồ sơ nguồn với lượt khám hoặc kết quả làm mất một trong hai chuỗi nguồn và khiến số đếm không khớp.

### Lỗi 5. “Khung nhìn gộp có thêm 100000 điểm”

**Biểu hiện và cách sửa:** GR-A chỉ trình bày lại Đ-NB02. Không tạo khoản mới, không chuyển trách nhiệm và không cộng lần hiển thị thành giá trị phát sinh. Sau tách vẫn chỉ còn đúng khoản gắn NB02 ban đầu.

**Nguyên nhân/hệ quả:** Cộng số lần hiển thị thay vì đếm mã khoản phân biệt tạo số điểm giả tăng và làm mất tính độc lập của Đ-NB02.

### Lỗi 6. “Tách là xóa mọi vết gộp”

**Biểu hiện và cách sửa:** Tách/khôi phục làm quan hệ tổng hợp hết hiệu lực hiện tại, không làm biến mất sự kiện đã ghi. Phiếu cần cho biết vì sao trạng thái hiện tại khác trạng thái sau gộp và đối tượng nào đã được khôi phục.

**Nguyên nhân/hệ quả:** Nhầm kết thúc hiệu lực với xóa sự kiện làm người đối chiếu không giải thích được GR-A từng tồn tại.

## Bài thực hành

Mỗi bài dưới đây là một lượt thử **độc lập**, bắt đầu từ bản sao bộ thẻ ở mục 3 và điều kiện riêng ghi trong đề, không kế thừa quyết định hoặc lịch sử từ bài trước. Chỉ làm trên giấy; không điền dữ liệu cá nhân hay tự tạo phiếu xác minh/phê duyệt.

1. **Cơ bản: quyết định theo cặp.** Đầu vào: ba thẻ NB01/NB02/NB03, kết luận định danh và phê duyệt thủ công đúng NB01/NB02 đã cấp. Đầu ra: bảng ba cặp NB01–NB02, NB01–NB03, NB02–NB03, mỗi dòng ghi kết luận và căn cứ; với cặp được gộp, tách rõ xác minh khỏi phê duyệt.
2. **Bảo toàn nguồn sau gộp.** Đầu vào: bản chụp gốc, GR-A được phép gồm NB01/NB02 và năm đối tượng LK7, LK2, K1, K0, Đ-NB02. Đầu ra: bảng nguồn sau gộp cho đủ năm đối tượng, số lượt/kết quả/khoản điểm phân biệt và dòng nêu rõ NB03 ngoài nhóm; không viết nội dung kết quả.
3. **Biên thiếu phê duyệt.** Đầu vào: bản chụp gốc, xác minh NB01/NB02 cùng định danh đã cấp nhưng phiếu lượt thử ghi chưa cấp phê duyệt gộp. Đầu ra: trạng thái xử lý, bảng các thay đổi được phép và không được phép; không tự tạo phiếu duyệt hay tìm dữ kiện bên ngoài.
4. **Khôi phục có dấu vết.** Đầu vào: bản sao trạng thái GR-A hợp lệ đã cho, gồm đúng NB01/NB02, các nguồn ở mục 3.3 không đổi và phiếu cho phép khôi phục đã cấp. Đầu ra: bảng liên kết sau tách cho cả ba hồ sơ, trạng thái GR-A và danh sách dấu vết cần giữ, bao gồm GT0 → GT1 cùng tham chiếu tại nguồn.
5. **Thiết kế đối chiếu hai cách nhìn.** Đầu vào: một bản sao ca hợp lệ sau gộp; thẻ NB02 và GR-A đều trình bày cùng mã Đ-NB02 = 100000 điểm không quy đổi. Đầu ra: số khoản phân biệt, giá trị của khoản, giải thích vì sao không thành 200000 điểm và hai điều kiện nghiệm thu chống đếm trùng cho sau gộp/sau khôi phục; không suy ra tiền, bên thanh toán hay tỷ lệ chi trả.
6. **Tổng hợp kiểm chứng phiếu quyền.** Đầu vào: bản sao GR-A hợp lệ; phiếu người xem chỉ cấp các nhãn của NB01, LK7, K1; nguồn NB02 có LK2, K0 và Đ-NB02. Đầu ra: hai tập mã được thấy/không được thấy qua phiếu này ở trước gộp, sau gộp và sau nhánh khôi phục được phép; viết một điều kiện nghiệm thu phát hiện quyền tự mở rộng, lý do giữ nguyên phạm vi và một kết luận riêng về nhãn liên hệ chung của NB03. Chỉ lập bảng giấy, không thao tác truy cập hệ thống nào.

<details>
<summary>Mở sau khi đã hoàn thành bảng quyết định và bảng nguồn</summary>

1. NB01/NB02: cùng định danh theo xác minh độc lập đã cấp, chỉ gộp khi có phê duyệt thủ công đúng cặp. NB01/NB03 và NB02/NB03: không gộp vì NB03 khác định danh. HT-A và LL-A không thay đổi kết luận ấy.
2. GR-A có hai thành viên NB01/NB02. LK7/K1 giữ nguồn NB01; LK2/K0 và Đ-NB02 giữ nguồn NB02. Có hai lượt, hai kết quả phân biệt và một khoản 100000 điểm độc lập. NB03 ngoài nhóm, không nhận các liên kết đó.
3. Thiếu phê duyệt thì ghi chờ; bảng nguồn không đổi, chưa có GR-A hiệu lực. Có thể ghi nhận đề xuất trên phiếu, không được thực hiện gộp.
4. Sau khôi phục: NB01 → LK7 → K1; NB02 → LK2 → K0 và NB02 → Đ-NB02. Giữ sự kiện gộp/khôi phục cùng tham chiếu cho phép; giữ dòng GT0 → GT1 và các tham chiếu nguồn ban đầu. Không tạo bản sao kết quả hoặc khoản điểm.
5. Có đúng một khoản phân biệt: Đ-NB02 qua hai cách trình bày. Giá trị của khoản vẫn 100000 điểm không quy đổi; không cộng các khung nhìn và không cộng với ca khác. Điều kiện sau gộp: đếm mã khoản phân biệt trong các cách nhìn vẫn bằng một, nguồn NB02. Điều kiện sau khôi phục được phép: cũng đúng một Đ-NB02 nguồn NB02, giá trị không đổi; không giữ lại một bản sao trên GR-A.
6. Theo phiếu mẫu, người xem phạm vi NB01 chỉ thấy nhãn được cấp của NB01, LK7, K1. Tập mã không được thấy qua phiếu này là NB02, LK2, K0, Đ-NB02. Hai tập này không đổi qua trước gộp, sau gộp và khôi phục được phép, vì đề không cấp thay đổi quyền. Điều kiện nghiệm thu: nếu phiếu sau gộp hoặc khôi phục thêm bất cứ mã nào ngoài tập được thấy ban đầu thì ghi không đạt. Nhãn liên hệ chung cũng không cấp quyền cho NB03.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bài tách riêng kết luận “cùng định danh” và quyền thực hiện gộp, thay vì dùng một cột “trùng/không trùng”?
2. Nếu một phiếu nói GT1 mới hơn GT0 nhưng không có kết luận định danh độc lập, người học được kết luận gì về việc gộp?
3. “NB03 không được cấp LK7 trong fixture” khác gì với khẳng định về lịch sử nghiệp vụ của một người thật?
4. Vì sao việc khôi phục GR-A không đồng nghĩa phủ nhận kết luận NB01/NB02 cùng định danh?
5. Có phê duyệt ghi NB01/NB03 dù fixture xác nhận khác định danh. Vì sao không được coi đây chỉ là trường hợp thiếu một ô trong phiếu để tự bổ sung?
6. Một phiếu đối chiếu có đủ các con số bất biến nhưng mất nguồn của K0. Bài làm đã đạt chưa, vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kết luận mô tả quan hệ định danh được đề cấp, còn phê duyệt cho phép thực hiện đúng cặp trong lượt thử. Hai điều kiện độc lập giúp biểu diễn trạng thái cùng định danh nhưng vẫn phải chờ, không biến dữ kiện thành quyền.
2. Chỉ được ghi nhận quan hệ phiên bản đã cho trong phạm vi đề. Chưa có kết luận độc lập thì chờ người cấp đề bổ sung; thứ tự GT0 → GT1 tự nó không chứng minh hai thẻ cùng định danh và càng không phải phê duyệt gộp.
3. Câu đầu chỉ giới hạn dữ liệu của bài học, không nói rằng một người thật không có lượt hay kết quả nào. Vượt giới hạn fixture sẽ tạo dữ kiện không được cấp và sai mục tiêu mô phỏng.
4. Khôi phục kết thúc khung nhìn tổng hợp đang hiệu lực và trình bày lại liên kết nguồn; không tự sửa kết luận định danh hoặc dòng phiên bản. Việc thay kết luận cần một ca mới có dữ kiện/phê duyệt riêng, ngoài bài này.
5. Đây là mâu thuẫn giữa hai đầu vào, không phải chỗ trống được quyền suy đoán. Phải dừng để người cấp đề xử lý, vì tự sửa hoặc làm theo phiếu sai sẽ đưa NB03 vào nhóm dù khác định danh.
6. Chưa đạt. Đếm đủ hai kết quả vẫn có thể che việc gán K0 sai nguồn; cần đồng thời giữ K0 → LK2 → NB02 để khôi phục và giải thích lịch sử đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ có nhãn kín và dữ kiện được cấp; không điền thông tin cá nhân, truy vấn hoặc liên hệ bên ngoài.
- [ ] Bảng ba cặp cho phép xem xét NB01/NB02 theo đúng xác minh/phê duyệt; hai cặp có NB03 đều không gộp.
- [ ] Xác minh độc lập và phê duyệt thủ công là hai đầu vào riêng; thiếu phê duyệt thì chưa có GR-A hiệu lực.
- [ ] NB01 giữ LL-A, NB02 giữ LL-B; không sửa nhãn liên hệ để làm khớp hồ sơ.
- [ ] Giữ GT0 → GT1, tham chiếu lịch sử GT0 ở NB01 và GT1 ở NB02; không gán dòng phiên bản cho NB03.
- [ ] Sau gộp và sau khôi phục, LK7/K1 giữ nguồn NB01; LK2/K0 giữ nguồn NB02.
- [ ] Đếm theo mã phân biệt: ba bản ghi nguồn, hai lượt khám, hai kết quả và một khoản Đ-NB02.
- [ ] Đ-NB02 luôn gắn NB02, đúng 100000 điểm không quy đổi, không cộng hai cách nhìn hoặc suy ra phần viện phí.
- [ ] GR-A chỉ là khung nhìn của NB01/NB02; NB03 không nhận đối tượng hay quyền qua nhóm hoặc nhãn liên hệ chung.
- [ ] Phiếu quyền trước/sau không tự mở rộng; chỉ kiểm chứng tập mã trên giấy, không thử truy cập thực tế.
- [ ] Nhánh khôi phục có đầu vào cho phép, khôi phục đúng liên kết gốc và giữ dấu vết gộp/khôi phục; không tự sửa kết luận định danh.
- [ ] Mỗi lượt thử độc lập có bản chụp riêng; phiếu mâu thuẫn được đánh dấu dừng, không tự tạo bằng chứng hay chuyển sang quyết định chuyên môn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình bản ghi, quan hệ và dấu vết. GR-A, các phiếu quyền và nhánh khôi phục là quy ước bài tập giấy, không phải hướng dẫn triển khai hệ thống, xác minh danh tính thật hay khẳng định tuân thủ một chuẩn.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra cứu mục **Patient ids and Patient resource ids**, **Linking Patients** để phân biệt bản ghi, định danh và liên kết các bản ghi về cùng một người; không dùng làm quy tắc tự gộp theo nhãn.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu cách mô tả nguồn gốc và hoạt động ảnh hưởng đến một phiên bản bản ghi; dùng để đối chiếu yêu cầu giữ nguồn và phiên bản trong phiếu giấy.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu mục đích ghi nhận sự kiện và phân biệt với nguồn gốc bản ghi; dùng làm bối cảnh cho dấu vết gộp/khôi phục, không suy ra quyền xem từ việc có nhật ký.
