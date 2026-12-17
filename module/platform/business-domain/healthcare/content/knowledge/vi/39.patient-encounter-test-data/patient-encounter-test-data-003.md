# Bộ hai hồ sơ trùng có lượt khám, kết quả và công nợ khác nhau

> **Trọng tâm bài học:** chứng minh rằng việc gộp cách hiển thị hồ sơ không làm mất nguồn gốc lượt khám, không tráo chuỗi kết quả và không biến công nợ của một lượt thành công nợ của lượt khác. **Nguyên tắc cốt lõi:** chỉ lập nhóm khi đủ xác nhận và phê duyệt đúng cặp; mọi thẻ phải truy nguyên được về nguồn, giữ phiên bản và không bị đếm trùng khi dựng lại hai nhánh.

## Mục tiêu học tập

- Phân biệt quan hệ sở hữu nguồn, nhóm hiển thị và lineage phiên bản qua đúng các thẻ NB01/NB02, LK7/LK2 và K1/K0.
- Lập bảng GT0 → GT1 giữ nguyên hai lượt, hai thẻ kết quả cơ sở, hai bộ nhãn liên hệ và một CN-A 100000 điểm không quy đổi.
- Kiểm chứng cả chiều nguồn → thẻ và thẻ → nguồn; phát hiện mất liên kết ngay cả khi số lượng thẻ không đổi.
- Từ chối nhóm không đủ XN-A/PD-A hoặc chứa NB03; giữ `NOT_SPECIFIED` thay vì suy ra số 0 hay tổng nghĩa vụ.
- Thiết kế bảng dựng lại nguồn cho hai biến thể không có/có K2 hợp lệ, không nhân bản thẻ hoặc mở rộng phạm vi đọc bộ thẻ.

## 1. Phạm vi: thiết kế bộ thẻ trước và sau, không thao tác lên hệ thống thật

Trong chương **Dữ liệu thực hành**, bài này cung cấp một bộ fixture để phân tích trường hợp hai hồ sơ người bệnh được xác nhận là của cùng một chủ thể, nhưng đang liên kết đến các lượt khám, kết quả và thẻ công nợ giả lập khác nhau. Fixture là tập dữ kiện đầu vào cùng kết quả mong đợi, được cố định để hai người có thể đối chiếu cùng một phép kiểm thử.

Bài tập chỉ lập bảng trên giấy; không thực hiện gộp, tách, thanh toán hay sửa kết quả trong bất kỳ hệ thống nào.

Toàn bộ NB01, NB02, NB03, LK7, LK2, K0, K1, K2, GT0, GT1 và các nhãn bổ sung dưới đây là mã thẻ hư cấu, không nhận diện người thật. Các nhãn tên hiển thị, liên hệ và định danh đều là ký hiệu vô nghĩa, không có nội dung có thể dùng để liên lạc hoặc tra cứu. Không sử dụng dữ liệu người bệnh, tên thật, số điện thoại, giấy tờ, tài khoản hay kết quả chuyên môn để thay vào bài.

Sau khi hoàn thành, người học cần lập được:

- Bảng GT0 thể hiện đúng chủ sở hữu nguồn của từng lượt, từng kết quả và từng thẻ điểm công nợ.
- Bảng GT1 dự kiến sau khi có đủ xác nhận mô phỏng và phê duyệt độc lập, cùng các khẳng định bảo toàn dữ liệu.
- Bộ đối chiếu cho tình huống từ chối gộp NB03, bổ sung K2 theo lineage đã được phê duyệt và dựng lại hai chuỗi nguồn khi tách.

Không ôn lại quy trình BA tổng quát. Không bàn về chẩn đoán, diễn giải kết quả, chỉ định điều trị hoặc quyết định quyền lợi thực tế. Những quyết định nghiệp vụ trong bộ thẻ chỉ là quy ước của bài học, không phải hướng dẫn cho một cơ sở y tế thật.

## 2. Phân biệt các đối tượng trước khi đặt dữ liệu

| Đối tượng | Ý nghĩa trong bộ thẻ | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Thẻ NB01 hoặc NB02, có nhãn hiển thị, liên hệ và liên kết tới dữ liệu nguồn | Hai thẻ trông giống nhau thì chắc chắn cùng chủ thể |
| Lịch hẹn | Thẻ giữ chỗ cho một khung mô phỏng; không có trong fixture chính | Có lịch hẹn là đã phát sinh lượt khám |
| Lượt khám | Thẻ LK7 hoặc LK2; mỗi thẻ có hồ sơ sở hữu nguồn riêng | Gộp hồ sơ làm hai lượt trở thành một lượt |
| Chỉ định hoặc yêu cầu dịch vụ | Thẻ yêu cầu cho một lượt, nếu một bài tập khác cung cấp | Một kết quả tự tạo ra bằng chứng về yêu cầu chưa được cho |
| Kết quả | Thẻ K0, K1 hoặc K2, chỉ chứa quan hệ liên kết và phiên bản | Có thể đọc, đánh giá hay sửa nội dung chuyên môn từ nhãn K |
| Công nợ giả lập | Thẻ cố định 100000 điểm thuộc nhánh nguồn NB02/LK2 | Điểm là tiền, được quy đổi, được khấu trừ hoặc được thu trả |

Fixture chính không cung cấp lịch hẹn hoặc chỉ định. Ghi **không có dữ kiện** ở các ô tương ứng; không tự tạo chúng để làm sơ đồ có vẻ đầy đủ hơn. Dữ liệu hiện diện và dữ liệu chưa được cung cấp là hai trạng thái khác nhau.

### 2.1. Ba loại quan hệ cần giữ riêng

1. **Sở hữu nguồn:** dữ kiện ban đầu thuộc thẻ nào. NB01 là chủ sở hữu nguồn của LK7/K1; NB02 là chủ sở hữu nguồn của LK2/K0. Quan hệ này vẫn phải đọc lại được sau mọi phép biến đổi trên giấy.
2. **Hiển thị hợp nhất:** những thẻ nào được nhìn dưới một đầu mối sau khi bài tập cho phép gộp. Quan hệ hiển thị mới không thay thế quan hệ sở hữu nguồn.
3. **Lineage kết quả:** một phiên bản kết quả nối về phiên bản nào. K2 chỉ có quan hệ nối tiếp K1 khi đã có thẻ phê duyệt riêng; không được nối K2 với K0 chỉ vì cùng xuất hiện trong nhóm hồ sơ.

Ví dụ, sau khi chọn NB01 làm đầu mối hiển thị, người đọc có thể thấy cả LK7 và LK2 qua NB01. Điều đó **không có nghĩa** LK2 vốn phát sinh từ NB01, cũng không cho phép chuyển K0 sang LK7.

## 3. Quy ước của bộ fixture

### 3.1. Nhãn opaque và hai mốc so sánh

