# Điều chỉnh kết quả đã đưa vào bảng điểm tích lũy

> **Trọng tâm bài học:** Lần theo một quyết định sửa điểm đã có hiệu lực từ đúng lần thi/lần đăng ký đến kết quả được chọn, GPA, tín chỉ đạt và bản bảng điểm phát hành. **Nguyên tắc cốt lõi:** Chỉ công bố kết quả tổng hợp được truy nguyên theo chương trình của khóa và phiên bản chính sách của cơ sở; việc tính lại chỉ số không tự trao quyền đảo các quyết định học vụ đã ban hành.

## Mục tiêu học tập

- Phân biệt kết quả lần thi, kết quả lần đăng ký và đóng góp được chọn trên bảng điểm tích lũy.
- Xác định cơ sở đào tạo, chương trình của khóa và phiên bản chính sách dùng cho một đợt điều chỉnh.
- Tính và đối chiếu điểm chất lượng, tín chỉ tham gia GPA, GPA hiển thị và tín chỉ đạt trước/sau điều chỉnh.
- Thiết kế dấu vết thay thế bảng điểm, kiểm soát yêu cầu lặp và xung đột phiên bản nguồn.
- Khoanh vùng tác động đến tiên quyết, học lại, công nhận tín chỉ và tốt nghiệp để chuyển đúng thủ tục, đúng thẩm quyền.

## 1. Bài toán không kết thúc ở ô điểm được sửa

Một quyết định phúc khảo có thể làm thay đổi điểm thi, nhưng bảng điểm tích lũy thường không lấy trực tiếp điểm thi đó. Kết quả phải đi qua cách tính điểm học phần, quy tắc chọn lần học được tính, quy tắc công nhận tín chỉ và cách tổng hợp theo chương trình áp dụng cho sinh viên.

Vì vậy, “đã sửa điểm” và “đã điều chỉnh bảng điểm tích lũy” là hai kết quả nghiệp vụ khác nhau. Hồ sơ phúc khảo có thể đã được duyệt trong khi bảng điểm sinh viên nhìn thấy vẫn là bản cũ; ngược lại, một bảng tổng hợp bị sửa bằng tay có thể không còn khớp với kết quả gốc và quyết định được phê duyệt.

Trong phạm vi quản lý đào tạo, điều chỉnh kết quả tích lũy là quá trình đưa một thay đổi hợp lệ của kết quả học tập vào các số liệu tổng hợp có liên quan, đồng thời bảo toàn lịch sử và kiểm soát những quyết định đã dựa trên số liệu cũ.

Các con số và quy định trong ví dụ dưới đây là **giả định học tập của một cơ sở đào tạo hư cấu**, không phải quy chế chung cho mọi trường.

## 2. Phân biệt các đối tượng trước khi điều chỉnh

### 2.1. Chuỗi dữ liệu từ lần thi đến tích lũy

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ định danh |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục; có thể có các phiên bản về số tín chỉ, nội dung | `HP-CSDL`, phiên bản `2024` |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch, giảng viên, danh sách học | `CSDL-01-2025-1` |
| Kỳ học | Khoảng học vụ mà lần đăng ký và kết quả được ghi nhận | `2025-1` |
| Lần đăng ký | Việc một sinh viên đăng ký vào lớp học phần cụ thể; học lại tạo một lần đăng ký khác | `DK-781` |
| Lần thi | Một lần đánh giá theo quy định trong hoặc gắn với lần đăng ký; không đồng nghĩa với một lần học mới | `THI-781-01` |
| Kết quả học phần của lần đăng ký | Kết quả tổng hợp từ các thành phần đánh giá theo công thức áp dụng | `KQ-781`, phiên bản `v2` |
| Khoản công nhận tín chỉ | Kết quả được công nhận từ học tập trước đó hoặc nguồn khác, có căn cứ riêng | `CNTC-204` |
| Mục trên bảng điểm tích lũy | Cách trình bày kết quả và đóng góp của nó theo chính sách tổng hợp | Hàng của `DK-781`, hoặc một nhóm các lần học cùng học phần |

Khi điểm của `THI-781-01` thay đổi, không được tìm một hàng có cùng tên “Cơ sở dữ liệu” rồi ghi đè. Sinh viên có thể có nhiều lần đăng ký, mỗi lần có nhiều lần thi, và chỉ một số kết quả đóng góp vào chỉ số tích lũy hiện tại.

### 2.2. Ba loại thay đổi cần tách riêng

1. **Thay đổi kết quả gốc:** điểm thành phần hoặc kết quả học phần đã được phê duyệt thay đổi, ví dụ do phúc khảo hoặc sửa lỗi nhập liệu.
2. **Sửa lỗi tổng hợp:** kết quả gốc đúng nhưng bảng điểm áp dụng sai quy tắc, ví dụ tính hai lần tín chỉ của cùng một học phần học lại.
3. **Thay đổi chính sách có căn cứ áp dụng:** kết quả gốc không đổi, nhưng có quyết định áp dụng một phiên bản quy tắc khác cho một phạm vi xác định.

Không gộp cả ba thành một thao tác “sửa GPA”. Mỗi loại có căn cứ, phạm vi phê duyệt và lịch sử cần lưu khác nhau. Đặc biệt, đợt sửa một điểm không phải là cơ hội tự động chuyển sinh viên sang quy chế mới nhất.

## 3. Chính sách tích lũy phải có phạm vi và phiên bản

Trước khi tính lại, cần xác định ít nhất cơ sở đào tạo, bậc hoặc hệ đào tạo, chương trình, khóa tuyển sinh và phiên bản chính sách áp dụng. Nếu sinh viên chuyển chương trình hoặc thuộc diện chuyển tiếp quy chế, cần có căn cứ cho việc chọn chương trình và chính sách ở từng phạm vi tính.

Các câu hỏi nghiệp vụ cần được trả lời bằng quy định của đúng cơ sở:

| Nhóm quy định | Cần làm rõ trước khi tổng hợp |
|---|---|
| Số tín chỉ | Dùng số tín chỉ của phiên bản học phần đã học hay quy đổi theo chương trình đích? |
| Thang điểm | Ánh xạ điểm chữ, điểm số và điểm hệ 4 theo bảng nào? |
| Học lại, học cải thiện | Lấy lần cao nhất, lần sau cùng, kết quả thay thế đã duyệt hay cách khác? |
| Thi lại | Lần thi nào được dùng để hình thành kết quả của cùng lần đăng ký? Có giới hạn điểm không? |
| Học phần tương đương | Hai mã học phần có cùng được tính cho một yêu cầu hay phải chọn một? |
| Công nhận tín chỉ | Có cộng tín chỉ tích lũy không? Có tham gia GPA không? Dùng mức điểm nào nếu có? |
| Điểm chưa hoàn tất | Kết quả tạm thời, hoãn thi, chưa có điểm được xử lý ra sao? |
| Làm tròn | Làm tròn ở bước nào, bao nhiêu chữ số, theo phương pháp nào? |
| Mốc hiệu lực | Thay đổi được phản ánh vào kỳ gốc, kỳ xử lý hay cả hai cách nhìn? |
| Kết quả đã khóa | Ai được mở điều chỉnh? Cần phê duyệt bổ sung khi đã xét tốt nghiệp không? |

Một dấu vết tính toán có thể ghi:

```text
Cơ sở: Đại học Minh Lộ (hư cấu)
Sinh viên: SV-K24-017
Chương trình áp dụng: CNTT-K24, phiên bản CT-2024.1
Chính sách tích lũy: TL-2024.2, áp dụng cho khóa K24
Quy tắc bảng điểm: BD-2024.1
Quyết định điều chỉnh: QD-DC-087
Kết quả nguồn: KQ-781/v1 -> KQ-781/v2
```

