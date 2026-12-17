# Ánh xạ trạng thái nội bộ với trạng thái do hệ thống đối tác gửi

> **Trọng tâm:** Chỉ cho phép quy đổi khi đúng loại đối tượng, đúng phiên bản quan hệ đã được chấp thuận và đủ căn cứ về ý nghĩa. Nhãn chưa biết phải được giữ lại để làm rõ; nhãn không thể quy đổi phải được ghi nhận là không thể quy đổi. Không tự chọn một nhãn “gần giống”.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng loại đối tượng trước khi xem một quan hệ ánh xạ.
2. Phân biệt quan hệ tương đương đã được công nhận, phép chiếu mất chi tiết, trường hợp không thể quy đổi và nhãn chưa biết.
3. Giải một tình huống bằng đúng phiên bản quan hệ, không lấy quan hệ mới để viết lại kết luận cũ.
4. Giải thích vì sao ánh xạ nhiều-về-một không tự có phép đảo và vì sao một nhãn không chứng minh được một lần chuyển trạng thái.
5. Ghi được kết luận có căn cứ hoặc quyết định tạm giữ, kèm giới hạn sử dụng và dấu vết xem xét.

## 1. Phạm vi bài học

Trong chương **Liên thông dữ liệu** của miền nghiệp vụ y tế, cùng một nhãn trạng thái nhìn giống nhau chưa chắc nói về cùng một đối tượng hoặc cùng một mức khái quát. Bài học này phân tích **quan hệ ý nghĩa giữa hai bộ nhãn trong một mô hình lớp học khép kín**, không hướng dẫn trao đổi dữ liệu với bất kỳ hệ thống nào.

Toàn bộ nhãn trong bài đều do tác giả đặt ngẫu nhiên. Bộ nhãn phía ngoài và bộ nhãn phía trong đều được **niêm phong ý nghĩa**: người học không nhận nội dung mô tả thật của bất kỳ đối tác nào, mà chỉ nhận các quan hệ giả định đã công bố trong bài tập. Những giả định này chỉ có giá trị trong mô hình lớp học, không phải bằng chứng cho một hệ thống thực tế.

Không có thông điệp thật, tên trường, cấu trúc dữ liệu, giao diện, địa chỉ kết nối hoặc chỉ dẫn tích hợp. Không có dữ liệu người bệnh, quy trình chăm sóc trực tiếp, hướng dẫn chẩn đoán, điều trị hay quyết định thanh toán. Các bài toán đặt trùng lịch, gộp hồ sơ, hủy dịch vụ sau thu tiền và điều chỉnh kết quả thuộc phạm vi riêng; bảng ánh xạ của bài này **không được dùng làm căn cứ thực hiện những việc đó**.

## 2. Đúng đối tượng trước, đúng nhãn sau

Trong miền y tế, phải phân biệt tối thiểu năm nhóm khái niệm sau. Bảng chỉ xác lập ranh giới mô hình, không mô tả hoạt động lâm sàng.

| Loại đối tượng | Phạm vi khái niệm cần giữ riêng | Điều không được suy ra chỉ từ nhãn của nó |
|---|---|---|
| Hồ sơ người bệnh | Phạm vi nhận diện và tổ chức hồ sơ | Không kết luận một lịch hẹn hay một lượt khám có cùng trạng thái |
| Lịch hẹn | Một thỏa thuận về lịch được mô hình hóa riêng | Không thay thế trạng thái của lượt khám |
| Lượt khám | Một đơn vị quản lý lượt riêng biệt | Không đại diện cho tất cả chỉ định hoặc kết quả liên quan |
| Chỉ định dịch vụ | Một đối tượng yêu cầu dịch vụ trong mô hình | Không đồng nhất với đối tượng kết quả |
| Kết quả | Một đối tượng thông tin có thể có lịch sử phiên bản riêng | Không chứng minh trạng thái của chỉ định, lịch hẹn hay hồ sơ |

Quan hệ giữa các đối tượng không làm mất ranh giới này. Hai đối tượng có liên quan vẫn có thể dùng hai bộ nhãn khác nhau. Nếu một bộ nhãn xuất hiện trên cả lịch hẹn và lượt khám, sự trùng tên không chứng minh hai quan hệ ánh xạ giống nhau.

**Quy tắc phạm vi:** Mỗi bảng quan hệ phải nói rõ nó chỉ dùng cho loại đối tượng nào. Nếu thiếu thông tin đó, chưa đủ căn cứ để áp dụng bảng.

Bộ bài tập bên dưới chỉ sử dụng **loại đối tượng lượt khám ở mức mô hình trừu tượng**. Nó không mô tả người bệnh, nhân viên, địa điểm, thời điểm chăm sóc hoặc thao tác chuyên môn. Không được chuyển các quan hệ này sang bốn loại đối tượng còn lại.

## 3. Ánh xạ là một quan hệ được chấp thuận, không phải phép đoán tên

Có ba thứ cần tách riêng:

- **Nhãn phía ngoài:** ký hiệu được đưa ra như một đầu bài giả lập, chưa phải kết luận của mô hình nội bộ.
- **Nhãn phía trong:** ký hiệu thuộc bộ trạng thái của mô hình lớp học.
- **Quan hệ ánh xạ:** kết luận được chấp thuận về mối liên hệ giữa hai nhãn trong một phạm vi và phiên bản cụ thể.

Nhãn chỉ là ký hiệu. Thứ tự chữ, chữ số, độ dài hoặc mức độ giống nhau không cho biết ý nghĩa. Nhãn có số lớn hơn không nhất thiết xảy ra sau; hai nhãn cùng tiền tố không nhất thiết thuộc cùng một nhóm nghĩa.