**Opaque** nghĩa là chỉ đối chiếu được nhãn và quan hệ được khai báo, không suy đoán nội dung bên trong. Thẻ K1 chỉ chứa nhãn quan hệ, không có nội dung chuyên môn; thẻ liên hệ LH-A không chứa địa chỉ hay số điện thoại.

Trong bài này:

- **GT0** là nhãn mốc bảng trước phép biến đổi dự kiến.
- **GT1** là nhãn mốc bảng sau phép biến đổi dự kiến đã đủ điều kiện mô phỏng.
- GT0 → GT1 không phải diễn tiến bệnh, thay đổi kết quả chuyên môn hay một giao dịch tài chính.
- Các mã thẻ giữ nguyên giữa hai mốc; thay đổi được nêu rõ ở cột quan hệ hiển thị, trạng thái tham chiếu hoặc phiên bản fixture.

Đây là các bản mô tả đối chiếu trên giấy. Không có thao tác chạy lệnh, gọi API, truy vấn hồ sơ hay sửa dữ liệu thật.

Sơ đồ sau là luồng **đánh giá bản giấy**, không phải luồng thao tác phần mềm. Bước dựng lại dùng các tham chiếu thẻ đã có, không tạo thêm thẻ nguồn:

```mermaid
flowchart TD
    A["GT0: giữ riêng hai chuỗi nguồn"] --> B{"XN-A đúng cặp NB01/NB02?"}
    B -->|Không| C["Giữ GT0; ghi thiếu xác nhận"]
    B -->|Có| D{"PD-A độc lập và đúng cặp?"}
    D -->|Không| E["Giữ GT0; ghi thiếu hoặc sai phạm vi duyệt"]
    D -->|Có| F["Lập GT1 cơ sở; NB03 vẫn riêng"]
    F --> G["Đối chiếu hai chiều nguồn và thẻ"]
    G --> H{"Mọi liên kết và số thẻ đều bảo toàn?"}
    H -->|Không| I["Không đạt; nêu dòng chênh lệch"]
    H -->|Có| J["Dựng lại hai nhánh từ tham chiếu nguồn"]
    J --> K["Đối chiếu nhãn, CN-A và phạm vi đọc không đổi"]
```

### 3.2. Ba thẻ hồ sơ để có cả ca đúng và ca đối chứng

| Thẻ hồ sơ | Nhãn hiển thị | Nhãn liên hệ | Nhãn định danh | Thông tin được phép dùng để kết luận |
|---|---|---|---|---|
| NB01 | HT-A | LH-A | DD-A | Giảng viên đã xác minh mô phỏng NB01 và NB02 là cùng một chủ thể |
| NB02 | HT-B | LH-B | DD-B | Cùng xác nhận mô phỏng với NB01; nhãn liên hệ khác NB01 |
| NB03 | HT-A | LH-A | DD-C | Cùng nhãn hiển thị/liên hệ với NB01 nhưng định danh khác; không thuộc xác nhận cặp NB01/NB02 |

HT-A, HT-B, LH-A, LH-B, DD-A, DD-B, DD-C đều là nhãn vô nghĩa. DD-A và DD-B khác nhau không tự xác minh cũng không tự phủ nhận kết luận đã được giảng viên cho; bài chỉ dùng xác nhận mô phỏng làm dữ kiện đầu vào. Không yêu cầu người học đi kiểm chứng bằng giấy tờ, hỏi người bệnh hay tìm nguồn bên ngoài.

**NB03 là đối chứng bắt buộc và là chủ thể khác theo dữ kiện fixture.** Quy tắc tự gộp dựa trên trùng tên hiển thị và nhãn liên hệ phải thất bại ở thẻ này. Không tự gộp NB03, không đưa NB03 vào nhóm NB01/NB02 và không coi kết luận của cặp đã xác minh áp dụng cho cả ba.

### 3.3. Điều kiện được vẽ GT1

Bộ thẻ tách hai bằng chứng:

- **XN-A:** xác nhận mô phỏng của giảng viên rằng NB01/NB02 cùng chủ thể.
- **PD-A:** phê duyệt độc lập trong bài tập cho việc lập GT1 của đúng cặp NB01/NB02. Người đóng vai phê duyệt khác người đã lập đề xuất; không cần tên thật.

Bài cho sẵn kết luận XN-A, nhưng khi kiểm thử vẫn phải có ca bỏ XN-A, bỏ PD-A hoặc đặt sai phạm vi PD-A để chứng minh GT1 không được chấp nhận. Một nhãn “đã duyệt” không có phạm vi cặp hồ sơ không thay thế PD-A hợp lệ.

NB01 được chọn làm đầu mối hiển thị **chỉ để cố định đáp án của bài**. Đây không phải quy tắc chọn hồ sơ chính cho một cơ sở y tế thật.

### 3.4. Phạm vi vai trò của bài tập

Người học chỉ có quyền đọc bộ thẻ hư cấu được phát và viết bảng đối chiếu của mình. Giảng viên cung cấp XN-A; vai trò phê duyệt độc lập cung cấp PD-A cho đúng cặp. Hai nhãn vai trò không cho phép tự bổ sung kết luận ngoài phạm vi đề, thay đổi thẻ nguồn hoặc xem dữ liệu nào khác. PD-K chỉ có ý nghĩa với nhánh lineage được mô tả ở phần 6.

Gộp đầu mối hiển thị không tự mở rộng quyền xem trong bất kỳ hệ thống thực tế nào. Bài không cấp quyền truy cập hồ sơ người bệnh và không yêu cầu kiểm tra cơ chế bảo mật; tất cả phạm vi ở đây chỉ là quy ước đọc và đối chiếu thẻ giấy.

## 4. Fixture GT0: chụp riêng từng nhánh nguồn

### 4.1. Lượt khám và kết quả đang có

| Đối tượng | Liên kết nguồn bất biến trong bài | Phiên bản/quan hệ được cung cấp | Nội dung |
|---|---|---|---|
| LK7 | Hồ sơ nguồn NB01 | Một thẻ lượt độc lập với LK2 | Opaque |
| K1 | Kết quả gắn với LK7, hồ sơ nguồn NB01 | Một phiên bản đang có; chưa có K2 ở GT0 | Opaque |
| LK2 | Hồ sơ nguồn NB02 | Một thẻ lượt độc lập với LK7 | Opaque |
| K0 | Kết quả gắn với LK2, hồ sơ nguồn NB02 | Một phiên bản đang có; không thuộc chuỗi K1 | Opaque |

Các chữ số trong mã không biểu thị thứ tự thời gian. Không được suy luận K0 là bản cũ của K1 hoặc LK2 xảy ra trước LK7 từ tên mã. GT0 chỉ có hai chuỗi độc lập:

```text
NB01 ──sở hữu nguồn──> LK7 ──có thẻ kết quả──> K1
NB02 ──sở hữu nguồn──> LK2 ──có thẻ kết quả──> K0
NB03 ──đối chứng riêng; không thuộc cặp được xác minh
```

### 4.2. Công nợ dưới dạng điểm không quy đổi