Trong ví dụ này, chương trình của khóa giúp xác định học phần thỏa mãn yêu cầu nào và quan hệ tương đương nào được dùng. Chính sách tích lũy quyết định cách chọn kết quả và tính chỉ số. Hai phạm vi này liên quan nhưng không thay thế nhau.

## 4. Bảng điểm tích lũy là dữ liệu dẫn xuất có lịch sử

### 4.1. Không coi GPA là nguồn sự thật

Thông thường, có thể nhìn dữ liệu theo ba tầng:

```mermaid
flowchart TD
    A["Điểm thành phần và lần thi có hiệu lực"] --> B["Kết quả học phần của lần đăng ký"]
    B --> C["Chọn đóng góp cho từng yêu cầu chương trình"]
    D["Khoản công nhận tín chỉ hợp lệ"] --> C
    E["Chương trình của khóa và nhóm tương đương"] --> C
    F["Chính sách chọn lần học và tổng hợp có phiên bản"] --> C
    C --> G["Tính GPA và tín chỉ đạt"]
    G --> H["Đối chiếu trước sau và khoanh vùng hệ quả"]
    H --> I["Phê duyệt công bố đúng thẩm quyền"]
    I --> J["Bảng điểm hiện hành và bản phát hành mới"]
    H --> K["Chuyển thủ tục học vụ hoặc tốt nghiệp riêng"]
```

Nếu người xử lý chỉ sửa GPA từ `2,84` thành `3,07`, hệ thống không giải thích được thay đổi đến từ đâu. Lần đồng bộ tiếp theo có thể tính trở lại giá trị cũ. Tương tự, sửa điểm hiển thị nhưng giữ nguyên trạng thái “không đạt” khiến tín chỉ tích lũy và điều kiện tiên quyết sai lệch.

### 4.2. Giữ được cả hiện tại và điều đã từng được phát hành

Cần phân biệt ít nhất ba cách nhìn:

- **Bảng điểm tích lũy hiện hành:** kết quả đang có hiệu lực sau các điều chỉnh đã duyệt.
- **Ảnh chụp tại thời điểm xét:** tập dữ liệu mà một đợt xét học vụ, học bổng hoặc tốt nghiệp đã dùng.
- **Bản bảng điểm đã phát hành:** tài liệu có mã phát hành, ngày phát hành và người ký hoặc cơ chế xác thực.

Một bản phát hành cũ không tự biến thành bản mới chỉ vì dữ liệu hiện hành đổi. Nó vẫn phải được truy nguyên như tài liệu đã phát hành, đồng thời được đánh dấu thay thế, thu hồi hoặc giữ nguyên theo quyết định có thẩm quyền. Không âm thầm sửa nội dung của cùng một tệp đã ký rồi giữ nguyên mã phát hành.

Cũng cần tách **thời điểm nghiệp vụ có hiệu lực** và **thời điểm ghi nhận vào hệ thống**. Ví dụ, quyết định được ghi nhận ngày 18/03 nhưng điều chỉnh kết quả thuộc kỳ `2025-1`. Hệ thống phải trả lời được cả “hiện nay kết quả kỳ đó là gì?” và “tại ngày xét trước đây, nhà trường đã sử dụng dữ liệu nào?”.

## 5. Khoanh vùng tác động trước khi công bố

### 5.1. Không phải thay đổi điểm nào cũng làm đổi GPA

Một điểm được sửa có thể:

- Không làm đổi kết quả học phần vì công thức tổng hợp và làm tròn vẫn cho cùng kết quả.
- Làm đổi điểm học phần nhưng không làm đổi kết quả đang được chọn tính tích lũy, vì một lần học khác vẫn được chọn.
- Làm đổi kết quả được chọn, kéo theo thay đổi điểm chất lượng và GPA.
- Làm đổi đạt hoặc không đạt, kéo theo thay đổi tín chỉ tích lũy và điều kiện học phần sau.
- Chỉ làm đổi cách trình bày, ví dụ sửa một chú thích, nhưng vẫn cần kiểm soát tài liệu phát hành.

Do đó, cần một bản so sánh trước và sau thay vì suy luận “điểm tăng thì GPA chắc chắn tăng”.

### 5.2. Ma trận tác động

| Đối tượng | Điều cần kiểm tra | Cách xử lý phù hợp |
|---|---|---|
| Kết quả lần đăng ký | Điểm tổng, điểm chữ, điểm hệ 4, trạng thái đạt | Tính lại theo đúng công thức của lần học |
| Kết quả được chọn | Lần học nào được tính trước và sau | Áp dụng lại quy tắc chọn lần học, không chỉ thay ô điểm |
| Tích lũy theo chương trình | Tín chỉ được công nhận cho từng yêu cầu | Kiểm tra khóa, phiên bản chương trình, nhóm tương đương |
| GPA kỳ và tích lũy | Tử số, mẫu số và làm tròn | Tính lại các phạm vi thực sự phụ thuộc vào kết quả |
| Điều kiện tiên quyết | Đăng ký tiếp theo có còn hợp lệ không | Đưa vào quy trình rà soát; không tự hủy đăng ký đã có |
| Cảnh báo học vụ, học bổng | Đợt xét nào dùng số liệu cũ | Xác định cần giữ nguyên hay xét điều chỉnh theo chính sách |
| Xét tốt nghiệp | Hồ sơ đang xét, đã duyệt hay đã cấp bằng | Chuyển đúng thẩm quyền và thủ tục, không tự đảo quyết định |
| Học phí | Có phát sinh học lại, hoàn phí hoặc điều chỉnh thu không | Mở nghiệp vụ tài chính riêng nếu có căn cứ; không suy ra từ GPA |
| Bảng điểm đã phát hành | Có cần phát hành thay thế, thu hồi hoặc thông báo không | Quản lý phiên bản và phê duyệt phát hành |

Phạm vi tính lại có thể bao gồm kỳ gốc và các mốc tích lũy sau kỳ đó. Tuy nhiên, tính lại một chỉ số hiện hành không đồng nghĩa được phép viết lại mọi ảnh chụp lịch sử hoặc mọi quyết định đã ban hành.

## 6. Luồng xử lý điều chỉnh có kiểm soát

### Bước 1: Tiếp nhận căn cứ đã có hiệu lực

Hồ sơ cần liên kết tới quyết định phúc khảo hoặc sửa điểm đã được duyệt, người có thẩm quyền, phạm vi được sửa, kết quả trước và sau. Đơn phúc khảo mới nộp hoặc kết quả chấm lại chưa được duyệt chưa đủ để công bố lại bảng điểm.

Hệ thống phải kiểm tra quyết định chưa bị hủy, không bị áp dụng hai lần và đúng đối tượng. Quyền sửa điểm thành phần không mặc nhiên bao gồm quyền phát hành lại bảng điểm hoặc thay đổi quyết định tốt nghiệp.

### Bước 2: Xác nhận kết quả nguồn và phiên bản đang dùng

Đối chiếu sinh viên, học phần và phiên bản, lớp học phần, kỳ học, lần đăng ký, lần thi hoặc khoản công nhận tín chỉ. Kiểm tra kết quả hiện tại có đúng phiên bản mà quyết định dự kiến điều chỉnh hay không.