Trong bài này, không mở niêm phong để đoán nghĩa. Người học chỉ dựa vào quan hệ giả định đã công bố. Nếu đề bài không công bố quan hệ, đáp án đúng là chỉ ra phần còn thiếu, không tự bổ sung một định nghĩa.

Nguyên tắc ánh xạ theo chiều và theo ngữ cảnh được đối chiếu với phần phạm vi sử dụng của [HL7 FHIR R5 ConceptMap](https://www.hl7.org/fhir/conceptmap.html). Bài chỉ vận dụng nguyên tắc khái niệm; các quan hệ niêm phong A/B là giả định riêng, không phải bảng quy đổi của HL7.

### 3.1. Tương đương đã được công nhận trong phạm vi hẹp

Một cặp nhãn có thể được công nhận tương đương cho đúng loại đối tượng và đúng mục đích của bài toán. Khi đó có thể kết luận nhãn phía trong tương ứng theo chiều đang xét.

Điều này không tự cho phép:

- Áp dụng cho loại đối tượng khác.
- Dùng quan hệ của phiên bản khác.
- Suy ra toàn bộ lịch sử trước đó.
- Thực hiện một thay đổi nghiệp vụ.
- Công bố ngược một nhãn phía ngoài.

“Tương đương” ở đây là kết luận đã được giả định trong bài học, không phải điều người học được phép suy ra từ hai tên nhãn.

### 3.2. Phép chiếu nhiều-về-một làm mất khả năng phân biệt

Hai nhãn phía ngoài có thể cùng được quy về một nhãn tổng quát phía trong **chỉ cho mục đích xem rút gọn**. Khi đó, thông tin phân biệt hai nhãn ban đầu không còn thể hiện ở kết quả rút gọn.

Không được coi phép chiếu này là quan hệ tương đương đầy đủ. Nó không đủ để thay một trạng thái chi tiết, làm căn cứ cho một bước tiếp theo hoặc lựa chọn ngược một trong hai nhãn ban đầu.

Ví dụ trừu tượng: nếu cả `VỎ-ME` và `VỎ-NO` cùng được chiếu vào `LÕI-TU`, thì chỉ nhìn `LÕI-TU` không thể biết nhãn ban đầu là nhãn nào. Chọn nhãn có tên đứng trước trong bảng là bịa thêm thông tin.

### 3.3. Không thể quy đổi

Đây là trường hợp đã biết nhãn phía ngoài, đã xem xét đúng phạm vi nhưng bộ nhãn phía trong **không có biểu diễn phù hợp theo quan hệ đang dùng**.

Kết luận phải là “không thể quy đổi theo phiên bản này”. Không chọn một nhãn gần nhất để làm cho bảng trông đầy đủ. Nếu muốn bổ sung cách biểu diễn, đó là một đề xuất thay đổi mô hình cần được xem xét riêng, không phải một lần tra bảng.

### 3.4. Chưa biết quan hệ

Nhãn chưa xuất hiện trong bảng, phiên bản chưa được xác nhận hoặc loại đối tượng chưa rõ đều thuộc nhóm chưa đủ căn cứ.

Kết luận tạm thời là **tạm giữ kết luận ánh xạ**. Không đánh đồng “chưa biết” với “không thể quy đổi”: nhóm đầu còn thiếu căn cứ; nhóm sau đã có kết luận về giới hạn biểu diễn của phiên bản cụ thể.

## 4. Bộ nhãn niêm phong dùng trong bài

### 4.1. Giả định cố định

- Phạm vi duy nhất: lượt khám ở mức mô hình trừu tượng.
- Bộ nhãn ngoài: các ký hiệu bắt đầu bằng `VỎ-` trong các bảng dưới đây.
- Bộ nhãn trong: các ký hiệu bắt đầu bằng `LÕI-` trong các bảng dưới đây.
- Những ký hiệu này không phải nhãn của bất kỳ tổ chức, phần mềm hoặc tiêu chuẩn thực tế nào.
- Ý nghĩa bên trong các bộ nhãn không được công bố. Quan hệ trong bảng là dữ kiện giả định có sẵn của bài tập.
- Mọi kết luận chỉ phục vụ phân tích mô hình; không làm thay đổi đối tượng nghiệp vụ.

Các từ “tương đương”, “chiếu rút gọn”, “không thể quy đổi” và “tạm giữ” trong bài là **phân loại kết luận**, không phải trạng thái y tế mới và không phải nhãn do một đối tác gửi.

### 4.2. Phiên bản quan hệ A

| Nhãn ngoài niêm phong | Quan hệ đã công bố | Nhãn trong hoặc kết luận | Giới hạn sử dụng |
|---|---|---|---|
| `VỎ-LA` | Tương đương trong phạm vi bài | `LÕI-KI` | Chỉ kết luận tương ứng theo chiều ngoài → trong |
| `VỎ-ME` | Chiếu rút gọn | `LÕI-TU` | Mất phân biệt với `VỎ-NO`; không thay thế trạng thái chi tiết |
| `VỎ-NO` | Chiếu rút gọn | `LÕI-TU` | Mất phân biệt với `VỎ-ME`; không có phép đảo duy nhất |
| `VỎ-RA` | Đã xác nhận không có biểu diễn phù hợp | Không thể quy đổi | Không có nhãn trong được phép chọn |

Nếu nhãn ngoài không nằm trong bốn dòng trên, phiên bản A không cung cấp kết luận cho nhãn đó. Bảng không có dòng mặc định.

### 4.3. Phiên bản quan hệ B

Giả định lớp học cho biết một lần xem xét mới đã được chấp thuận. Phiên bản B là một bản quan hệ riêng, không phải nội dung được sửa đè vào A.

| Nhãn ngoài niêm phong | Quan hệ đã công bố | Nhãn trong hoặc kết luận | Điểm khác với A |
|---|---|---|---|
| `VỎ-LA` | Tương đương trong phạm vi bài | `LÕI-KI` | Không đổi |
| `VỎ-ME` | Tương đương trong phạm vi bài | `LÕI-PA` | Đã có biểu diễn riêng trong giả định B |
| `VỎ-NO` | Tương đương trong phạm vi bài | `LÕI-RE` | Đã có biểu diễn riêng trong giả định B |
| `VỎ-RA` | Đã xác nhận không có biểu diễn phù hợp | Không thể quy đổi | Vẫn không có biểu diễn phù hợp |
| `VỎ-SU` | Tương đương trong phạm vi bài | `LÕI-VO` | Quan hệ mới chỉ có ở B |

Trong B, việc tách được hai nhãn không có nghĩa A từng có đầy đủ thông tin để tách chúng. Khi chỉ còn kết luận rút gọn `LÕI-TU` từ A, B không giúp tự khôi phục nhãn ban đầu.

## 5. Chọn phiên bản bằng căn cứ, không bằng thói quen dùng bản mới nhất

Phiên bản quan hệ trả lời câu hỏi: **Lần xem xét này được phép dùng bộ kết luận nào?** Nó khác với phiên bản của một đối tượng kết quả và khác với thứ tự các lần thay đổi trạng thái.

Một bản quan hệ có thể trải qua các mức xem xét như bản nháp, bản được chấp thuận hoặc bản không còn áp dụng cho trường hợp mới. Đây là trạng thái quản lý tài liệu học tập, không phải nhãn trạng thái của lượt khám.

Trước một tình huống, cần làm rõ:

1. Loại đối tượng đã đúng với phạm vi của bảng chưa?
2. Trường hợp này được chỉ định dùng A hay B?
3. Bản được chỉ định có phải bản đã được chấp thuận trong mô hình không?
4. Nhãn ngoài có quan hệ được công bố trong bản đó không?
5. Quan hệ chỉ cho phép xem rút gọn hay cho phép kết luận tương ứng ở mức đã nêu?

Nếu thiếu câu trả lời ở bước 1–3, tạm giữ trước khi chọn nhãn. Không chuyển sang B chỉ vì A không có dòng mình muốn tìm.

### 5.1. Không viết lại kết luận lịch sử

Giả sử một trường hợp đã được giải bằng A và kết luận là phép chiếu `VỎ-ME` → `LÕI-TU`. Khi B được chấp thuận:

- Kết luận lịch sử vẫn được mô tả là kết luận theo A.
- Không sửa nó thành `LÕI-PA` rồi làm như đó là kết luận ban đầu.
- Nếu bài toán yêu cầu xem xét lại, tạo một lần kết luận mới theo B và giữ quan hệ đối chiếu với lần trước.
- Không nói đối tượng nghiệp vụ đã chuyển trạng thái chỉ vì cách diễn giải của bảng thay đổi.

Nếu nhãn ngoài ban đầu không còn được giữ lại trong tình huống học tập, không được suy đoán nó từ `LÕI-TU`. Phần không biết phải tiếp tục được ghi nhận là không biết.

### 5.2. Ngừng dùng bản mới không làm biến mất lịch sử

Nếu một phiên bản có vấn đề và bị dừng áp dụng trong mô hình, cần phân biệt việc ngừng dùng cho kết luận mới với việc xem xét lại kết luận cũ. Không xóa bằng chứng của những lần đã sử dụng nó. Bài này chỉ yêu cầu nhận diện các kết luận cần xem xét, không hướng dẫn thay đổi hàng loạt hay can thiệp hệ thống.

## 6. Các điểm không được quy đổi hoặc suy rộng

| Điểm dễ nhầm | Ranh giới phải giữ |
|---|---|
| Một nhãn ngoài tương ứng một nhãn trong | Không chứng minh quan hệ ngược lại đã được chấp thuận |
| Hai nhãn ngoài có cùng kết quả rút gọn | Không chứng minh hai nhãn ngoài đồng nghĩa hoàn toàn |
| Một nhãn mới có tên gần nhãn cũ | Không chứng minh có thể dùng quan hệ cũ |
| Một kết luận theo B khác kết luận theo A | Không chứng minh đối tượng đã chuyển trạng thái |
| Một nhãn được nhìn thấy nhiều lần | Không chứng minh có nhiều lần thay đổi nghiệp vụ |
| Một nhãn xuất hiện sau một nhãn khác trong đề | Không chứng minh thứ tự nghiệp vụ hoặc tính hợp lệ của một chuyển tiếp |
| Nhãn trong có thể hiển thị ngắn gọn | Không biến phần bị lược bỏ thành thông tin đã biết |
| Nhãn thuộc đối tượng kết quả | Không dùng thay cho trạng thái của chỉ định hoặc lượt khám |
| Quan hệ ánh xạ đã được chấp thuận | Không đồng nghĩa người sử dụng có quyền xem mọi thông tin hoặc quyền thay đổi đối tượng |

Đặc biệt, bảng ánh xạ không phải bảng quyền truy cập và không phải bảng quy tắc chuyển trạng thái. Ba tài liệu có thể liên quan về mặt phân tích nhưng giải quyết ba câu hỏi khác nhau:

- Ánh xạ: hai nhãn có quan hệ ý nghĩa nào trong phạm vi đã nêu?
- Quyền: chủ thể nào được xem hoặc quyết định trong phạm vi nào?
- Chuyển trạng thái: một thay đổi nghiệp vụ có được chấp thuận hay không?

Bài này chỉ giải quyết câu hỏi thứ nhất. Không dùng kết quả tra nhãn để mở rộng quyền hay kích hoạt một thay đổi.

## 7. Cách đi đến một kết luận có thể kiểm tra

### Bước 1: Khóa phạm vi phân tích

Xác nhận đang xét lượt khám trong mô hình niêm phong, không phải lịch hẹn, hồ sơ, chỉ định hay kết quả. Nếu đề bài không xác định được loại đối tượng, dừng ở kết luận thiếu phạm vi.

### Bước 2: Xác nhận bản quan hệ được chỉ định

Dùng đúng A hoặc B theo dữ kiện. Không tự chọn bản mới nhất và không ghép các dòng từ hai bản thành một bảng thứ ba.

### Bước 3: Tra quan hệ được công bố

Chỉ chấp nhận nhãn có trong bản đang dùng. Không sửa chính tả, cắt bớt nhãn hay suy diễn quan hệ từ tên. Trong mô hình khép kín này, ký hiệu khác là một đầu vào khác.

### Bước 4: Phân loại kết luận

- Có quan hệ tương đương: nêu nhãn trong và giới hạn phạm vi.
- Có phép chiếu: nêu nhãn rút gọn, đồng thời nêu phần phân biệt đã mất.
- Có kết luận không thể quy đổi: nêu giới hạn biểu diễn, không chọn nhãn thay thế.
- Chưa có quan hệ hoặc còn thiếu căn cứ: tạm giữ kết luận và chỉ ra câu hỏi cần giải quyết.

### Bước 5: Tách kết luận khỏi hành động nghiệp vụ

Ngay cả khi tra được nhãn trong, bài toán vẫn chưa cho phép thay đổi một đối tượng, thay đổi quyền truy cập, hợp nhất hồ sơ, sửa lịch hay thay thế một phiên bản kết quả. Không có quyết định tài chính hoặc lâm sàng nào được suy ra từ bảng.

### Bước 6: Giữ dấu vết lập luận

Bản giải thích cần cho người đọc biết đã xét loại đối tượng nào, nhãn niêm phong nào, dùng bản quan hệ nào, dựa vào dòng kết luận nào và còn giới hạn gì. Nếu có lần xem xét lại, trình bày cả kết luận trước và sau thay vì ghi đè.

Đây là yêu cầu về khả năng giải thích trong lớp học, không phải mẫu bản tin, mẫu lưu trữ hay hướng dẫn triển khai phần mềm.

### Sơ đồ kiểm tra căn cứ trước khi kết luận

```mermaid
flowchart TD
    A["Xác định loại đối tượng của ca"] --> B{"Đúng phạm vi lượt khám trừu tượng?"}
    B -->|Không hoặc chưa rõ| H["Tạm giữ kết luận và nêu phần thiếu"]
    B -->|Có| C{"Đã xác nhận bản quan hệ được chỉ định?"}
    C -->|Chưa| H
    C -->|Rồi| D["Tra đúng nhãn trong đúng một bản"]
    D --> E{"Quan hệ được công bố thuộc nhóm nào?"}
    E -->|Tương đương| K["Nêu nhãn tương ứng và phạm vi"]
    E -->|Chiếu rút gọn| M["Nêu nhãn rút gọn và phần phân biệt bị mất"]
    E -->|Không có biểu diễn phù hợp| N["Kết luận không thể quy đổi theo bản đó"]
    E -->|Chưa có quan hệ| H
    K --> P["Giữ căn cứ phiên bản và giới hạn của lần giải"]
    M --> P
    N --> P
    H --> P
    P --> Z["Chốt bản phân tích khái niệm không suy ra hành động nghiệp vụ"]
```

Nhánh “chưa có quan hệ” chỉ tạm giữ kết luận của bài tập; nhánh “không có biểu diễn phù hợp” đã có căn cứ để kết luận giới hạn. Hai nhánh cùng không chọn nhãn trong nhưng không có cùng ý nghĩa. Sơ đồ không phải quy trình xử lý lượt khám hoặc sơ đồ kết nối hệ thống.

## 8. Sản phẩm mẫu: cùng nhãn, khác bản quan hệ

### 8.1. Đề bài

Sản phẩm cần bàn giao là một bản giải thích khép kín: đọc phạm vi và bản được chỉ định, tra quan hệ niêm phong, phân loại kết luận, nêu giới hạn rồi kiểm tra lại cả bộ. Không cần và không được lấy thêm dữ liệu từ một hệ thống ngoài bài học.

Bảy trường hợp sau độc lập với nhau. Không có số liệu tài chính, thông tin người bệnh hoặc trình tự chăm sóc. Tất cả nhãn đều là ký hiệu học tập niêm phong.

| Trường hợp | Phạm vi được đề bài xác nhận | Bản được chỉ định | Nhãn ngoài niêm phong |
|---|---|---|---|
| Ca I | Lượt khám trừu tượng | A | `VỎ-LA` |
| Ca II | Lượt khám trừu tượng | A | `VỎ-ME` |
| Ca III | Lượt khám trừu tượng | B | `VỎ-ME` |
| Ca IV | Lượt khám trừu tượng | B | `VỎ-RA` |
| Ca V | Lượt khám trừu tượng | A | `VỎ-SU` |
| Ca VI | Lịch hẹn trừu tượng | B | `VỎ-LA` |
| Ca VII | Lượt khám trừu tượng | Chưa xác nhận | `VỎ-NO` |

Với mỗi ca, hãy nêu kết luận, căn cứ và một điều tuyệt đối không được suy ra. Sau đó trả lời: có thể lấy kết luận rút gọn của Ca II để xác định nhãn ngoài ban đầu khi nhãn gốc không còn được cung cấp không?

### 8.2. Sản phẩm đầu ra hoàn chỉnh và tự đối chiếu

<details>
<summary>Mở phần giải thích của bảy ca</summary>

| Trường hợp | Kết luận phù hợp | Căn cứ và giới hạn |
|---|---|---|
| Ca I | Tương ứng `LÕI-KI` theo A | Có dòng tương đương đúng phạm vi. Không suy ra một hành động nghiệp vụ |
| Ca II | Chỉ chiếu rút gọn thành `LÕI-TU` theo A | Phép chiếu mất phân biệt giữa `VỎ-ME` và `VỎ-NO`; không thay cho trạng thái chi tiết |
| Ca III | Tương ứng `LÕI-PA` theo B | B có quan hệ riêng. Không dùng kết luận này để sửa kết luận lịch sử của Ca II |
| Ca IV | Không thể quy đổi theo B | Đây là nhãn đã biết nhưng không có biểu diễn phù hợp; không chọn nhãn gần nhất |
| Ca V | Tạm giữ kết luận theo A | A chưa công bố quan hệ cho `VỎ-SU`; không lấy dòng ở B bù vào A |
| Ca VI | Tạm giữ vì sai phạm vi bảng | Bảng chỉ dành cho lượt khám; không chuyển quan hệ sang lịch hẹn dù nhãn giống nhau |
| Ca VII | Tạm giữ vì thiếu bản quan hệ | A và B có kết luận khác cho `VỎ-NO`; không chọn tùy ý |

Chỉ có `LÕI-TU` thì không thể xác định duy nhất nhãn ngoài ban đầu: cả `VỎ-ME` và `VỎ-NO` đều có thể dẫn đến kết quả rút gọn đó theo A. Không được dùng B để lấp phần phân biệt đã mất.

Ca II và Ca III cho hai kết luận khác nhau về quan hệ biểu diễn, không phải bằng chứng rằng một lượt khám đã trải qua hai trạng thái theo thời gian. Hai ca là hai bài toán độc lập.

</details>

### 8.3. Điều kiện để chấp nhận một bản giải

Một bản giải đạt yêu cầu khi:

- Cả bảy ca đều được xét phạm vi và phiên bản trước khi chọn nhãn.
- Ca II giữ rõ giới hạn của phép chiếu, không được gọi là tương đương đầy đủ.
- Ca IV không bị gộp vào nhóm nhãn chưa biết.
- Ca V, VI, VII đều tạm giữ nhưng nêu đúng ba nguyên nhân khác nhau.
- Không có suy đoán nhãn gốc từ kết quả nhiều-về-một.
- Không có đề xuất thay đổi hồ sơ, lịch hẹn, lượt khám, chỉ định hay kết quả từ việc tra bảng.

### 8.4. Các điểm phân tích thiết kế

1. **Phạm vi là điều kiện trước khi tra nhãn.** Ca VI giữ nguyên nhãn quen thuộc nhưng đổi loại đối tượng. Tạm giữ ở đây ngăn một kết luận đúng cho lượt khám bị dùng sai cho lịch hẹn; không cần biết ý nghĩa bên trong của nhãn để nhận ra sai phạm vi.
2. **Một ca dùng một bản quan hệ có căn cứ.** Ca II và III cho thấy cùng ký hiệu có thể dẫn đến hai mức biểu diễn trong A/B. Giữ bản của từng lần giải giúp người đọc tái lập lập luận, thay vì tạo một bảng lai chưa được chấp thuận.
3. **Mức chi tiết là một phần của đầu ra.** Ca II phải nêu cả nhãn rút gọn lẫn phần phân biệt bị mất. Nếu chỉ ghi nhãn đích, người đọc có thể nhầm phép chiếu thành tương đương đầy đủ hoặc phục hồi sai nhãn gốc.
4. **Ngoại lệ được phân loại, không che bằng mặc định.** Ca IV đã biết giới hạn biểu diễn; Ca V thiếu quan hệ trong A; Ca VII thiếu bản được chỉ định. Mỗi loại cần một lời giải thích riêng, dù hiện tại đều không chọn được nhãn trong.

Việc ghi rõ phiên bản và giữ mô tả thay đổi tham khảo nguyên tắc ở [W3C Data on the Web Best Practices, mục 8.6](https://www.w3.org/TR/dwbp/#dataVersioning). Giữ hai lần kết luận song song trong bài này là lựa chọn thiết kế học tập, không phải một quy trình do nguồn quy định cho cơ sở y tế.

### 8.5. Tiêu chí nghiệm thu sản phẩm mẫu

| Mã tiêu chí | Given: dữ kiện đã có | When: thao tác phân tích | Then: kết quả phải thấy trong bản giải |
|---|---|---|---|
| TC1 | Ca I đúng phạm vi, dùng A và có nhãn `VỎ-LA` | Tra đúng dòng ở A | Nêu tương ứng `LÕI-KI` theo A; không suy ra quyền thay đổi đối tượng |
| TC2 | Ca II đúng phạm vi, dùng A và có nhãn `VỎ-ME` | Phân loại quan hệ | Nêu chiếu rút gọn `LÕI-TU`, mất phân biệt với `VỎ-NO` và không có phép đảo duy nhất |
| TC3 | Ca IV đúng phạm vi, dùng B và có nhãn `VỎ-RA` | Xem giới hạn biểu diễn | Ghi “không thể quy đổi theo B”; không gọi là nhãn chưa biết và không chọn nhãn thay thế |
| TC4 | Ca V, VI, VII có ba loại thiếu căn cứ khác nhau | Rà soát ba nhánh tạm giữ | Lần lượt nêu thiếu quan hệ theo A, sai phạm vi bảng và thiếu bản được chỉ định; không áp dụng dòng ở ca khác để bù |
| TC5 | Chỉ còn kết luận `LÕI-TU` theo A, không còn nhãn gốc | Cân nhắc việc giải lại theo B | Ghi chưa đủ căn cứ chọn `LÕI-PA` hay `LÕI-RE`; giữ kết luận cũ và phần không biết |

Sau khi so với năm tiêu chí, bản giải bảy ca ở trên là sản phẩm cuối của tình huống. Nhánh biên không được giải bằng cách mở niêm phong hay tự gán nghĩa cho ký hiệu; nếu thiếu căn cứ, đầu ra hoàn chỉnh vẫn có thể là một kết luận tạm giữ được giải thích rõ.

## 9. Tạm giữ cần có lý do, không phải một ngõ cụt

“Tạm giữ” là giữ lại **kết luận ánh xạ** khi chưa đủ căn cứ. Nó không phải chỉ dẫn giữ người, dừng chăm sóc, dừng hoạt động cơ sở y tế hay tạo một trạng thái thật trong phần mềm.

Trong bài tập, một kết luận tạm giữ hữu ích phải chỉ ra:

1. Điều đã biết: loại đối tượng, nhãn niêm phong và bản quan hệ nào đã được xác nhận.
2. Điều còn thiếu hoặc mâu thuẫn: phạm vi, bản quan hệ hay quan hệ ý nghĩa.
3. Câu hỏi cần chủ mô hình giải quyết: nhãn đã thuộc phạm vi chưa, quan hệ đã được xem xét chưa hoặc bản nào được phép dùng.
4. Điều kiện để xem xét lại: có quyết định được chấp thuận cho đúng phạm vi.
5. Giới hạn hiện tại: không suy ra nhãn trong và không thực hiện hành động nghiệp vụ từ tình huống này.

Người phân tích có thể mô tả chỗ thiếu nhưng không tự cấp cho mình quyền phê duyệt quan hệ. Người xem quan hệ trong phạm vi được giao cũng không tự có quyền xem nội dung niêm phong hoặc thông tin ngoài bài tập.

Nếu sau xem xét vẫn không có biểu diễn phù hợp, kết luận mới có thể là không thể quy đổi. Đó là kết quả hợp lệ, không phải lỗi cần che bằng một nhãn mặc định.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc vì sao sai | Hệ quả đối với bản phân tích | Cách sửa cụ thể |
|---|---|---|---|
| Luôn dùng bản B vì B mới hơn | B có thể không phải bản được chỉ định cho ca đang xét | Ca V có thể bị kết luận sai thay vì tạm giữ theo A | Nêu căn cứ chọn phiên bản trước khi tra nhãn; với Ca V, giữ A và nêu thiếu quan hệ |
| Gộp các dòng thuận tiện từ A và B | Tạo ra quan hệ chưa từng được chấp thuận | Người khác không thể giải lại bằng bất kỳ bản hợp lệ nào | Giải riêng từng bản; không tạo bản lai; ghi nguồn A/B cho mỗi lần giải |
| Đổi mọi nhãn lạ thành `LÕI-TU` | Nhãn tổng quát của một phép chiếu không phải nhãn mặc định | Nhãn chưa biết bị trình bày như đã có quan hệ được công nhận | Tạm giữ và nêu nhãn chưa có quan hệ; không thêm một dòng mặc định |
| Dùng `LÕI-TU` để đoán lại `VỎ-ME` | Bỏ qua khả năng `VỎ-NO` | Bịa ra nhãn gốc và có thể chọn sai kết luận khi giải lại theo B | Ghi rõ không có phép đảo duy nhất; nêu thiếu nhãn gốc đã xác nhận |
| Xem “không thể quy đổi” là “chưa biết” | Che mất kết luận về giới hạn biểu diễn | Ca IV bị xem như chỉ còn thiếu một lần tra cứu | Giữ riêng hai loại kết luận và lý do; ghi rõ Ca IV không có biểu diễn theo B |
| Gọi thay đổi A → B là thay đổi trạng thái của đối tượng | Nhầm phiên bản quan hệ với lịch sử đối tượng | Tạo ra một lần chuyển trạng thái mà đề không chứng minh | Tách lịch sử giải thích khỏi lịch sử nghiệp vụ; đặt hai kết luận cạnh nhau cùng phiên bản |
| Dùng một nhãn để suy ra sự kiện trước đó | Trạng thái biểu diễn không tự chứng minh đường đi đến đó | Bản giải bổ sung một lịch sử không có căn cứ | Chỉ kết luận đúng quan hệ được cung cấp; bỏ khẳng định về sự kiện không có trong đề |
| Tự mở rộng ánh xạ sang kết quả hoặc lịch hẹn | Sai loại đối tượng | Một kết luận đúng trong phạm vi hẹp bị dùng cho đối tượng khác | Trả lại câu hỏi phạm vi, không sao chép bảng; Ca VI phải tạm giữ |
| Cho rằng tra được nhãn là đủ quyền thay đổi | Quan hệ nghĩa không quyết định quyền | Bản giải vượt phạm vi kết luận mô hình được giao | Ghi rõ bài toán không cấp quyền thực hiện hành động; không thêm đề xuất thay đổi đối tượng |

## Bài thực hành

### Bài 1: Nhận diện loại kết luận

**Đầu ra:** Một bảng ba dòng, mỗi dòng nêu loại kết luận, căn cứ của bản đang dùng và giới hạn; thêm lời giải thích vì sao không có một nhãn đích chung.

Ba ca độc lập đều thuộc lượt khám trừu tượng:

- Ca A: dùng A với `VỎ-RA`.
- Ca B: dùng A với `VỎ-SU`.
- Ca C: dùng B với `VỎ-SU`.

Phân loại từng ca thành tương ứng có căn cứ, chiếu rút gọn, không thể quy đổi hoặc tạm giữ. Giải thích vì sao không thể gom cả ba vào một nhãn trong chung.

### Bài 2: Phát hiện suy luận ngược

**Đầu ra:** Hai nhận xét sửa sai và danh sách căn cứ còn thiếu để được xem xét lại; không bổ sung nhãn gốc giả định.

Một bản giải chỉ còn ghi “theo A, kết luận rút gọn là `LÕI-TU`”. Người viết sau đó đổi kết luận thành `LÕI-PA` với lý do B đã được chấp thuận.

Hãy chỉ ra hai sai lầm. Nêu dữ kiện còn thiếu nếu muốn xem xét lại, nhưng không tự đặt nhãn ngoài ban đầu.

### Bài 3: Giữ ranh giới đối tượng

**Đầu ra:** Một kết luận có hoặc không đủ căn cứ, lý do theo phạm vi và một câu hỏi làm rõ cụ thể.

Đề bài chỉ nói nhãn `VỎ-LA` liên quan đến một đối tượng kết quả, đồng thời đưa bảng A của bài học này. Có được kết luận thành `LÕI-KI` không? Câu hỏi nào cần được giải quyết trước?

### Bài 4: Giải thích thay đổi phiên bản

**Đầu ra:** Hai kết luận song song theo đúng bản, mỗi kết luận kèm giới hạn; một đoạn giải thích vì sao khác biệt biểu diễn không chứng minh chuyển trạng thái.

Một ca lớp học có nhãn gốc `VỎ-NO` được giữ nguyên. Lần giải đầu được chỉ định dùng A; lần xem xét sau được chỉ định dùng B và được chủ mô hình chấp thuận như một lần giải thích mới.

Hãy viết hai kết luận song song, giữ phiên bản của mỗi kết luận. Giải thích tại sao không được viết rằng đối tượng nghiệp vụ đã chuyển từ `LÕI-TU` sang `LÕI-RE`.

<details>
<summary>Gợi ý tự đối chiếu bài tập độc lập</summary>

**Bài 1:** Ca A không thể quy đổi theo A vì đã có kết luận không có biểu diễn phù hợp. Ca B tạm giữ vì A chưa công bố quan hệ cho nhãn đó. Ca C tương ứng `LÕI-VO` theo B. Ba ca khác nhau cả về căn cứ lẫn khả năng kết luận; không có dòng chung cho phép gom chúng.

| Ca của Bài 1 | Loại kết luận và căn cứ | Giới hạn phải giữ |
|---|---|---|
| Ca A | Không thể quy đổi theo A vì A xác nhận `VỎ-RA` không có biểu diễn phù hợp | Không chọn nhãn trong thay thế |
| Ca B | Tạm giữ vì A chưa có quan hệ cho `VỎ-SU` | Không dùng dòng của B để bù vào A |
| Ca C | Tương ứng `LÕI-VO` theo B vì B có dòng công bố cho `VỎ-SU` | Chỉ kết luận theo chiều và phạm vi của B, không suy ra hành động nghiệp vụ |

**Bài 2:** Sai lầm thứ nhất là coi kết quả nhiều-về-một có thể đảo thành một nhãn gốc duy nhất. Sai lầm thứ hai là ghi đè kết luận theo A bằng quan hệ theo B mà không có căn cứ và lần xem xét mới. Muốn xem xét lại cần có nhãn ngoài ban đầu được xác nhận, phạm vi đúng và bản quan hệ được chỉ định cho lần mới. Không được đoán nhãn đó là `VỎ-ME`.

**Bài 3:** Không. Bảng A chỉ áp dụng cho lượt khám trừu tượng, còn ca đang hỏi về kết quả. Cần làm rõ quan hệ được chấp thuận cho đúng loại đối tượng; bài tập không cung cấp quan hệ đó, nên tạm giữ. Câu hỏi cụ thể là: “Bản quan hệ nào đã được chấp thuận cho loại đối tượng kết quả trong ca này?” Không đề xuất sửa kết quả hoặc làm thay đổi lịch sử phiên bản kết quả.

**Bài 4:** Lần đầu: theo A, `VỎ-NO` chỉ được chiếu rút gọn thành `LÕI-TU`. Lần sau: theo B, `VỎ-NO` tương ứng `LÕI-RE` trong phạm vi đã công bố. Hai kết luận thuộc hai lần giải thích bằng hai bản quan hệ; đề không cung cấp bằng chứng về một thay đổi nghiệp vụ của đối tượng. Phải giữ nguyên kết luận đầu và giới hạn của nó.

</details>

## Câu hỏi tự kiểm tra

1. Hai nhãn có cùng tiền tố và số thứ tự tăng dần có đủ chứng minh quan hệ nghĩa hoặc thứ tự nghiệp vụ không? Vì sao?
2. Một kết luận “tương đương trong phạm vi bài” có tự cho phép áp dụng theo chiều ngược lại không?
3. Vì sao một nhãn có trong B vẫn có thể phải tạm giữ khi đang xét A?
4. Một phép chiếu rút gọn khác một quan hệ tương đương đầy đủ ở điểm nào quan trọng nhất đối với khả năng phân biệt?
5. Nếu một bản quan hệ bị ngừng áp dụng cho ca mới, có được xóa các kết luận cũ dùng bản đó không? Vì sao?
6. Trong bài này, tạm giữ kết luận ánh xạ có nghĩa là dừng một hoạt động thực tế của cơ sở y tế không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Không.** Ký hiệu không công bố ý nghĩa hay lịch sử. Chỉ quan hệ đã được chấp thuận trong phạm vi đang xét mới cho phép một kết luận tương ứng; tên nhãn không chứng minh thứ tự.
2. **Không.** Bảng chỉ công nhận chiều ngoài → trong ở phạm vi đã nêu. Quan hệ ngược cần căn cứ riêng, không xuất hiện chỉ vì có quan hệ theo chiều thuận.
3. **Vì quan hệ chỉ được công bố cho một bản cụ thể.** Có dòng ở B không tạo thêm dòng cho A. Dùng dòng của B để bù là tạo một bản lai chưa được chấp thuận.
4. **Phép chiếu có thể làm mất phân biệt giữa nhiều nhãn gốc.** Với A, hai nhãn cùng về `LÕI-TU`; kết quả này không đủ phân biệt nhãn gốc và không được gọi là tương đương đầy đủ.
5. **Không.** Ngừng dùng cho ca mới không làm mất căn cứ của những lần giải trước. Cần giữ phiên bản và dấu vết lập luận, đồng thời nhận diện phần cần xem xét lại thay vì viết lại lịch sử.
6. **Không.** Đây chỉ là quyết định chưa đưa ra kết luận trong bài tập niêm phong. Nó không chỉ dẫn dừng chăm sóc, không tạo trạng thái thật và không cấp quyền thay đổi đối tượng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả; không coi nhãn của một loại là trạng thái của loại khác.
- [ ] Xác nhận mỗi ca dùng bảng chỉ khi đúng phạm vi lượt khám trừu tượng; sai hoặc thiếu phạm vi phải tạm giữ.
- [ ] Ghi đúng một bản quan hệ được chỉ định cho mỗi lần giải, không trộn dòng A/B hoặc mặc định dùng bản mới nhất.
- [ ] Kiểm tra từng nhãn ngoài có quan hệ được công bố trong đúng bản; không sửa ký hiệu để ép khớp.
- [ ] Tách riêng bốn loại kết luận: tương đương, chiếu mất chi tiết, không thể quy đổi và chưa biết.
- [ ] Với phép chiếu, nêu phần phân biệt bị mất và xác nhận không khôi phục duy nhất nhãn gốc từ nhãn rút gọn.
- [ ] Với mỗi ca tạm giữ, chỉ ra đúng phần còn thiếu, câu hỏi cần giải quyết và điều kiện xem xét lại trong mô hình.
- [ ] Giữ nguyên kết luận lịch sử cùng phiên bản; lần giải thích mới phải trình bày riêng và đối chiếu được.
- [ ] Không dùng nhãn để khẳng định sự kiện, thứ tự nghiệp vụ hay quyền thay đổi đối tượng không có trong đề.
- [ ] Không suy ra hành động đối với dữ liệu người bệnh, quy trình chăm sóc, kết quả hoặc trách nhiệm tài chính; toàn bộ sản phẩm chỉ dùng các ký hiệu học tập niêm phong.

## Kết luận

Ánh xạ trạng thái không phải chọn một tên nghe hợp lý. Đó là sử dụng một quan hệ đã được chấp thuận trong đúng phạm vi, đúng phiên bản và đúng mức chi tiết. Mô hình tốt không chỉ nói khi nào hai nhãn tương ứng, mà còn nói rõ khi nào thông tin bị mất, khi nào không thể biểu diễn và khi nào cần giữ kết luận để làm rõ.

Trong miền nghiệp vụ y tế, giữ riêng các loại đối tượng và giữ dấu vết của mỗi lần diễn giải quan trọng hơn việc cố làm cho mọi nhãn đều có một đích đến. Một kết luận “chưa đủ căn cứ” được giải thích rõ đáng tin cậy hơn một phép quy đổi được đoán ra.

## Tài liệu tham khảo

1. [HL7 FHIR R5, ConceptMap: Scope and Usage](https://www.hl7.org/fhir/conceptmap.html): Tra cứu nguyên tắc quan hệ ánh xạ có chiều và phụ thuộc ngữ cảnh sử dụng. Chỉ tham khảo phần khái niệm, không sử dụng các nội dung triển khai của trang cho bài tập.
2. [W3C, SKOS Reference: Mapping Properties, mục 10](https://www.w3.org/TR/skos-reference/#mapping): Tra cứu sự khác biệt về mức độ và loại quan hệ giữa các hệ khái niệm. Không đồng nhất ký hiệu hay phân loại riêng của bài với một biểu diễn SKOS chính thức.
3. [W3C, Data on the Web Best Practices: Data Versioning, mục 8.6](https://www.w3.org/TR/dwbp/#dataVersioning): Tra cứu lý do cần nhận diện phiên bản và mô tả lịch sử thay đổi để so sánh, giải thích lại kết luận. Bài chỉ vận dụng nguyên tắc phiên bản, không mô tả công bố dữ liệu hay kết nối thực tế.

Các nguồn cung cấp cơ sở tham khảo cho quan hệ nghĩa và quản lý phiên bản. Hai bộ nhãn niêm phong cùng bảng A/B hoàn toàn do bài học giả định; không có bảng quan hệ của đối tác thật và không thể chuyển các ký hiệu này thành chỉ dẫn nghiệp vụ.