Bài sử dụng một thẻ **CN-A** thuộc nhánh nguồn NB02/LK2, có giá trị cố định **100000 điểm không quy đổi**. Thẻ này độc lập với nhãn hiển thị sau gộp, với thẻ kết quả và với các thẻ dịch vụ dùng ở bài đối chiếu tùy chọn.

| Thẻ | Hồ sơ/lượt nguồn | Giá trị được cho | Điều cần ghi vào đáp án |
|---|---|---|---|
| CN-A | NB02/LK2 | 100000 điểm không quy đổi | Giữ nguyên giá trị và nhánh nguồn ở GT0, GT1 và bảng dựng lại khi tách |
| Thẻ công nợ của NB01/LK7 | Chưa được cung cấp | `NOT_SPECIFIED` | Không tự điền 0, không tạo khoản phải thu mới |
| Thẻ của NB03 | Chưa được cung cấp | `NOT_SPECIFIED` | Không đưa vào tổng của cặp NB01/NB02 |

`NOT_SPECIFIED` nghĩa là đề chưa cung cấp, không phải bằng không, đã tất toán hay được miễn. Vì chỉ có CN-A được xác định nên có thể đếm **một thẻ điểm đã biết** và đối chiếu đúng giá trị 100000 của thẻ đó. Không được tuyên bố đã xác định tổng nghĩa vụ của cả nhóm.

Bộ thẻ không cung cấp bên bảo hiểm, bên thanh toán hoặc tỷ lệ phân chia; không tự gán phần chịu cho người bệnh hay tổ chức nào. “Nguồn NB02/LK2” là nhánh sở hữu trong fixture, **không phải kết luận người nào phải trả tiền**. Không chuyển điểm sang tiền, không thu/chi, không hoàn, không giảm trừ và không dùng thẻ này cho quyết định tài chính thực tế.

### 4.3. Bảng kiểm kê GT0

| Hạng mục được đếm | Giá trị của fixture chính |
|---|---:|
| Hồ sơ trong cặp được xác minh | 2 |
| Hồ sơ đối chứng ngoài cặp | 1 |
| Lượt thuộc cặp | 2 |
| Thẻ kết quả có sẵn | 2 |
| Thẻ công nợ đã cho giá trị | 1 |
| Giá trị duy nhất của CN-A | 100000 điểm không quy đổi |

Không cộng các loại thẻ thành “tổng đối tượng nghiệp vụ” rồi coi tổng ấy là bằng chứng bảo toàn. Mất một lượt và thêm một kết quả vẫn có thể giữ nguyên một tổng chung nhưng làm hỏng dữ liệu.

## 5. Fixture GT1 mong đợi sau khi đủ điều kiện mô phỏng

### 5.1. Chỉ thay quan hệ hiển thị được cho phép

Khi XN-A và PD-A đều đúng phạm vi, GT1 ghi NB01 là đầu mối hiển thị và NB02 là thẻ nguồn vẫn truy vết được trong nhóm. Không xóa thẻ NB02, không viết lại GT0 và không làm các quan hệ nguồn biến mất.

| Thành phần | GT0 | GT1 mong đợi |
|---|---|---|
| Đầu mối hiển thị | NB01, NB02 tách riêng | NB01 cho nhóm đã duyệt |
| Thẻ NB02 | Thẻ nguồn riêng | Vẫn tồn tại để giải thích dữ liệu nguồn; có quan hệ thuộc nhóm NB01/NB02 |
| Nhãn hiển thị/liên hệ | NB01: HT-A/LH-A; NB02: HT-B/LH-B | Giữ được cả hai bộ nhãn theo nguồn; không âm thầm ghi đè |
| Lượt nhìn qua nhóm | LK7 thuộc nhánh NB01; LK2 thuộc nhánh NB02 | Thấy LK7 và LK2 trong nhóm nhưng nguồn từng lượt không đổi |
| Kết quả | LK7/K1 và LK2/K0 | Cùng hai quan hệ như GT0; không trộn chuỗi |
| CN-A | NB02/LK2, 100000 điểm | NB02/LK2, vẫn 100000 điểm, chỉ xuất hiện một lần |
| NB03 | Ngoài cặp | Vẫn ngoài cặp, không có tham chiếu về nhóm |

Nếu một bảng giấy chỉ có một vị trí nhãn liên hệ chung, bài này không quyết định nhãn nào “đúng hơn”. Đáp án có thể ghi vị trí đó là `CHUA_CHON`, kèm hai nhãn nguồn. Không được chọn LH-A hoặc LH-B chỉ vì đầu mối hiển thị là NB01. Sự bất đồng nhãn phải còn nhìn thấy trong bảng đối chiếu.

### 5.2. Biểu diễn quan hệ sau trên giấy

```text
Nhóm hiển thị được duyệt: [NB01, NB02]
Đầu mối hiển thị của bài: NB01

Nhánh nguồn A: NB01 → LK7 → K1
Nhánh nguồn B: NB02 → LK2 → K0
Thẻ điểm nguồn NB02/LK2: CN-A = 100000 điểm không quy đổi

Đối chứng: NB03 vẫn độc lập
Nhãn nguồn: NB01 giữ HT-A/LH-A; NB02 giữ HT-B/LH-B
```

Trong sơ đồ, CN-A gắn theo nhánh NB02/LK2; nó không phải con của K0 và không được hình thành từ việc đọc K0. Việc đặt cạnh nhau trên giấy chỉ giúp đọc các liên kết, không tạo quan hệ tài chính giữa thẻ kết quả và thẻ điểm.

### 5.3. Hợp đồng đối chiếu GT0 → GT1

Những điều sau phải đồng thời đúng:

1. Tập lượt trong cặp vẫn là `{LK7, LK2}`; không đổi mã, không nhân bản và không co thành một lượt.
2. K1 vẫn gắn LK7 với hồ sơ nguồn NB01; K0 vẫn gắn LK2 với hồ sơ nguồn NB02.
3. GT0 và nhãn nguồn trước đó còn nguyên để đọc lại. GT1 là bản dự kiến mới, không phải bản thay thế làm mất GT0.
4. CN-A vẫn chỉ có một thẻ, thuộc nhánh NB02/LK2 và giữ đúng 100000 điểm. Không tạo bản sao dưới NB01 rồi tính hai lần.
5. Chưa có dữ liệu công nợ của LK7 vẫn là chưa có dữ kiện, không biến thành 0.
6. NB03 vẫn ngoài nhóm dù HT-A/LH-A khớp NB01.
7. Nhãn liên hệ khác nhau được giữ cùng nguồn; không biến việc gộp nhóm thành xác nhận nhãn liên hệ.
8. Có thể giải thích vì sao GT1 được chấp nhận bằng XN-A và PD-A đúng cặp, thay vì bằng độ giống nhau của nhãn.