Nếu hồ sơ duyệt từ `KQ-781/v1` nhưng kết quả hiện tại đã là `v2` do một quyết định khác, phải xử lý xung đột trước. Không tiếp tục với giả định rằng hai thay đổi độc lập chỉ vì chúng được nhập bởi hai người khác nhau.

### Bước 3: Lập phương án tính lại

Tạo kết quả dự kiến, chạy lại việc chọn lần học và tổng hợp theo chính sách đã xác định. Phương án cần chỉ ra:

- Những dữ liệu nguồn nào thay đổi.
- Những chỉ số nào đổi và những chỉ số nào không đổi.
- Những mốc kỳ học hoặc chương trình nào chịu tác động.
- Những tài liệu và quyết định nào cần xem xét tiếp.

Không công bố phương án dự kiến như bảng điểm chính thức. Người học phải phân biệt được “đang tính lại”, “đã tính xong chờ phê duyệt” và “đã công bố”.

### Bước 4: Phê duyệt tác động theo đúng thẩm quyền

Cơ sở đào tạo có thể yêu cầu phê duyệt riêng khi bảng điểm đã khóa, đã ký hoặc kết quả đã được dùng xét tốt nghiệp. Nếu người duyệt thấy phương án tính lại khác với dự kiến ban đầu, phải xử lý lại phạm vi duyệt thay vì mở rộng ngầm quyết định sửa một điểm.

### Bước 5: Áp dụng nhất quán và công bố phiên bản mới

Khi áp dụng, kết quả nguồn mới và các số liệu dẫn xuất tương ứng phải được liên kết bằng cùng một mã đợt điều chỉnh. Nếu hệ thống xử lý nền, cần ghi rõ phần nào đã có hiệu lực, phần nào còn đang cập nhật; không hiển thị một bảng điểm “hoàn tất” trong khi các hàng và tổng số còn khác phiên bản.

Nếu không thể hoàn tất toàn bộ trong một bước, hồ sơ nên vào trạng thái “lỗi đồng bộ/cần xử lý”, có cách chạy lại an toàn và người chịu trách nhiệm. Không đóng hồ sơ chỉ vì lệnh cập nhật điểm gốc đã thành công.

### Bước 6: Xử lý hệ quả và đóng hồ sơ

Phát hành hoặc thay thế bảng điểm nếu cần; thông báo cho đúng đối tượng; chuyển các tác động học vụ, tài chính, tốt nghiệp sang quy trình riêng. Có thể tách hai mốc:

- **Điều chỉnh bảng điểm hoàn tất:** dữ liệu và bản công bố đã thống nhất.
- **Hệ quả đã xử lý hết:** những thủ tục phát sinh đã được quyết định và ghi nhận.

Nếu còn một thủ tục xem xét tốt nghiệp chưa xong, hồ sơ không nên được mô tả chung là “mọi tác động đã hoàn tất”.

## 7. Sản phẩm mẫu: tính lại và công bố bảng điểm có kiểm soát

### 7.1. Chính sách giả định

Đại học Minh Lộ áp dụng `TL-2024.2` cho sinh viên `SV-K24-017` trong chương trình `CNTT-K24/CT-2024.1`:

- Với nhóm học phần học lại này, chọn kết quả đã có hiệu lực có điểm hệ 4 cao nhất; đồng điểm thì chọn lần đăng ký sau.
- Mỗi học phần chỉ đóng góp tín chỉ tích lũy một lần. Lần học không được chọn vẫn xuất hiện trong lịch sử.
- Kết quả không đạt có điểm `0` vẫn tham gia mẫu số GPA nếu đang là kết quả được chọn; không tạo tín chỉ tích lũy đạt.
- Kết quả được chọn có trạng thái đạt mới tạo tín chỉ tích lũy đạt.
- Tín chỉ được công nhận dạng `CR` thỏa mãn yêu cầu chương trình nhưng không tham gia GPA.
- GPA bằng tổng điểm chất lượng chia tổng tín chỉ tham gia GPA; điểm chất lượng của một kết quả bằng số tín chỉ nhân điểm hệ 4.
- Giữ độ chính xác khi tổng hợp; GPA hiển thị làm tròn hai chữ số thập phân theo phương pháp nửa lên. Các ngưỡng xét học vụ có quy tắc so sánh riêng, không tự dùng giá trị đã làm tròn để kết luận.

Đây chỉ là một bộ quy tắc minh họa. Cơ sở khác có thể chọn lần học sau cùng hoặc có cách xử lý điểm không đạt khác.

### 7.2. Trường hợp A: đổi GPA nhưng không đổi tín chỉ đạt

Trong phạm vi ví dụ, các học phần khác đã được chọn có tổng `17` tín chỉ tham gia GPA, tổng điểm chất lượng `50,8`, và đều đã đạt. Học phần `HP-CSDL/2024` có `3` tín chỉ, chưa có lần học khác. Phúc khảo làm kết quả của `DK-781` thay đổi từ `C = 2,0` sang `B+ = 3,5`; cả hai đều là đạt theo quy tắc giả định.

| Chỉ số | Trước điều chỉnh | Sau điều chỉnh |
|---|---:|---:|
| Tín chỉ tham gia GPA của CSDL | 3 | 3 |
| Điểm chất lượng CSDL | 3 × 2,0 = 6,0 | 3 × 3,5 = 10,5 |
| Tổng điểm chất lượng | 50,8 + 6,0 = 56,8 | 50,8 + 10,5 = 61,3 |
| Tổng tín chỉ tham gia GPA | 17 + 3 = 20 | 17 + 3 = 20 |
| GPA chưa làm tròn | 56,8 / 20 = 2,84 | 61,3 / 20 = 3,065 |
| GPA hiển thị | 2,84 | 3,07 |
| Tín chỉ tích lũy đạt trong phạm vi ví dụ | 20 | 20 |

Điểm chất lượng tăng `4,5`; tín chỉ đạt không tăng vì CSDL đã đạt từ trước. Nếu có thêm `6` tín chỉ `CR` được công nhận ngoài nhóm này, tổng tín chỉ tích lũy đạt là `26`, còn mẫu số GPA vẫn là `20`. Không được tính GPA thành `61,3 / 26`.

### 7.3. Trường hợp B: sửa một lần học nhưng kết quả tích lũy không đổi

Xét độc lập một sinh viên khác cùng bộ chính sách, với học phần `3` tín chỉ:

| Lần đăng ký | Kết quả trước sửa | Kết quả sau sửa |
|---|---|---|
| `DK-401`, kỳ `2024-2` | 2,0 | 2,5 |
| `DK-655`, kỳ `2025-1` | 3,0 | 3,0 |

Trước và sau sửa, `DK-655` vẫn được chọn vì có điểm cao hơn. Tổng đóng góp của học phần vẫn là `3` tín chỉ và `9,0` điểm chất lượng. Lịch sử `DK-401` phải được cập nhật theo quyết định hợp lệ, nhưng không có căn cứ tăng GPA hiện hành.

Nếu `DK-401` được sửa thành `3,5`, kết quả được chọn chuyển từ `DK-655` sang `DK-401`; điểm chất lượng tăng từ `9,0` lên `10,5`. Đây là đổi lựa chọn giữa hai lần đăng ký, không phải cộng thêm một học phần `3` tín chỉ nữa.

Ảnh chụp tích lũy cuối kỳ `2024-2` có phạm vi dữ liệu khác bảng tích lũy sau kỳ `2025-1`. Khi cần dựng lại cách nhìn theo từng kỳ, phải xác định cả phạm vi thời gian và chính sách dùng cho mỗi cách nhìn; không lấy một lần học ở kỳ tương lai để thay cho kết quả của kỳ trước mà không có quy tắc cho phép.