**Đối chiếu hai chiều là bắt buộc.** Chiều đi, từ NB01 phải lần được tới LK7/K1, từ NB02 tới LK2/K0/CN-A. Chiều về, bắt đầu ở từng K1, K0 hoặc CN-A phải tìm lại đúng lượt và hồ sơ nguồn duy nhất theo bộ thẻ; không dừng ở nhãn “nhóm NB01”. Với biến thể có K2, chiều về của K2 còn phải chỉ ra K1 là phiên bản trước và PD-K là bằng chứng riêng. Chỉ liệt kê đủ thẻ trong một nhóm chưa chứng minh được hai chiều này.

Đây là tiêu chí chấp nhận fixture, không phải quy trình thực hiện gộp hồ sơ trong vận hành thật.

## 6. Nhánh K2: thay đổi về sau phải tách khỏi phép gộp

K2 là thẻ kết quả **opaque** xuất hiện ở một nhánh kiểm thử về sau, khi đã có phê duyệt riêng cho lineage nối về K1. Bài không có nội dung K2, không đặt giá trị mới và không yêu cầu người học so sánh ý nghĩa chuyên môn giữa K1/K2.

Tách hai phép đối chiếu:

- **Ca gộp cơ sở:** GT0 → GT1 chỉ thay quan hệ hiển thị; K2 chưa xuất hiện. Số thẻ kết quả vẫn là hai: K1 và K0.
- **Ca bổ sung lineage đã duyệt:** lấy GT1 làm đầu vào, thêm thẻ K2 nối tiếp K1 theo thẻ phê duyệt riêng **PD-K**. Khi đó có ba thẻ phiên bản: K1, K2 và K0. Đây là biến thể của fixture, không được âm thầm đưa K2 vào GT1 cơ sở.

| Thẻ | Nhánh phải giữ | Quan hệ phiên bản | Điều không được làm |
|---|---|---|---|
| K1 | NB01/LK7 | Phiên bản trước được giữ lại | Xóa K1 vì có K2 |
| K2 | NB01/LK7 | Nối tiếp K1 theo PD-K | Gắn K2 vào LK2 hoặc tự dựng nội dung kết quả |
| K0 | NB02/LK2 | Không thuộc chuỗi K1 → K2 | Gán K0 làm bản trước K2 vì cùng nằm trong nhóm hiển thị |

```text
Nhánh A: NB01 → LK7 → K1 → K2
                           [K2 chỉ hiện diện khi PD-K đúng phạm vi]
Nhánh B: NB02 → LK2 → K0
Thẻ điểm nguồn NB02/LK2: CN-A = 100000 điểm không quy đổi
```

PD-A cho phép lập nhóm hiển thị không thay thế PD-K cho lineage kết quả. Nếu thiếu PD-K, đáp án nhánh này phải giữ GT1 cơ sở và ghi **chưa chấp nhận K2**, không tự tạo quan hệ K1 → K2 từ dự đoán.

## 7. Dựng lại hai nhánh khi tách trên giấy

Mục đích của ca tách là kiểm tra tính đầy đủ của fixture: dữ liệu lưu trong bảng có đủ để tái lập từng chuỗi nguồn hay không. Không thực hiện “undo” hay tách hồ sơ trên một ứng dụng thật.

### 7.1. Dựng lại từ GT1 cơ sở

| Nhánh được dựng lại | Các thẻ phải thấy | Nhãn nguồn | Thẻ điểm |
|---|---|---|---|
| NB01 | LK7, K1 | HT-A/LH-A | `NOT_SPECIFIED`, không tự điền 0 |
| NB02 | LK2, K0 | HT-B/LH-B | CN-A: 100000 điểm không quy đổi |
| NB03 | Thẻ đối chứng ban đầu | HT-A/LH-A, DD-C | Không có dữ kiện được bổ sung |

Quan hệ nhóm hiển thị không còn được áp dụng trong bản dựng lại, nhưng bảng lịch sử GT0, GT1 và lý do chuyển mốc vẫn được giữ trên giấy để đối chiếu. Dựng lại nguồn không đồng nghĩa xóa dấu vết đã lập GT1.

Mỗi mã thẻ trong bảng dựng lại là **tham chiếu tới đúng thẻ hư cấu đã có**, không phải bản sao mới. Việc cùng viết mã trong bảng kiểm kê và bảng dựng lại không được tính thành hai thẻ. Phạm vi người học được đọc trước/sau vẫn chỉ là bộ thẻ đã phát; cả gộp lẫn tách trên giấy không cấp thêm quyền hoặc đưa thêm dữ kiện ngoài đề vào bài.

### 7.2. Dựng lại sau nhánh có K2

Nếu đầu vào tách đã chứa K2 hợp lệ theo PD-K, nhánh NB01 phải được dựng lại với **LK7 và chuỗi K1 → K2**, không chỉ K1. Nhánh NB02 vẫn có LK2/K0 và CN-A. Không chuyển K2 sang NB02 để cân bằng số thẻ giữa hai hồ sơ.

Như vậy, “dựng lại” không có nghĩa quay thời gian để loại bỏ mọi phiên bản phát sinh sau GT0. Nó có nghĩa trả từng thẻ về đúng chuỗi nguồn, đồng thời bảo toàn các phiên bản về sau đã được cho phép trong biến thể đang kiểm thử.

### 7.3. Dấu hiệu fixture chưa đủ để tách

- GT1 chỉ ghi “nhóm có K0, K1” nhưng không biết thẻ nào thuộc LK7, thẻ nào thuộc LK2.
- Nhãn LH-B đã bị thay bằng LH-A mà không còn bản nguồn.
- CN-A bị cộng thành một con số ở đầu nhóm, không còn gắn NB02/LK2.
- K2 có mã nhưng không biết nối về K1 hay K0.

Gặp các trạng thái trên, kết luận **fixture không đạt khả năng dựng lại nguồn**, không tự bịa cách phân chia. Bổ sung yêu cầu dữ liệu vào thiết kế bài tập, không sửa hồ sơ hoặc suy đoán sự thật từ người bệnh.

## 8. Ma trận kiểm thử trước/sau

Mỗi ca dưới đây dùng một bản sao giấy độc lập của fixture. Không lấy kết quả ca lỗi làm đầu vào cho ca tiếp theo; nếu không, sẽ không biết thất bại đến từ ca nào.

| Mã ca | Đầu vào hoặc biến thể duy nhất | Kết quả mong đợi | Bằng chứng cần nhìn trên bảng |
|---|---|---|---|
| TC-A | GT0 đủ XN-A và PD-A đúng cặp | Chấp nhận GT1 cơ sở | Nhóm NB01/NB02; hai lượt và hai thẻ kết quả giữ nguồn; CN-A giữ nguyên |
| TC-B | Bỏ XN-A | Không chấp nhận GT1 | Các thẻ vẫn ở GT0; không thay bằng suy luận từ nhãn |
| TC-C | Có XN-A nhưng bỏ PD-A | Không chấp nhận GT1 | Xác minh và phê duyệt là hai điều kiện riêng |
| TC-D | PD-A không xác định đúng cặp | Không chấp nhận GT1 | Không dùng nhãn phê duyệt chung để mở rộng phạm vi |
| TC-E | Thử đưa NB03 vào vì trùng HT-A/LH-A | Từ chối đưa NB03 vào nhóm | NB03/DD-C vẫn độc lập; XN-A không bao phủ NB03 |
| TC-F | GT1 dự kiến tráo K0 sang LK7 | Không đạt | Chênh liên kết nguồn dù số thẻ kết quả vẫn bằng hai |
| TC-G | GT1 dự kiến chỉ còn một lượt | Không đạt | Tập `{LK7, LK2}` bị thay đổi |
| TC-H | GT1 dự kiến chép CN-A thành hai thẻ | Không đạt | Xuất hiện đếm trùng; bản đúng chỉ có CN-A một lần |
| TC-I | Điền công nợ LK7 bằng 0 | Không đạt | `NOT_SPECIFIED` đã bị thay bằng dữ kiện không có trong đề |
| TC-J | GT1 ghi đè LH-B thành LH-A và bỏ nhãn cũ | Không đạt | Không còn dựng lại được nhãn nguồn NB02 |
| TC-K | GT1 cơ sở + PD-K đúng phạm vi | Chấp nhận biến thể có K2 | K1 còn nguyên, K2 nối K1 ở NB01/LK7; K0 độc lập |
| TC-L | Có thẻ K2 nhưng thiếu PD-K | Chưa chấp nhận K2 | Giữ GT1 cơ sở; không tự nối phiên bản |
| TC-M | Dựng lại từ GT1 cơ sở | Dựng đúng hai chuỗi GT0 | NB01/LK7/K1; NB02/LK2/K0/CN-A; không mất nhãn nguồn |
| TC-N | Dựng lại từ biến thể có K2 hợp lệ | Dựng đúng nguồn cùng phiên bản về sau | NB01/LK7/K1→K2; NB02/LK2/K0/CN-A |

### Cách ghi một kết quả kiểm thử có thể đối chiếu

Thay vì ghi “gộp thành công”, hãy ghi:

```text
Ca: TC-A
Đầu vào: GT0, XN-A đúng cặp NB01/NB02, PD-A đúng cặp NB01/NB02
Kỳ vọng: GT1 cơ sở, không có K2
Quan sát trên bản giấy:
- Nhóm hiển thị = {NB01, NB02}; NB03 ngoài nhóm
- Nguồn LK7 = NB01; nguồn LK2 = NB02
- Nguồn K1 = NB01/LK7; nguồn K0 = NB02/LK2
- CN-A = một thẻ, NB02/LK2, 100000 điểm không quy đổi
- HT-A/LH-A và HT-B/LH-B còn theo từng nguồn
- GT0 còn nguyên để so sánh
Kết luận: ĐẠT khi tất cả các dòng quan sát khớp kỳ vọng
```

Nếu có dòng không khớp, ghi chính xác dòng đó. Không đánh giá “đạt một phần” rồi coi như đủ điều kiện chấp nhận GT1.

## Sản phẩm mẫu: bộ nghiệm thu giấy đầu-cuối

### Bối cảnh và đầu vào cố định

Một nhóm học viên cần bàn giao đáp án để nhóm khác tự đối chiếu mà không hỏi thêm. Bộ giấy đầu vào gồm GT0: NB01/HT-A/LH-A/DD-A có LK7/K1; NB02/HT-B/LH-B/DD-B có LK2/K0 và CN-A = 100000 điểm không quy đổi; NB03/HT-A/LH-A/DD-C đứng riêng. Công nợ LK7 là `NOT_SPECIFIED`; lịch hẹn, chỉ định và phần chịu từng bên không được cung cấp. XN-A xác nhận mô phỏng đúng cặp NB01/NB02, PD-A do vai trò độc lập phê duyệt đúng cặp. Ca cơ sở không có K2.

### Sản phẩm bàn giao hoàn chỉnh

| Hạng mục | Bản GT0 giữ lại | GT1 cơ sở được chấp nhận | Bản dựng lại từ GT1 |
|---|---|---|---|
| Quan hệ hiển thị | NB01, NB02 riêng | Nhóm đúng `{NB01, NB02}`, đầu mối NB01 | Không áp dụng nhóm; mỗi nhánh theo nguồn |
| Nhánh A | NB01 → LK7 → K1 | Nguồn vẫn NB01 → LK7 → K1 | NB01 tham chiếu LK7/K1 đã có |
| Nhánh B | NB02 → LK2 → K0 | Nguồn vẫn NB02 → LK2 → K0 | NB02 tham chiếu LK2/K0 đã có |
| Nhãn hai nguồn | NB01: HT-A/LH-A; NB02: HT-B/LH-B | Giữ cả hai bộ; ô liên hệ chung `CHUA_CHON` | Mỗi bộ nhãn về đúng nguồn |
| Thẻ điểm xác định | Một CN-A, NB02/LK2, 100000 điểm không quy đổi | Vẫn một CN-A cùng nguồn và giá trị | CN-A vẫn một thẻ ở NB02/LK2 |
| Công nợ LK7 | `NOT_SPECIFIED` | `NOT_SPECIFIED` | `NOT_SPECIFIED` |
| Đối chứng | NB03/DD-C độc lập | NB03 vẫn ngoài nhóm | NB03 không đổi |
| Phiên bản kết quả | K1 và K0 riêng | Chỉ K1 và K0; chưa có K2 | Giữ K1 và K0 theo hai nhánh |
| Phạm vi đọc | Chỉ bộ thẻ hư cấu được phát | Không thêm dữ kiện hoặc người đọc | Không thêm dữ kiện hoặc người đọc |
| Dấu vết quyết định | XN-A và PD-A đúng cặp | Ghi GT0 → GT1 dựa trên đúng hai bằng chứng | Giữ cả GT0, GT1 và lý do dựng lại |

**Kết luận mẫu:** chấp nhận GT1 cơ sở và bản dựng lại vì cả hai chiều truy nguyên đều khớp; có hai lượt, hai thẻ kết quả và một thẻ điểm xác định. Không kết luận tổng nghĩa vụ của nhóm, không gán người trả và không coi hai nhãn liên hệ là đã thống nhất. Đây là nghiệm thu dữ kiện lớp học, không phải xác nhận một lần gộp thật.

### Tiêu chí chấp nhận và lý do thiết kế