### 7.4. Trường hợp C: đổi từ không đạt sang đạt

Xét độc lập một học phần `3` tín chỉ, không có lần học khác. Kết quả được sửa từ `F = 0` sang `C = 2,0`. Theo bộ chính sách giả định ở trên:

- Tín chỉ tham gia GPA của học phần vẫn là `3` trước và sau.
- Điểm chất lượng tăng từ `0` lên `6,0`.
- Tín chỉ tích lũy đạt tăng `3`.
- Trạng thái hoàn thành yêu cầu học phần trong chương trình thay đổi nếu học phần đó đúng phiên bản hoặc được công nhận tương đương hợp lệ.

Không được áp dụng cách tính này cho nơi loại điểm không đạt khỏi mẫu số GPA. Khi chưa biết quy tắc của cơ sở đào tạo, chỉ kết luận được rằng phải tính lại theo chính sách, chưa thể khẳng định mẫu số giữ nguyên.

### 7.5. Hồ sơ đầu-cuối hoàn chỉnh cho trường hợp A

Áp dụng riêng trường hợp A, không cộng các tình huống B, C hoặc khoản `CR` tùy chọn vào ca này. Đầu vào là sinh viên `SV-K24-017` tại Đại học Minh Lộ, chương trình `CNTT-K24/CT-2024.1`, chính sách `TL-2024.2` và quy tắc bảng điểm `BD-2024.1`. Quyết định `QD-DC-087` đã có hiệu lực, cho phép sửa kết quả `KQ-781/v1` thành `KQ-781/v2` của lần đăng ký `DK-781`, lớp `CSDL-01-2025-1`, kỳ `2025-1`, học phần `HP-CSDL/2024`. Kết quả học phần đã được xác nhận đổi từ `C = 2,0` sang `B+ = 3,5`; không phải yêu cầu tự suy lại công thức từ một điểm thi chưa duyệt.

Giả định bổ sung của ca mẫu: bản cũ `BD-CSDL-01` đã phát hành; người có thẩm quyền đã duyệt phương án thay thế bằng `BD-CSDL-02`. Quyết định sửa điểm không tự bao gồm quyền thay thế này. Chưa có quyết định xét lại học bổng hay tốt nghiệp.

**Sản phẩm đầu ra: phiếu đối chiếu đợt điều chỉnh `DC-087`**

| Thành phần hồ sơ | Kết quả hoàn chỉnh cần lưu |
|---|---|
| Căn cứ và phạm vi | `QD-DC-087`, `SV-K24-017`, `DK-781`, `HP-CSDL/2024`, kỳ `2025-1`; nguồn `KQ-781/v1 → v2` |
| Chính sách tính | `CNTT-K24/CT-2024.1`, `TL-2024.2`, `BD-2024.1` của Đại học Minh Lộ |
| Kết quả được chọn | Trước: `DK-781/KQ-781/v1`; sau: `DK-781/KQ-781/v2`, không tạo lần đăng ký mới |
| Đóng góp học phần | Trước: `3` tín chỉ GPA, `6,0` điểm chất lượng, `3` tín chỉ đạt; sau: `3`, `10,5`, `3` |
| Tổng trong phạm vi | Trước: `20` tín chỉ GPA, `56,8` điểm chất lượng, GPA `2,84`, `20` tín chỉ đạt; sau: `20`, `61,3`, GPA `3,07`, `20` tín chỉ đạt |
| Công bố | Chỉ công bố khi hàng học phần và các tổng cùng phản ánh đợt `DC-087`; trạng thái điều chỉnh bảng điểm: hoàn tất sau kiểm chứng |
| Bản phát hành | `BD-CSDL-01` giữ nguyên nội dung đã phát hành và truy nguyên được, ghi trạng thái đã thay thế; `BD-CSDL-02` liên kết bản cũ và căn cứ phê duyệt phát hành |
| Hệ quả | Đợt học bổng/tốt nghiệp từng dùng bản cũ được liệt kê để rà soát nếu có; không tự đổi quyết định. Hồ sơ hệ quả chưa được gọi là hoàn tất khi chưa có kết luận |

**Bộ quy tắc nghiệm thu cho phiếu mẫu**

| Mã | Given – When – Then |
|---|---|
| MS-01 | **Given** quyết định hiệu lực khớp nguồn `v1` và có phê duyệt phát hành, **When** áp dụng `DC-087`, **Then** lưu `v2`, tính đủ các tổng trong phiếu và chỉ công bố một tập dữ liệu nhất quán. |
| MS-02 | **Given** `DC-087` đã áp dụng với cùng nội dung, **When** nhận lại `QD-DC-087` cho cùng phạm vi, **Then** trả hồ sơ đã có, không tăng thêm `4,5` điểm chất lượng hay tạo bản phát hành mới. |
| MS-03 | **Given** nguồn hiện tại đã thành `v3` do quyết định khác trước lúc áp dụng, **When** xử lý hồ sơ duyệt trên `v1`, **Then** dừng công bố, ghi xung đột và yêu cầu xác minh; các tổng trên phiếu chỉ còn là dự kiến. |
| MS-04 | **Given** đã cập nhật nguồn nhưng tổng chưa đồng bộ, **When** sinh viên xem bảng điểm, **Then** không gắn nhãn hoàn tất cho tập trộn phiên bản; hiển thị trạng thái xử lý và cho phép chạy lại an toàn. |

**Vì sao thiết kế như vậy?**

1. Định danh đến lần đăng ký và phiên bản kết quả giúp tránh sửa nhầm lần học lại; mã học phần hoặc tên học phần riêng lẻ không đủ nhận diện nguồn.
2. Lưu cả đóng góp và tổng trước/sau giúp kiểm chứng GPA tăng do điểm chất lượng, không phải do cộng lại tín chỉ đã đạt; giá trị `3,07` một mình không chứng minh phép tính đúng.
3. Tách bản hiện hành với bản đã phát hành giữ được chứng cứ của quyết định cũ; thay nội dung tệp đã ký sẽ làm mất khả năng giải trình.
4. Tách hoàn tất bảng điểm khỏi xử lý hệ quả tránh việc một phép tính tự động trở thành quyết định cấp bằng, thu hồi chỗ học hoặc hoàn học phí.

Nhánh ngoại lệ MS-03 và MS-04 là điều kiện chặn kết thúc hồ sơ, không phải lỗi có thể bỏ qua để đạt thời hạn công bố. Người xử lý phải kiểm chứng lại tập nguồn còn hiệu lực trước lần chạy tiếp theo.

## 8. Các tình huống cần thiết kế riêng

### 8.1. Điểm giảm sau phúc khảo

Không mặc định kết quả phúc khảo luôn tăng. Nếu quyết định hợp lệ làm một học phần từ đạt thành không đạt, cần tính lại tín chỉ đạt, kết quả được chọn và các điều kiện liên quan. Việc có cho phép giảm điểm sau phúc khảo, xử lý quyền lợi đã phát sinh ra sao phải theo quy định cụ thể.

Ví dụ, sinh viên đã đăng ký học phần nâng cao nhờ điều kiện tiên quyết từ điểm cũ. Hệ thống nên phát hiện và chuyển rà soát, không tự hủy chỗ học. Nếu phải xử lý đăng ký, cần tuân thủ chính sách và thẩm quyền; chỗ vừa giải phóng cũng không được cấp tùy tiện cho người khác ngoài cơ chế danh sách chờ đã quy định. Điểm được sửa không phải quyền vượt điều kiện trùng lịch hay quyền giành suất cuối.