| Mã | Given – When – Then trên bộ giấy | Vì sao cần điều kiện này |
|---|---|---|
| AC-1 | **Cho** GT0, XN-A/PD-A đúng cặp; **khi** lập GT1; **thì** nhóm chỉ có NB01/NB02, NB03 vẫn riêng | Phê duyệt có phạm vi; sự giống nhau của nhãn không được mở rộng cặp |
| AC-2 | **Cho** hai chuỗi GT0; **khi** đối chiếu GT1 cả hai chiều; **thì** K1 → LK7 → NB01 và K0 → LK2 → NB02, đồng thời đọc được chiều ngược lại | Tổng số hai kết quả không phát hiện được việc tráo nguồn |
| AC-3 | **Cho** CN-A duy nhất và LK7 chưa có dữ kiện; **khi** lập nhóm và dựng lại; **thì** CN-A vẫn một thẻ 100000 điểm ở NB02/LK2, LK7 vẫn `NOT_SPECIFIED` | Nhóm hiển thị không tạo phép cộng, bù trừ hoặc căn cứ xác định người trả |
| AC-4 | **Cho** GT1 giữ nhãn nguồn và lịch sử; **khi** dựng lại; **thì** hai nhánh chỉ tham chiếu các thẻ đã có, không mất nhãn và không mở rộng phạm vi đọc | Khả năng dựng lại phụ thuộc quan hệ nguồn, không phụ thuộc một bản sao dữ liệu mới |

Bốn điểm thiết kế tương ứng là: **tách bằng chứng nhận diện khỏi phê duyệt nhóm**, **tách hiển thị khỏi sở hữu nguồn**, **tách thẻ điểm khỏi mọi suy luận tài chính**, và **lưu đủ lịch sử để dựng lại mà không sao chép**. Không xem đây là các bước triển khai cho một cơ sở thật.

**Nhánh ngoại lệ:** nếu PD-A chỉ ghi “đã duyệt” mà thiếu cặp NB01/NB02, bộ bàn giao phải giữ GT0 và ghi “chưa đủ bằng chứng lập GT1”; không dùng nhãn trùng hoặc XN-A để lấp chỗ thiếu. Nếu một bản GT1 dự kiến giữ đủ hai kết quả nhưng đảo K0 sang LK7, AC-2 không đạt dù số lượng vẫn đúng. Biến thể K2 được xử lý riêng theo phần 6: chỉ thêm khi có PD-K đúng phạm vi, giữ K1 và dựng lại K1 → K2 ở NB01/LK7.

## Lỗi thường gặp và cách sửa

### Lỗi 1: Dùng tên hiển thị làm khóa nhận diện

**Biểu hiện:** NB03 bị tự đưa vào nhóm vì trùng HT-A/LH-A.

**Vì sao sai trong fixture:** trùng nhãn không nằm trong bằng chứng XN-A; DD-C khác và NB03 là đối chứng ngoài cặp.

**Cách sửa bảng:** giữ NB03 độc lập; thêm dòng phạm vi xác nhận NB01/NB02 vào cả đầu vào lẫn kỳ vọng của TC-E. Không đi xác minh dữ liệu thật.

### Lỗi 2: Gộp cả lượt khám khi chỉ muốn gộp đầu mối hồ sơ

**Biểu hiện:** GT1 còn một thẻ lượt và hai kết quả được treo chung.

**Vì sao sai:** bộ thẻ có hai lượt độc lập; không có dữ kiện cho phép đồng nhất LK7 với LK2.

**Cách sửa bảng:** giữ LK7 và LK2 cùng nguồn; nhóm hiển thị chỉ là một quan hệ bổ sung.

### Lỗi 3: Kiểm số lượng mà bỏ qua liên kết

**Biểu hiện:** có đủ K0 và K1 nên đánh dấu đạt, dù mỗi thẻ đã bị gắn nhầm lượt.

**Nguyên nhân/hệ quả:** chỉ kiểm số lượng làm che khuất việc tráo nguồn; khi dựng lại không còn biết kết quả nào thuộc lượt nào.

**Cách sửa bảng:** so cả tập mã và các bộ liên kết `(hồ sơ nguồn, lượt, kết quả)`. Hai thẻ đúng số lượng nhưng sai quan hệ vẫn không đạt.

### Lỗi 4: Dùng một con số tổng thay cho thẻ công nợ nguồn

**Biểu hiện:** CN-A biến thành “công nợ nhóm 100000” không còn NB02/LK2, hoặc bị sao chép vào cả hai nhánh.

**Nguyên nhân/hệ quả:** đồng nhất đầu mối hiển thị với nguồn thẻ điểm làm mất căn cứ dựng lại hoặc dẫn đến đếm hai lần; `NOT_SPECIFIED` của LK7 cũng dễ bị hiểu nhầm là đã bằng 0.

**Cách sửa bảng:** giữ mã CN-A, nguồn NB02/LK2, một lần xuất hiện và giá trị cố định. Nêu rõ chưa biết dữ liệu của LK7; không kết luận tổng nghĩa vụ hay ai phải thanh toán.

### Lỗi 5: Hiểu tách là xóa mọi thứ phát sinh sau gộp

**Biểu hiện:** sau khi đã thêm K2 hợp lệ, bảng dựng lại bỏ K2 để trông giống GT0.

**Nguyên nhân/hệ quả:** nhầm khôi phục quan hệ nguồn với quay về số phiên bản ban đầu, làm mất một phiên bản đã được cho phép và mất bằng chứng nối tiếp K1.

**Cách sửa bảng:** chọn đúng biến thể đầu vào. Nếu đầu vào có K2 được duyệt, dựng lại nhánh NB01 với cả K1 và K2; vẫn giữ lịch sử các mốc.

### Lỗi 6: Trộn ca phụ vào ca chính

**Biểu hiện:** dùng một thẻ dịch vụ tùy chọn để thay đổi CN-A, hoặc tự thêm lịch hẹn vào LK7 vì thấy ký hiệu tương tự.

**Nguyên nhân/hệ quả:** tự tạo quan hệ chưa được đề cung cấp làm thay đổi đáp án chuẩn; người đối chiếu không phân biệt được sai lệch do nhóm hồ sơ hay do dữ kiện ngoài ca.

**Cách sửa bảng:** đánh nhãn fixture chính và fixture phụ; chỉ nối chúng khi đề cho quan hệ rõ ràng. Trong bài này, CN-A luôn cố định và không bị biến đổi bởi ca phụ.

## Đối chiếu tùy chọn: lịch hẹn, yêu cầu và nhãn dịch vụ

Phần này chỉ để phát hiện sự nhầm lẫn giữa các loại thẻ, không bổ sung một luồng vận hành hay nghĩa vụ tài chính mới cho fixture chính.

- **LH7** là thẻ của một chỗ mô phỏng duy nhất. Nó không phải LK7 và không tự tạo lượt khám.
- **YC1** lặp lại chính YC1 vẫn là cùng một yêu cầu, không tạo thêm một thẻ được chấp nhận.
- **YC2** là yêu cầu khác, xung đột trên tài nguyên mô phỏng dùng chung **M1**. Không được coi YC2 là bản lặp của YC1 chỉ vì cùng gặp M1.
- **DV1, DV2** chỉ là nhãn dịch vụ độc lập. Không suy ra giá, khoản thu, hoàn, tỷ lệ bảo hiểm hay liên hệ với CN-A của LK2 từ những nhãn này.

Người học chỉ viết hai cột **thẻ hiện diện** và **thẻ không được suy ra**. Ví dụ: có LH7 không đủ để điền “LK7 đã được tạo”; có DV1 không đủ để đổi CN-A. Không có đặt lịch thật, thanh toán thật hay xử lý hoàn tiền trong các đối chiếu này.

## Bài thực hành

Mỗi đề bắt đầu từ dữ kiện được nêu riêng; không dùng bản sai hoặc kết quả của đề khác làm đầu vào. Chỉ lập bảng trên giấy, không dùng phần đối chiếu tùy chọn để bổ sung ca chính.

### Đề A: Lập ba bảng tối thiểu

Từ các dữ kiện GT0 và điều kiện XN-A/PD-A, lập:

1. Bảng quan hệ nguồn tại GT0.
2. Bảng GT1 cơ sở dự kiến, trong đó nêu những gì đổi và những gì giữ nguyên.
3. Bảng dựng lại hai nhánh từ GT1 cơ sở.

Mỗi bảng phải chỉ rõ vị trí K0, K1 và CN-A; giữ NB03 làm đối chứng. Không ghi dữ liệu thật, không thêm K2 vào ca cơ sở và không tự thay `NOT_SPECIFIED` bằng 0.

### Đề B: Bắt lỗi một bản GT1 không hợp lệ

Một bản GT1 dự kiến ghi như sau:

```text
Nhóm = NB01, NB02, NB03
Lượt = LK7
Kết quả = K0, K1
Liên hệ chung = LH-A; không giữ LH-B
Công nợ nhóm = 100000 điểm; không ghi nguồn
GT0 đã được thay thế, không còn bản đối chiếu
```

Tìm ít nhất năm lỗi độc lập. Với mỗi lỗi, ghi một khẳng định kiểm thử đủ cụ thể để phát hiện lỗi; không chỉ ghi “thiếu audit” hoặc “sai dữ liệu”.

### Đề C: Thêm lineage rồi dựng lại

Lấy GT1 cơ sở đã hợp lệ, thêm K2 với PD-K đúng phạm vi. Lập bảng dựng lại nguồn. Trả lời:

- K2 nằm ở nhánh nào? Vì sao không thuộc LK2?
- K1 còn hay bị xóa?
- CN-A có thay đổi không?
- Nếu bỏ PD-K thì bảng kỳ vọng khác ở đâu?

### Đề D: Thiết kế bảng quyết định và biên bản bàn giao

Dùng GT0 cố định: NB01/LK7/K1; NB02/LK2/K0 cùng một CN-A 100000 điểm không quy đổi; LK7 có công nợ `NOT_SPECIFIED`; NB03/DD-C đứng riêng. XN-A chỉ xác nhận cặp NB01/NB02. Mỗi dòng sau là một bản giấy độc lập:

| Dòng | Bằng chứng được phát | Đề xuất cần đánh giá |
|---|---|---|
| D1 | XN-A và PD-A độc lập, cùng đúng cặp | Lập nhóm NB01/NB02, không K2 |
| D2 | XN-A đúng cặp; PD-A do chính người đề xuất tự ghi | Lập nhóm NB01/NB02 |
| D3 | XN-A đúng cặp; PD-A độc lập đúng cặp; không có PD-K | Lập nhóm và tự thêm K2 nối K1 |
| D4 | XN-A/PD-A đúng cặp; PD-K đúng nhánh NB01/LK7/K1 | Lập nhóm, thêm K2 và dựng lại hai nhánh |

Đầu ra: (1) bảng bốn dòng ghi quyết định riêng cho nhóm và K2, bằng chứng thiếu/sai, chuỗi kết quả phải giữ; (2) mẫu biên bản giấy dùng chung có ít nhất sáu ô kiểm soát, đủ để người nhận phát hiện tráo nguồn, đếm trùng CN-A, thay `NOT_SPECIFIED` và mở rộng phạm vi đọc. Không bổ sung dữ kiện định danh, nội dung K hoặc người trả thực tế.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý đối chiếu đề A, B, C và D</summary>

**Đề A:** GT0 có NB01/LK7/K1 và NB02/LK2/K0; CN-A gắn NB02/LK2, cố định 100000 điểm không quy đổi. GT1 cơ sở thêm quan hệ nhóm NB01/NB02 với NB01 làm đầu mối hiển thị nhưng không đổi nguồn. NB03/DD-C vẫn riêng. Khi dựng lại, thu được đúng hai chuỗi nguồn và các nhãn HT-A/LH-A, HT-B/LH-B; dữ liệu công nợ LK7 vẫn `NOT_SPECIFIED`.

**Đề B:** Có thể phát hiện ít nhất sáu lỗi:

1. NB03 bị đưa vào ngoài phạm vi XN-A/PD-A; khẳng định NB03 không thuộc nhóm phải thất bại.
2. LK2 biến mất; khẳng định tập lượt bằng `{LK7, LK2}` phải thất bại.
3. K0/K1 chỉ được liệt kê, không có đủ liên kết nguồn; khẳng định K0→LK2/NB02 và K1→LK7/NB01 không kiểm chứng được.
4. LH-B bị bỏ; khẳng định giữ nhãn liên hệ theo từng nguồn phải thất bại.
5. CN-A mất mã và nguồn; khẳng định một thẻ CN-A thuộc NB02/LK2 không kiểm chứng được. Con số 100000 còn đúng không cứu được lỗi mất nguồn.
6. GT0 bị thay thế; khẳng định đọc lại được bản trước để so sánh và dựng lại phải thất bại.

**Đề C:** K2 nối tiếp K1 trong nhánh NB01/LK7 theo PD-K. Giữ K1, K2 và quan hệ giữa chúng; không có quan hệ nào cho phép gắn K2 vào K0/LK2. CN-A giữ nguyên NB02/LK2 và 100000 điểm. Bỏ PD-K thì không chấp nhận K2; kỳ vọng quay về GT1 cơ sở đối với nhánh kết quả, không tự tạo lineage mới.

**Đề D:**

| Dòng | Quyết định về nhóm | Quyết định về K2 và chuỗi phải giữ | Giải thích |
|---|---|---|---|
| D1 | Chấp nhận GT1 cơ sở | Không có K2; NB01/LK7/K1 và NB02/LK2/K0 | Đủ hai bằng chứng cho nhóm, không có đầu vào thêm phiên bản |
| D2 | Chưa chấp nhận GT1; giữ GT0 | Không có K2; giữ hai chuỗi GT0 | PD-A không độc lập; XN-A không thay được phê duyệt |
| D3 | Nhóm đủ điều kiện, nhưng toàn bản đề xuất chưa đạt | Chưa chấp nhận K2; bản đúng chỉ giữ GT1 cơ sở với K1 và K0 riêng | PD-A không bao phủ lineage; không nhận một bản chứa K2 chưa được duyệt chỉ vì phần nhóm đúng |
| D4 | Chấp nhận nhóm và biến thể có K2 | Dựng lại NB01/LK7/K1→K2; NB02/LK2/K0 | Có PD-K đúng nhánh nên giữ cả hai phiên bản K1, K2; K0 độc lập |