### 8.2. Nhiều lần thi trong cùng lần đăng ký

Sửa điểm của một lần thi không đồng nghĩa tạo một lần học mới. Cần xác định lần thi được dùng, quy tắc thay thế điểm, điều kiện dự thi và công thức kết quả học phần. Một lần thi đã bị thay thế có thể thay đổi trong lịch sử nhưng không ảnh hưởng kết quả học phần hiện hành.

### 8.3. Công nhận tín chỉ và học phần tương đương

Quyết định sửa điểm tại đơn vị cấp kết quả không mặc nhiên sửa khoản công nhận tín chỉ tại chương trình đích. Phải xác định cơ sở đào tạo đang ghi nhận kết quả có yêu cầu quyết định công nhận điều chỉnh hay không, và khoản đó có tham gia GPA không.

Nếu hai mã học phần cùng thỏa mãn một yêu cầu trong chương trình của khóa, không cộng trùng tín chỉ chỉ vì bảng điểm có hai hàng. Quan hệ tương đương phải dựa vào phiên bản chương trình hoặc quyết định hợp lệ, không chỉ dựa trên tên giống nhau.

### 8.4. Kết quả đã dùng xét tốt nghiệp

Nếu hồ sơ đang xét, có thể cần tạm dừng kết luận để dùng số liệu mới. Nếu đã có quyết định tốt nghiệp hoặc đã cấp bằng, thay đổi điểm phải đi qua thủ tục của đúng cơ sở và quy định áp dụng. Hệ thống không được tự thu hồi bằng, hạ xếp loại hoặc đổi văn bằng chỉ bằng một lần chạy lại GPA.

Trong cả hai trường hợp, cần lưu mã đợt xét, phiên bản dữ liệu đã dùng, quyết định điều chỉnh và người chịu trách nhiệm xử lý tiếp. Một kết quả mới vượt ngưỡng không đủ để kết luận đã đủ điều kiện tốt nghiệp nếu còn yêu cầu khác chưa được kiểm chứng.

### 8.5. Dữ liệu đang chuyển hệ thống hoặc đã lưu trữ

Nếu hồ sơ cũ chỉ có kết quả học phần mà không có điểm từng thành phần, không tự dựng lại điểm nguồn để hợp thức hóa thay đổi. Phải nêu giới hạn dữ liệu, xác định chứng từ và cấp có thẩm quyền cho phép điều chỉnh ở tầng kết quả học phần. Bản tổng hợp mới vẫn cần truy nguyên được nguồn và lý do, kể cả khi nguồn là hồ sơ lưu trữ được xác nhận.

## 9. Đồng thời, lặp yêu cầu và lỗi giữa chừng

### 9.1. Hai thay đổi cùng chạm một bảng điểm

Một quyết định phúc khảo và một quyết định công nhận tín chỉ có thể được xử lý gần nhau cho cùng sinh viên. Nếu cả hai đọc một tổng cũ rồi lần lượt ghi tổng mới, thay đổi sau có thể làm mất tác động của thay đổi trước.

Yêu cầu nghiệp vụ cần thể hiện:

- Bản tính phải biết mình dựa trên tập phiên bản nguồn nào.
- Trước khi công bố, nếu nguồn liên quan đã đổi thì phải tính lại hoặc xử lý xung đột.
- Không chỉ cộng chênh lệch vào GPA đã làm tròn. Cần tổng hợp lại từ các đóng góp hợp lệ, hoặc có cơ chế cập nhật tương đương được kiểm soát đầy đủ.
- Không để bản bảng điểm mới dùng điểm của đợt này nhưng tổng tín chỉ của đợt khác mà vẫn mang trạng thái chính thức.

### 9.2. Cùng quyết định được gửi lại

Mã quyết định kết hợp với phạm vi điều chỉnh cần giúp nhận diện yêu cầu đã áp dụng. Gửi lại cùng yêu cầu không được cộng thêm tín chỉ, tạo thêm một lần học hay phát hành hai bản thay thế không cần thiết.

Nếu cùng mã quyết định nhưng nội dung sau thay đổi, đó là xung đột cần xác minh, không phải một yêu cầu lặp hợp lệ. Nếu muốn hủy hoặc sửa quyết định đã áp dụng, cần một căn cứ mới liên kết với quyết định trước.

### 9.3. Hủy một điều chỉnh đã công bố

Không xóa dấu vết rồi trả dữ liệu về bản cũ. Cần ghi nhận quyết định hủy hoặc thay thế, tính lại từ tập nguồn đang có hiệu lực và phát hành bản phù hợp. Có thể đã có những thay đổi khác sau lần điều chỉnh trước, nên “khôi phục nguyên bản cũ” có nguy cơ làm mất kết quả hợp lệ mới hơn.

## 10. Thông tin cần lưu để giải trình

Một hồ sơ điều chỉnh không cần sao chép mọi dữ liệu cá nhân, nhưng cần đủ dấu vết để trả lời ai đã thay đổi gì, vì sao và ảnh hưởng đến đâu.

| Nhóm thông tin | Nội dung tối thiểu cần phân tích |
|---|---|
| Căn cứ | Mã quyết định, loại điều chỉnh, ngày hiệu lực, trạng thái hiệu lực, nơi lưu chứng từ |
| Đối tượng nguồn | Sinh viên, học phần và phiên bản, kỳ, lớp học phần, lần đăng ký, lần thi hoặc khoản công nhận |
| Chính sách | Cơ sở, chương trình của khóa, phiên bản quy tắc chọn lần học, thang điểm, tổng hợp và làm tròn |
| Trước và sau | Kết quả nguồn, kết quả được chọn, điểm chất lượng, tín chỉ tham gia GPA, tín chỉ đạt, GPA |
| Thẩm quyền | Người đề nghị, người phê duyệt, người áp dụng, quyền mở điều chỉnh sau khóa sổ nếu cần |
| Thời gian | Thời điểm nghiệp vụ hiệu lực, thời điểm ghi nhận, thời điểm công bố |
| Phát hành | Mã bản cũ và bản mới, quan hệ thay thế, trạng thái thu hồi/thay thế theo quy định |
| Hệ quả | Đợt xét bị ảnh hưởng, việc cần xử lý tiếp, người phụ trách, kết luận cuối |

Sinh viên cần thấy kết quả và trạng thái xử lý phù hợp; người có trách nhiệm giải trình cần xem được lịch sử. Không vì cần minh bạch mà công khai bài thi, lý do cá nhân hoặc dữ liệu của sinh viên khác cho người không có quyền.

Thông báo cho bên đã nhận bảng điểm không nên tự động gửi rộng cho mọi địa chỉ từng xuất hiện trong hồ sơ. Cần xác định đúng người nhận, thẩm quyền, mục đích và phạm vi dữ liệu theo quy trình phát hành của cơ sở đào tạo.

## 11. Quy tắc và tiêu chí nghiệm thu đặc thù

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| AC-01 | Đơn phúc khảo chưa có quyết định hiệu lực | Không thay bảng điểm chính thức; hồ sơ thể hiện đang xử lý |
| AC-02 | Quyết định nhắm sai lần thi hoặc lần đăng ký | Chặn áp dụng, chỉ rõ đối tượng không khớp |
| AC-03 | Điểm nguồn đã đổi từ phiên bản được duyệt | Phát hiện xung đột, không âm thầm ghi đè |
| AC-04 | Điểm học phần đổi nhưng không đổi lần học được chọn | Lịch sử nguồn đổi; tổng tích lũy chỉ đổi nếu đóng góp thực sự đổi |
| AC-05 | Lần học được chọn chuyển sang lần đăng ký khác | Tính lại đóng góp; không cộng hai lần tín chỉ cho cùng yêu cầu |
| AC-06 | Có tín chỉ `CR` không tham gia GPA | Tín chỉ đạt có thể tăng nhưng mẫu số GPA không tăng theo khoản đó |
| AC-07 | Kết quả được chọn chuyển từ không đạt sang đạt | Tín chỉ đạt, GPA và yêu cầu chương trình được tính lại đúng chính sách |
| AC-08 | Gửi lại đúng quyết định đã áp dụng | Không phát sinh thêm tác động; trả về đợt điều chỉnh đã có |
| AC-09 | Xảy ra lỗi sau khi cập nhật nguồn nhưng trước công bố tổng | Không báo hoàn tất; giữ trạng thái xử lý rõ ràng và có cách chạy lại an toàn |
| AC-10 | Có bản bảng điểm đã ký trước đó | Bản cũ truy nguyên được; bản mới có định danh và quan hệ thay thế rõ |
| AC-11 | Thay đổi chạm hồ sơ tốt nghiệp đã quyết định | Chuyển xem xét đúng thẩm quyền; không tự đảo quyết định |
| AC-12 | Hai thay đổi hợp lệ xảy ra đồng thời | Bảng điểm cuối phản ánh cả hai theo cùng tập nguồn đã kiểm chứng |
| AC-13 | Không có tín chỉ nào tham gia GPA | Hiển thị trạng thái không có GPA theo quy định, không chia cho 0 hoặc gán 0 tùy tiện |
| AC-14 | Đổi thang điểm hoặc chương trình trong lúc xử lý | Không tự dùng bản mới nhất; xác định căn cứ và phạm vi áp dụng trước |

Ngoài giá trị hiển thị, cần kiểm chứng tử số, mẫu số và kết quả được chọn. Một GPA đúng ngẫu nhiên không chứng minh toàn bộ bảng điểm đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa thẳng GPA hiển thị từ `2,84` sang `3,07` | Bỏ qua nguồn và công thức; lần đồng bộ sau có thể ghi lại GPA cũ, hàng học phần không khớp tổng | Sửa nguồn theo quyết định, chọn lại đóng góp và tính lại tử số/mẫu số; đối chiếu trước khi công bố. |
| Cộng thêm `3` tín chỉ vì một lần học lại được nâng điểm | Nhầm một lần đăng ký với một yêu cầu chương trình; thổi phồng tín chỉ đạt | Gom đúng nhóm học phần theo chương trình của khóa, chọn kết quả theo chính sách rồi chỉ tính một đóng góp cho yêu cầu đó. |
| Cộng chênh lệch của lần học được sửa vào tổng cũ dù tổng cũ dùng lần khác | Không kiểm tra lựa chọn trước/sau; GPA tăng sai mức | So sánh đóng góp đang được chọn. Với mục 7.3, đổi `2,0 → 2,5` của `DK-401` làm chênh lệch tổng bằng `0`, không bằng `1,5`. |
| Đưa cả tín chỉ `CR` không tính điểm vào mẫu số GPA | Gộp tín chỉ đạt với tín chỉ tham gia GPA; GPA bị giảm giả tạo | Tách hai chỉ số: `20` tín chỉ GPA và `26` tín chỉ đạt trong nhánh có `6 CR` của mục 7.2; mẫu số vẫn là `20`. |
| Dùng quy chế mới nhất cho mọi sinh viên | Không lưu khóa và phiên bản hiệu lực; quy tắc học lại hoặc làm tròn thay đổi ngoài phạm vi duyệt | Chốt cơ sở, chương trình của khóa và phiên bản chính sách trong đợt điều chỉnh; chỉ chuyển chính sách khi có căn cứ riêng. |
| Ghi đè tệp bảng điểm đã ký hoặc tự sửa quyết định tốt nghiệp | Nhầm cập nhật dữ liệu với thẩm quyền phát hành/quyết định; mất chứng cứ và ảnh hưởng quyền lợi | Giữ bản cũ, liên kết bản thay thế được duyệt; chuyển hồ sơ tốt nghiệp sang thủ tục có thẩm quyền thay vì tự đảo kết luận. |
| Gửi lại quyết định hoặc gặp nguồn `v3` nhưng vẫn áp dụng như lần đầu | Thiếu nhận diện yêu cầu lặp và kiểm soát phiên bản; cộng tác động hai lần hoặc mất thay đổi hợp lệ | So khớp mã quyết định, phạm vi và nội dung; trả đợt đã áp dụng nếu trùng, chặn xác minh nếu nội dung hoặc phiên bản nguồn khác. |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập**, không cộng số liệu giữa các bài. Mỗi ca gắn với Đại học Minh Lộ, chương trình `CNTT-K24/CT-2024.1` và chính sách giả định `TL-2024.2` ở mục 7; dữ kiện bổ sung chỉ áp dụng trong ca đã nêu.

### Bài 1. Chọn lại lần học và tính tổng tích lũy

Đại học Minh Lộ dùng đúng chính sách giả định `TL-2024.2` ở mục 7 cho một sinh viên thuộc `CNTT-K24/CT-2024.1`:

- Các học phần khác đóng góp `12` tín chỉ tham gia GPA, `36,0` điểm chất lượng và `12` tín chỉ đạt.
- Học phần `HP-MMT`, phiên bản thuộc chương trình của khóa, có `3` tín chỉ. Lần `DK-201` đạt `1,0`; lần `DK-309` đạt `2,0`. Theo chính sách, cả hai mức này là đạt.
- Sinh viên có thêm `6` tín chỉ `CR` được công nhận hợp lệ, không trùng yêu cầu với các học phần trên và không tham gia GPA.
- Quyết định hiệu lực `QD-DC-101` sửa kết quả `DK-201` từ `1,0` thành `3,0`.
- Bảng điểm `BD-008` đã được phát hành trước khi có điều chỉnh. Chưa có quyết định riêng về các hệ quả khác.

Hãy xác định:

1. Lần đăng ký được chọn trước và sau điều chỉnh.
2. Tổng tín chỉ tham gia GPA, điểm chất lượng, GPA hiển thị và tín chỉ tích lũy đạt trước và sau.
3. Có được chỉ cộng chênh lệch điểm chất lượng của `DK-201` vào tổng cũ hay không?
4. Cần làm gì với `BD-008`, và đã đủ căn cứ kết luận thay đổi xếp loại tốt nghiệp chưa?

### Bài 2. Sửa lần thi đang được dùng trong một lần đăng ký

Sinh viên khác có `10` tín chỉ GPA, `24,0` điểm chất lượng và `10` tín chỉ đạt từ các học phần khác, không có `CR`. Học phần `HP-X/2024` có `3` tín chỉ, chỉ có lần đăng ký `DK-811` ở lớp `X-01-2025-1`, kỳ `2025-1`. Trong `DK-811`, lần thi `THI-811-01` đã bị thay thế; lần `THI-811-02` đang được dùng. Quyết định hiệu lực sửa điểm thi của `THI-811-02` từ `4` thành `6`; điểm quá trình giữ ở `6`.

Công thức đánh giá riêng của lớp theo `DG-X-2024.1`: điểm học phần = `40%` quá trình + `60%` thi; kết quả dưới `5` là `F = 0`, từ `5` đến dưới `7` là `C = 2,0` và đạt. Không có quy tắc giới hạn điểm thi lại trong ca này.