Mẫu biên bản có thể gồm tám ô: **mốc đầu vào/biến thể**, **cặp và đầu mối hiển thị**, **XN-A/PD-A và vai trò độc lập**, **bảng nguồn → thẻ và thẻ → nguồn**, **CN-A: nguồn/số thẻ/100000 điểm**, **LK7: `NOT_SPECIFIED`**, **nhãn nguồn và NB03 riêng**, **phạm vi đọc không đổi cùng kết luận chênh lệch**. Nếu có K2, ô biến thể ghi thêm PD-K và chuỗi K1→K2. Đây là các ô của sản phẩm giấy, không phải trường nhập vào phần mềm. CN-A không đổi ở cả bốn dòng vì không có dòng nào cho phép sửa thẻ điểm; không được dùng kết quả một dòng để bù cho dòng khác.

</details>

## Câu hỏi tự kiểm tra

1. Hai bộ nhãn liên hệ khác nhau có tự phủ nhận xác nhận cùng chủ thể của NB01/NB02 trong bài không? Vì sao vẫn phải giữ cả hai?
2. Vì sao “có hai thẻ kết quả trước và sau” chưa đủ chứng minh fixture đạt?
3. Chọn NB01 làm đầu mối hiển thị có khiến NB01 trở thành nguồn ban đầu của LK2 không?
4. `NOT_SPECIFIED` khác số 0 như thế nào khi người học viết nhận xét về CN-A và toàn nhóm?
5. Phê duyệt lập nhóm, bằng chứng lineage và phạm vi đọc bộ thẻ khác nhau ở điểm nào?
6. Vì sao dựng lại nguồn không phải là xóa toàn bộ lịch sử sau GT0 hoặc tạo bản sao các thẻ?

<details>
<summary>Mở đáp án gợi ý sáu câu tự kiểm tra</summary>

1. **Không tự phủ nhận.** XN-A là dữ kiện xác nhận mô phỏng đã cho; nhãn liên hệ không thay thế kết luận đó. Giữ LH-A và LH-B cùng nguồn vì bài không có quyết định chọn nhãn thắng và cần dựng lại được dữ kiện gốc.
2. **Số lượng không kiểm tra quan hệ.** K0 có thể bị tráo sang LK7 mà số thẻ vẫn bằng hai; phải đối chiếu cả K1/LK7/NB01 và K0/LK2/NB02 theo hai chiều.
3. **Không.** Đầu mối hiển thị chỉ gom cách nhìn các tham chiếu được duyệt. LK2 vẫn có nguồn NB02; nếu đổi nguồn thành NB01 sẽ không dựng lại được đúng nhánh ban đầu.
4. **Chưa có dữ kiện không phải giá trị bằng không.** Chỉ xác định được một CN-A 100000 điểm ở NB02/LK2; không có căn cứ kết luận tổng nghĩa vụ của cặp, bù trừ hoặc chỉ định bên trả.
5. **Chúng có phạm vi riêng.** XN-A/PD-A đủ điều kiện cho nhóm đúng cặp; PD-K riêng cho K2 nối K1. Không bằng chứng nào tự cấp quyền xem thêm dữ liệu; người học vẫn chỉ đọc bộ thẻ hư cấu được phát.
6. **Dựng lại là khôi phục quan hệ nguồn của đúng biến thể đầu vào.** Nếu đã có K2 hợp lệ thì giữ K1→K2 ở NB01, đồng thời giữ lịch sử GT0/GT1. Viết lại tham chiếu mã không sinh thẻ mới, vì nhân bản sẽ làm sai kiểm kê và CN-A dễ bị đếm trùng.

</details>

## Checklist trước khi xuất bản

Bộ thẻ đạt yêu cầu của bài khi một người khác có thể dùng đúng dữ kiện đã cho để đối chiếu được cả ba việc: **giữ hai chuỗi nguồn**, **lập nhóm hiển thị có điều kiện**, và **dựng lại từng nhánh mà không mất phiên bản**. Số lượng thẻ đúng nhưng liên kết sai vẫn là không đạt.

Trước khi nộp bản giấy, tự kiểm:

- [ ] Có GT0 và GT1 tách biệt; không xóa hay viết đè bảng trước.
- [ ] NB01/NB02 chỉ được lập nhóm khi XN-A và PD-A đúng phạm vi; NB03 không tự gộp.
- [ ] LK7/K1 thuộc nguồn NB01; LK2/K0 thuộc nguồn NB02 ở mọi bảng.
- [ ] Cả hai bộ nhãn liên hệ còn theo nguồn, không chọn ngầm nhãn thắng.
- [ ] CN-A vẫn một thẻ, 100000 điểm không quy đổi, nguồn NB02/LK2; không gán người trả hoặc suy ra tổng công nợ.
- [ ] `NOT_SPECIFIED` không bị thay bằng 0.
- [ ] K2 chỉ xuất hiện trong biến thể có PD-K; K1 vẫn còn và K0 không bị cuốn vào chuỗi đó.
- [ ] Bảng dựng lại giữ đủ chuỗi K1 hoặc K1→K2 tùy đầu vào.
- [ ] Từ từng nguồn lần được tới các thẻ, và từ mỗi thẻ lần ngược được về đúng nguồn duy nhất trong fixture.
- [ ] Dựng lại chỉ dùng tham chiếu thẻ đã có; không tạo bản sao hoặc mở rộng phạm vi đọc.
- [ ] Không có dữ liệu thực, nội dung kết quả chuyên môn, thao tác hệ thống, giao dịch tiền hoặc quyết định chăm sóc.

Điểm quan trọng nhất không phải là viết được câu “hai hồ sơ đã gộp”, mà là thiết kế được **bằng chứng trước/sau đủ chặt để phát hiện mọi sự tráo nguồn, mất phiên bản và đếm trùng** ngay trên dữ liệu hư cấu.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu **khái niệm** về hồ sơ, lượt và nguồn gốc phiên bản. GT0/GT1, XN-A/PD-A/PD-K, các mã thẻ và 100000 điểm là quy ước riêng của bài; không phải ví dụ chuẩn FHIR hay quy trình do các nguồn quy định. Không triển khai giao diện, tích hợp, gộp thật hoặc thử nghiệm trên dữ liệu thực từ các tài liệu này.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra mục **Linking Patients** và **Merging records** để phân biệt quan hệ giữa hồ sơ cùng chủ thể với việc di chuyển dữ liệu; đặc tả không quy định chức năng gộp hoàn chỉnh.
2. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra **Boundaries and Relationships** để phân biệt lượt với lịch hẹn; giúp tránh tự suy ra LK từ một thẻ lịch hoặc gộp hai loại thẻ.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra **Scope and Usage**, **Boundaries and Relationships** để đối chiếu khái niệm ghi nguồn gốc của đối tượng/phiên bản và các bên tham gia tạo lập; hỗ trợ lý giải tại sao phải giữ K1, nguồn K2 và bằng chứng riêng.