**Đầu ra:** lập chuỗi định danh từ lần thi đến bảng điểm; tính điểm học phần, trạng thái đạt, tử số/mẫu số GPA và tín chỉ đạt trước/sau; giải thích vì sao không tạo lần đăng ký thứ hai hoặc cộng tín chỉ cho cả hai lần thi.

### Bài 3. Phân biệt yêu cầu lặp với xung đột

Quyết định `QD-301` cho `DK-901` đã áp dụng trong đợt `DC-301`, nguồn đổi từ `KQ-901/v1` thành `v2` và bảng điểm đã công bố. Có ba yêu cầu độc lập được gửi đến:

1. Gửi lại đúng mã, phạm vi, nội dung và dấu nhận diện của `QD-301`.
2. Gửi cùng mã `QD-301` nhưng điểm đích khác nội dung đã áp dụng.
3. Quyết định mới `QD-302` được duyệt dựa trên `v2`, nhưng trước lúc áp dụng, một quyết định hợp lệ khác đã đưa nguồn lên `v3`.

**Đầu ra:** lập bảng ba dòng nêu phân loại, hành động, trạng thái công bố và dấu vết cần lưu. Không cần tính GPA; cần chỉ ra trường hợp nào có thể trả kết quả cũ và trường hợp nào phải dừng xác minh.

### Bài 4. Tổng hợp tác động và giới hạn quyền xử lý

Ca độc lập có `17` tín chỉ GPA, `50,8` điểm chất lượng và `17` tín chỉ đạt từ các học phần khác. `HP-NEN/2024` có `3` tín chỉ, một lần đăng ký duy nhất; quyết định phúc khảo hiệu lực cho phép giảm kết quả từ `C = 2,0` đạt thành `F = 0` không đạt. Có thêm `6 CR` hợp lệ không trùng yêu cầu và không tham gia GPA. Chương trình `CT-2024.1` yêu cầu đạt `HP-NEN` làm tiên quyết cho `HP-NC`.

Sinh viên đã giữ suất cuối tại lớp `NC-01` của `HP-NC`; người `W-01` đứng đầu danh sách chờ. Một phương án chuyển lớp khác hiện trùng lịch với lớp đang học. Bảng điểm `BD-020` đã ký, hồ sơ tốt nghiệp đã có quyết định, nhưng chưa có phê duyệt thay bản, sửa quyết định tốt nghiệp hay xử lý đăng ký sau khi điểm tiên quyết giảm. Không có căn cứ cho phép bỏ qua trùng lịch hoặc thứ tự danh sách chờ.

**Đầu ra:** tính tổng trước/sau và lập ma trận ít nhất sáu dòng gồm: bảng tích lũy, tiên quyết, suất cuối/danh sách chờ, phương án trùng lịch, bản đã ký, quyết định tốt nghiệp. Phân biệt việc có thể tính theo dữ kiện với việc phải chuyển thẩm quyền hoặc kiểm chứng chính sách bổ sung; không tự sáng tác quy định để đóng hồ sơ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

1. Trước điều chỉnh chọn `DK-309` với `2,0`; sau điều chỉnh chọn `DK-201` với `3,0`, vì chính sách chọn kết quả có điểm hệ 4 cao nhất.
2. Mẫu số GPA giữ nguyên `12 + 3 = 15`. Điểm chất lượng trước là `36,0 + 3 × 2,0 = 42,0`; sau là `36,0 + 3 × 3,0 = 45,0`. GPA hiển thị đổi từ `2,80` thành `3,00`. Tín chỉ đạt giữ nguyên `12 + 3 + 6 = 21` vì cả hai lần đã đạt và `CR` không tham gia GPA.
3. Không được lấy chênh lệch riêng của `DK-201` là `3 × (3,0 − 1,0) = 6,0` để cộng vào tổng cũ. Tổng cũ đã dùng `DK-309`, không dùng `DK-201`. Chênh lệch đóng góp thực tế chỉ là `9,0 − 6,0 = 3,0`.
4. Cần xác định quy trình thay thế hoặc xử lý bản đã phát hành theo thẩm quyền, bảo toàn dấu vết `BD-008` và liên kết bản mới nếu được phát hành. Chưa đủ căn cứ kết luận xếp loại tốt nghiệp vì còn chính sách xét, thời điểm xét, điều kiện khác và quyết định liên quan chưa được cung cấp.

**Bài 2**

Chuỗi đúng là `THI-811-02 → kết quả DK-811 → đóng góp HP-X/2024 → bảng tích lũy`, gắn lớp `X-01-2025-1` và kỳ `2025-1`. `THI-811-01` chỉ còn trong lịch sử, không phải kết quả được chọn thêm.

- Trước: `0,4 × 6 + 0,6 × 4 = 4,8`, `F = 0`, không đạt. Tổng điểm chất lượng `24,0`, tín chỉ GPA `13`, GPA `24/13 ≈ 1,84615`, hiển thị `1,85`; tín chỉ đạt `10`.
- Sau: `0,4 × 6 + 0,6 × 6 = 6,0`, `C = 2,0`, đạt. Tổng điểm chất lượng `24 + 3 × 2 = 30,0`, tín chỉ GPA `13`, GPA `30/13 ≈ 2,30769`, hiển thị `2,31`; tín chỉ đạt `13`.
- Tín chỉ GPA không tăng vì chính sách đã tính kết quả `F` vào mẫu số trước sửa. Hai lần thi thuộc cùng một lần đăng ký, nên không tạo hai lần học hoặc `6` tín chỉ cho học phần `3` tín chỉ này.

**Bài 3**

| Yêu cầu | Phân loại và hành động | Công bố và dấu vết |
|---|---|---|
| 1 | Yêu cầu lặp hợp lệ: trả `DC-301`, không áp dụng lại | Giữ bản đã công bố, ghi nhận lượt gửi lại; không tạo đợt hay bản phát hành mới vì tác động đã tồn tại. |
| 2 | Xung đột nội dung cùng mã: chặn và xác minh căn cứ | Không công bố điểm đích mới; lưu nội dung khác biệt và người xử lý. Mã trùng không đủ chứng minh đây là yêu cầu lặp. |
| 3 | Xung đột phiên bản nguồn: dừng phương án dựa trên `v2` | Giữ bảng hiện hành hợp lệ, lưu nguồn dự kiến `v2`, nguồn thực tế `v3`, yêu cầu xác nhận lại phạm vi trước khi tính và duyệt lại; không ghi đè `v3`. |

**Bài 4**

Trước sửa: tín chỉ GPA `20`, điểm chất lượng `50,8 + 6 = 56,8`, GPA `2,84`, tín chỉ đạt `17 + 3 + 6 = 26`. Sau sửa: tín chỉ GPA vẫn `20`, điểm chất lượng `50,8`, GPA `2,54`, tín chỉ đạt `17 + 0 + 6 = 23`. Điểm `F` vẫn tham gia mẫu số; `CR` chỉ cộng tín chỉ đạt.

| Phạm vi | Kết quả cần xử lý và lý do |
|---|---|
| Bảng tích lũy | Có đủ dữ kiện tính số mới nêu trên; vẫn phải kiểm chứng phiên bản và công bố nhất quán theo quy trình, không chỉ sửa ô GPA. |
| Tiên quyết | Đánh dấu đăng ký `HP-NC` chịu tác động vì điều kiện đạt `HP-NEN` không còn đúng; chuyển rà soát, chưa tự hủy đăng ký đang giữ. |
| Suất cuối / danh sách chờ | Chưa có quyết định giải phóng suất nên không cấp cho `W-01`. Nếu sau này có căn cứ hủy và chuyển suất, phải theo cơ chế danh sách chờ và kiểm tra điều kiện người nhận, không lấy sửa điểm làm quyền ưu tiên. |
| Phương án trùng lịch | Không tự chuyển sang lớp đang xung đột; kiểm tra lịch trong nghiệp vụ đăng ký và chỉ xử lý ngoại lệ khi có quy định, thẩm quyền phù hợp. |
| `BD-020` đã ký | Giữ bản phát hành để truy nguyên, đề nghị phê duyệt quy trình thay thế; không sửa tệp đã ký tại chỗ vì chưa có quyền phát hành mới. |
| Quyết định tốt nghiệp | Ghi nhận đợt xét và dữ liệu đã dùng, chuyển người có thẩm quyền; GPA giảm không đủ để tự thu hồi quyết định hoặc bằng. |

Hồ sơ có thể hoàn tất việc tính lại nhưng chưa hoàn tất các hệ quả; mỗi việc chờ cần có trạng thái và người chịu trách nhiệm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả học phần được sửa hợp lệ vẫn có thể không làm đổi GPA hiện hành?
2. Bảng điểm hiện hành, ảnh chụp tại thời điểm xét và bản bảng điểm đã phát hành khác nhau ở mục đích nào?
3. Vì sao chương trình của khóa và chính sách tích lũy phải được lưu riêng, thay vì chỉ ghi “áp dụng quy chế mới nhất”?
4. Khi không có tín chỉ nào tham gia GPA, có nên hiển thị `0,00` như điểm trung bình thực tế không? Vì sao?
5. Tại sao chỉ so sánh GPA hiển thị trước/sau là chưa đủ để nghiệm thu một đợt điều chỉnh?
6. Vì sao một quyết định sửa điểm tại cơ sở cấp kết quả không tự động thay đổi khoản công nhận tín chỉ tại cơ sở nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điểm có thể chưa làm đổi kết quả sau công thức/làm tròn, hoặc một lần đăng ký khác vẫn được chọn. Cần đối chiếu đóng góp được chọn thay vì suy từ chiều tăng/giảm của điểm nguồn.
2. Bản hiện hành trả lời kết quả đang có hiệu lực; ảnh chụp giải thích dữ liệu một đợt xét đã sử dụng; bản phát hành chứng minh tài liệu đã được cấp. Không ghi đè hai loại sau chỉ để chúng giống dữ liệu hiện hành.
3. Chương trình xác định yêu cầu và quan hệ tương đương; chính sách tích lũy xác định chọn kết quả, mẫu số và làm tròn. Phạm vi hiệu lực của chúng có thể khác, nên dùng bản mới nhất vô điều kiện có thể làm thay đổi quyền lợi ngoài quyết định được duyệt.
4. Không tự gán `0,00`; cần thể hiện chưa có/không xác định GPA theo quy định của cơ sở. Mẫu số bằng `0` không phải kết quả học tập đạt điểm trung bình bằng `0` và không được phép chia cho `0`.
5. Làm tròn có thể che một chênh lệch, hoặc hai lỗi tử số/mẫu số có thể cho cùng thương số. Nghiệm thu phải xem nguồn, kết quả được chọn, điểm chất lượng, hai loại tín chỉ và phiên bản công bố.
6. Khoản công nhận dựa trên quyết định, quan hệ tương đương và chính sách của chương trình đích. Cơ sở nhận phải xác định cần điều chỉnh công nhận hay không và khoản đó có tính GPA không, thay vì tự sao chép điểm mới từ cơ sở cấp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Căn cứ điều chỉnh có hiệu lực, đúng người có thẩm quyền và nêu đủ phạm vi được sửa.
- [ ] Định danh đúng sinh viên, học phần/phiên bản, kỳ, lớp học phần, lần đăng ký và lần thi hoặc khoản công nhận.
- [ ] Chương trình của khóa, chính sách chọn lần học, thang điểm và cách làm tròn được chốt bằng phiên bản áp dụng.
- [ ] Đã đối chiếu kết quả được chọn trước/sau, không cộng trùng lần học lại hoặc học phần tương đương.
- [ ] Tử số, mẫu số GPA và tín chỉ đạt có số liệu kiểm chứng; `CR` được tách đúng; mẫu số bằng `0` có cách hiển thị phù hợp.
- [ ] Yêu cầu gửi lại không tạo tác động lần hai; nội dung khác cùng mã và nguồn đã đổi phiên bản đều được chặn xác minh.
- [ ] Nguồn và tổng hợp cùng một tập phiên bản khi công bố; lỗi giữa chừng không bị gắn trạng thái hoàn tất và có cách chạy lại an toàn.
- [ ] Bản phát hành cũ, bản thay thế và căn cứ phê duyệt được liên kết; tệp đã ký không bị sửa âm thầm.
- [ ] Hệ quả tiên quyết, suất cuối, danh sách chờ và trùng lịch được chuyển đúng nghiệp vụ, không tự hủy hoặc cấp chỗ ngoài quy định.
- [ ] Ảnh chụp đợt xét và quyết định học vụ/tốt nghiệp được truy nguyên; việc cần thẩm quyền riêng có người phụ trách và trạng thái chờ rõ ràng.
- [ ] Quyền xem lịch sử và phạm vi thông báo được kiểm chứng, không lộ kết quả hay chứng từ của sinh viên khác.

## Kết luận

Điều chỉnh kết quả đã đưa vào bảng điểm tích lũy là thay đổi một chuỗi kết quả có phụ thuộc, không phải sửa độc lập một con số. Phân tích đúng phải đi từ căn cứ hợp lệ đến đúng lần đăng ký hoặc lần thi, chọn lại đóng góp theo chương trình của khóa và phiên bản chính sách, tính lại chỉ số, quản lý bản phát hành và chuyển xử lý các hệ quả cần quyết định riêng.

Ba câu hỏi giúp kiểm tra một thiết kế: **Tính từ nguồn nào? Theo chính sách nào? Ai chịu trách nhiệm cho những quyết định đã dùng dữ liệu cũ?** Nếu chưa trả lời được, trạng thái “đã sửa bảng điểm” vẫn chưa đủ tin cậy.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu khung đánh giá kết quả học tập, tích lũy tín chỉ và tốt nghiệp; khi áp dụng phải đối chiếu phạm vi khóa, văn bản sửa đổi còn hiệu lực và quy chế cụ thể của cơ sở, không coi `TL-2024.2` giả định là nội dung của Thông tư. [Bản ghi văn bản tại Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015**. Tra cứu tích lũy/công nhận tín chỉ, minh bạch thang điểm và Transcript of Records để phân tích thông tin cần giữ trên bảng điểm; không dùng quy đổi ECTS để tự thay quy tắc GPA của một trường Việt Nam. [Ấn bản chính thức của EU](https://op.europa.eu/en/publication-detail/-/publication/da7467e6-8450-11e5-b8b7-01aa75ed71a1).
3. **1EdTech, Comprehensive Learner Record Standard 2.0 và Transcript Guide**. Tra cứu mô hình bản ghi kết quả học tập có thể kiểm chứng và cách biểu diễn bảng điểm số khi thiết kế dữ liệu phát hành; chuẩn trao đổi không quyết định thay thẩm quyền sửa điểm của cơ sở đào tạo. [Đặc tả CLR 2.0](https://www.imsglobal.org/spec/clr/v2p0), [hướng dẫn bảng điểm](https://www.imsglobal.org/spec/clr/v2p0/transcript).
