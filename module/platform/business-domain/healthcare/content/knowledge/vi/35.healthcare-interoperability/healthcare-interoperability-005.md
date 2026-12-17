# Tham chiếu MedicationDispense để đối chiếu sự kiện cấp thuốc

> **Trọng tâm:** MedicationDispense chỉ được dùng như tên khái niệm của một loại bản ghi lịch sử. Tất cả ví dụ là các hộp hồ sơ giả lập đã niêm phong; người học chỉ thấy nhãn định danh mờ nghĩa, quan hệ được công bố và dấu vết phiên bản. Kết quả bài tập là nhận xét về liên kết hồ sơ, không phải xác nhận một hoạt động ngoài đời đã diễn ra. **Nguyên tắc cốt lõi:** mỗi kết luận phải gắn với đúng nguồn, đối tượng, phiên bản, chứng cứ và phạm vi quyền đọc.

## Mục tiêu học tập

- Phân biệt ba loại bản ghi liên quan ở mức tên và mục đích ghi nhận, không đánh đồng chúng.
- Chỉ ra các nhãn nguồn, đối tượng, phiên bản còn thiếu trong một nhận xét lịch sử.
- Đối chiếu hai bản trích niêm phong và viết kết luận riêng cho từng bản trích, có dẫn phiếu chứng cứ.
- Phân loại được trường hợp thiếu chứng cứ, ngoài quyền đọc và sai lệch đã được chứng minh.
- Kiểm chứng một báo cáo học tập không suy ra sự kiện thực tế từ nhãn hồ sơ.

## 1. Phạm vi: đối chiếu nhãn hồ sơ lịch sử, không hướng dẫn thao tác thực tế

Trong chương Liên thông dữ liệu của BUSINESS_DOMAIN_HEALTHCARE, bài này xét một vấn đề hẹp: hai bản trích lưu trữ đang nói về **cùng bản ghi lịch sử và cùng phiên bản hay không**, và kết luận đối chiếu dựa vào chứng cứ nào.

Bài không mở nội dung bên trong các hộp, không dùng dữ liệu lâm sàng, không đưa cấu trúc dữ liệu FHIR, thông điệp, giao diện hay cách triển khai kết nối. Bài cũng không mô tả cách thực hiện, thay đổi hoặc quyết định bất kỳ hoạt động chuyên môn nào. Không suy ra nghĩa nghiệp vụ của nội dung bị niêm phong từ hình dạng mã.

Kiến thức BA nền tảng được giả định đã học trong BUSINESS_ANALYSIS. Ở đây, người học tập trung vào ranh giới hồ sơ trong vận hành cơ sở y tế và khả năng tái hiện một kết luận đối chiếu lịch sử.

## 2. Phân biệt loại bản ghi trước khi so sánh mã

### 2.1. Ba loại không thay thế nhau

HL7 FHIR phân biệt nhóm bản ghi yêu cầu với các nhóm bản ghi sự kiện. Trong bài này chỉ dùng sự phân biệt khái niệm đó, không dùng định nghĩa cấu trúc hay trạng thái kỹ thuật của từng tài nguyên. [HL7 FHIR R4: MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html), [HL7 FHIR R4: MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html).

| Tên khái niệm | Cách đọc trong bài | Giới hạn suy luận |
|---|---|---|
| MedicationRequest | Loại bản ghi yêu cầu được nhắc đến trong lịch sử hồ sơ | Có nhãn yêu cầu không đồng nghĩa có nhãn thuộc loại sự kiện khác |
| MedicationDispense | Tên loại bản ghi lịch sử đang được đối chiếu trong bài | Không dùng sự hiện diện của nhãn này để xác nhận một sự kiện thực tế hoặc tình trạng hiện tại |
| MedicationAdministration | Một loại bản ghi sự kiện khác, được phân biệt riêng ở mức loại hồ sơ | Không coi là đồng nghĩa với hai loại trên; bài không xem nội dung loại này |

Bảng là ranh giới **loại hồ sơ**, không phải sơ đồ các bước thực hiện. Không dựng chuỗi hành động từ thứ tự các hàng. Sự khác biệt giữa loại thứ ba và hai loại còn lại được HL7 mô tả riêng trong phần ranh giới tài nguyên. [HL7 FHIR R4: MedicationAdministration](https://hl7.org/fhir/R4/medicationadministration.html).

Một nhãn loại bị ghi nhầm là lỗi phân loại của tài liệu đối chiếu. Chỉ so sánh chuỗi ký tự mà bỏ qua loại bản ghi có thể làm cho hai hồ sơ khác nghĩa bị coi là một. Ngược lại, hai nhãn cùng loại cũng chưa chứng minh chúng là cùng đối tượng.

### 2.2. Không nhầm với hồ sơ người bệnh và lượt khám

Trong vận hành cơ sở y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, hồ sơ yêu cầu và hồ sơ kết quả là những đối tượng khác nhau. Một mã hồ sơ người bệnh có thể làm bối cảnh cho nhiều tài liệu, nhưng không trở thành mã chung cho tất cả các tài liệu đó.

Trong phạm vi các hộp niêm phong:

- Nhãn hồ sơ người bệnh chỉ nhận diện hồ sơ nền đã được đưa vào bộ học liệu.
- Nhãn lịch hẹn nhận diện hồ sơ lịch hẹn, không thay cho nhãn lượt khám.
- Nhãn lượt khám nhận diện hồ sơ lượt khám, không thay cho nhãn của mọi bản ghi liên quan.
- Nhãn bản ghi yêu cầu không thay cho nhãn bản ghi sự kiện hoặc nhãn hồ sơ kết quả.

Do đó, “cùng bối cảnh” không phải “cùng bản ghi”. Bài không thực hiện đối sánh nhân thân hay gộp hồ sơ người bệnh. Nếu một tài liệu đối chiếu đã ghi nhận một quan hệ bối cảnh, người học chỉ nhận xét quan hệ ấy trong đúng bản trích lịch sử được cung cấp.

## 3. Đơn vị đối chiếu là bản lịch sử có xuất xứ

### 3.1. Mã mờ nghĩa phải được đọc cùng phạm vi nguồn

Một mã mờ nghĩa, còn gọi là opaque ID, là nhãn không mang ý nghĩa nội dung đối với người đọc. Ví dụ `V4K8` không cho biết người bệnh, đặc tính nội dung, thời điểm thực tế hay tính hợp lệ của bất kỳ hoạt động nào.

Bài dùng ba yếu tố nhận diện ở mức khái niệm:

| Yếu tố trên thẻ lưu trữ giả lập | Câu hỏi cần trả lời |
|---|---|
| Nhãn nguồn | Mã này được ghi nhận trong phạm vi nguồn nào? |
| Nhãn đối tượng | Trong phạm vi nguồn ấy, hồ sơ nào đang được nói đến? |
| Nhãn phiên bản | Bản lịch sử cụ thể nào của hồ sơ đó được mang ra đối chiếu? |

Đây là cách tổ chức thẻ học tập, không phải tên trường, định dạng tham chiếu hay quy định triển khai của FHIR. Mọi mã dưới đây chỉ là chữ trên các thẻ niêm phong giả lập, không thể dùng để truy cập một hệ thống.

Nếu nguồn `A6Y3` và nguồn `B9W5` đều có nhãn đối tượng `V4K8`, chưa có cơ sở kết luận hai đối tượng là một. Cần chứng cứ quan hệ nhận diện riêng trong bộ lưu trữ được phép xem. Thiếu chứng cứ thì ghi nhận “chưa xác định quan hệ”, không chọn một nguồn theo cảm tính.

### 3.2. Phiên bản không phải một sự kiện mới

Trong bộ học liệu, đối tượng `V4K8` tại nguồn `A6Y3` có hai bản lịch sử mang nhãn `J3L7` và `N6B2`. Phiếu xuất xứ đã niêm phong cho biết bản `N6B2` được ghi nhận sau bản `J3L7` trong chuỗi tài liệu. Không thể biết quan hệ trước–sau chỉ bằng cách sắp xếp chữ hoặc số trong hai nhãn.

Hai phiên bản của cùng đối tượng không tự động là hai sự kiện thực tế. Hai bản sao của đúng một phiên bản cũng không thành hai đối tượng mới. Ngược lại, hai đối tượng khác mã không tự động là hai bản sao trùng. Cả ba nhận xét chỉ thuộc phạm vi nhận diện tài liệu.

Vì vậy, một báo cáo đối chiếu lịch sử cần giữ rõ:

1. Bản trích đang được đọc.
2. Nguồn và đối tượng được bản trích nhắc đến.
3. Phiên bản mà kết luận áp dụng.
4. Chứng cứ đã cho phép nối các nhãn.
5. Phần chưa được chứng minh hoặc không được phép xem.

Không dùng câu “bản mới nhất đã đúng” để xóa bỏ kết luận về bản trích cũ. Một kết luận lịch sử phải tái hiện được theo đúng tài liệu lúc đó, kể cả khi đã có tài liệu ghi nhận việc sửa nhãn liên kết.

### 3.3. Dấu vết xuất xứ và dấu vết truy cập trả lời hai câu hỏi khác nhau

Xuất xứ giúp giải thích một bản tài liệu đến từ đâu và liên quan thế nào với các bản trước. Dấu vết truy cập giúp giải thích ai đã xem hoặc thực hiện một hoạt động hồ sơ trong phạm vi được ghi nhận. Hai lớp bằng chứng này không nên bị coi là một. HL7 phân biệt khái niệm Provenance với AuditEvent; ở đây chỉ mượn cách phân biệt mục đích, không mô tả tài nguyên kỹ thuật. [HL7 FHIR R4: Provenance, Scope and Usage](https://hl7.org/fhir/R4/provenance.html).

Một dòng ghi nhận “đã xem nhãn” không chứng minh liên kết giữa hai hộp là đúng. Một phiếu xuất xứ đầy đủ cũng không mặc nhiên cho phép mọi người mở tài liệu. Kết luận đối chiếu cần đúng cả đối tượng, phiên bản, chứng cứ và quyền đọc.

## 4. Sản phẩm mẫu: đối chiếu hai bản trích đã niêm phong

### 4.1. Dữ kiện cố định

Cơ sở y tế giả lập có bộ lưu trữ phục vụ học tập, không chứa nội dung hồ sơ thật. Toàn bộ tài liệu sau đã tồn tại và đã niêm phong trước khi bắt đầu bài tập. Không có thao tác tạo, sửa hay gửi hồ sơ trong tình huống.

Quy ước đọc:

- `F8N3` và `Q5R1` là nhãn hai bản trích lưu trữ, không phải thời điểm của một hoạt động thực tế.
- `A6Y3` là nhãn nguồn của các hộp được xét chính.
- Tên loại chỉ là nhãn phân loại đã công bố trên thẻ; phần bên trong luôn đóng.
- Các nhãn phiên bản là mờ nghĩa. Quan hệ giữa chúng chỉ được biết từ phiếu chứng cứ đã cho sẵn.

| Nguồn | Đối tượng | Phiên bản được cung cấp | Loại nhãn công bố |
|---|---|---|---|
| `A6Y3` | `V4K8` | `J3L7` | Bản ghi lịch sử thuộc loại đang đối chiếu |
| `A6Y3` | `V4K8` | `N6B2` | Cùng loại, bản lịch sử khác của cùng đối tượng |
| `A6Y3` | `H7M2` | `D8S1` | Bản ghi yêu cầu lịch sử |
| `A6Y3` | `H7M9` | `P4T6` | Một bản ghi yêu cầu lịch sử khác |
| `B9W5` | `V4K8` | `J3L7` | Hộp khác nguồn, chỉ biết nhãn ngoài |

Không có bảng ánh xạ giữa hai nguồn trong phạm vi bài. Vì thế, hàng cuối không được dùng thay thế cho hàng đầu, dù nhãn đối tượng và phiên bản nhìn giống nhau.

Hai bản trích công bố các liên kết sau:

| Bản trích niêm phong | Bản lịch sử được nhắc đến tại nguồn `A6Y3` | Bản yêu cầu được liên kết tại cùng nguồn |
|---|---|---|
| `F8N3` | Đối tượng `V4K8`, phiên bản `J3L7` | Đối tượng `H7M9`, phiên bản `P4T6` |
| `Q5R1` | Đối tượng `V4K8`, phiên bản `N6B2` | Đối tượng `H7M2`, phiên bản `D8S1` |

Phiếu chứng cứ niêm phong `C2T6` được cho sẵn với ba nhận định về **nhãn tài liệu**:

1. Hai bản `J3L7` và `N6B2` thuộc cùng đối tượng `V4K8` của nguồn `A6Y3`.
2. `N6B2` là bản kế tiếp được ghi nhận trong chuỗi lịch sử của đối tượng này.
3. Sự khác nhau được công bố là việc sửa nhãn liên kết hồ sơ: bản trích `F8N3` có nhãn liên kết bị ghi nhận sai; bản trích `Q5R1` đã ghi nhận liên kết đến `H7M2`, phiên bản `D8S1`.

Phiếu không công bố nội dung bên trong bất kỳ hộp nào. Nó không chứng minh diễn biến thực tế và không cho phép suy luận thêm ngoài ba nhận định trên. Việc sửa nhãn đã là một phần của lịch sử giả lập có sẵn, không phải đề nghị người học thực hiện sửa đổi.

### 4.2. Hình dung quan hệ mà không biến thành sơ đồ thao tác

```mermaid
flowchart LR
    F["Bản trích F8N3 đã niêm phong"] --- V1["A6Y3 · V4K8 · J3L7"]
    V1 --- R1["A6Y3 · H7M9 · P4T6"]
    Q["Bản trích Q5R1 đã niêm phong"] --- V2["A6Y3 · V4K8 · N6B2"]
    V2 --- R2["A6Y3 · H7M2 · D8S1"]
    C["Phiếu C2T6: chứng cứ lịch sử của nhãn liên kết"] -.-> V1
    C -.-> V2
```

Đường liền chỉ diễn tả nhãn liên kết được công bố trong từng bản trích, **không khẳng định liên kết ấy đúng**. Đường nét đứt chỉ phạm vi chứng cứ. Sơ đồ không thể hiện luồng thực hiện dịch vụ, không mô tả nội dung hộp và không mô tả trao đổi dữ liệu kỹ thuật.

### 4.3. Kết luận đối chiếu có thể bảo vệ được

| Câu hỏi | Kết luận trong phạm vi bộ học liệu | Căn cứ và giới hạn |
|---|---|---|
| Hai hàng `V4K8` ở nguồn `A6Y3` có cùng đối tượng không? | Có, là hai bản lịch sử của cùng đối tượng | Phiếu `C2T6`; không suy ra từ việc mã giống nhau đơn thuần |
| Bản trích `F8N3` công bố liên kết nào? | Đến `H7M9`, bản `P4T6` | Giữ nguyên mô tả lịch sử của bản trích, kèm nhận định sai nhãn từ `C2T6` |
| Bản trích `Q5R1` công bố liên kết nào? | Đến `H7M2`, bản `D8S1` | Đúng phạm vi nhận định về nhãn đã cho trong `C2T6` |
| Có thể thay hàng thuộc nguồn `A6Y3` bằng hàng thuộc nguồn `B9W5` không? | Không đủ chứng cứ để thay thế | Không có quan hệ nhận diện liên nguồn được công bố |
| Có thể khẳng định một sự kiện thực tế từ các liên kết này không? | Không | Bộ học liệu chỉ cho nhãn hồ sơ lịch sử đã niêm phong |
| Có thể kết luận về loại bản ghi sự kiện khác không có trong bảng không? | Không | Không có hộp tương ứng trong gói không chứng minh điều gì ngoài phạm vi gói |

Một câu kết luận mẫu:

> Trong bản trích `Q5R1`, nhãn đối tượng `V4K8` tại nguồn `A6Y3`, bản `N6B2`, được ghi nhận liên kết với `H7M2`, bản `D8S1`, theo phiếu `C2T6`. Bản trích `F8N3` được giữ riêng với liên kết cũ đã được phiếu này ghi nhận là sai nhãn. Kết luận chỉ áp dụng cho nhãn tài liệu lịch sử trong bộ học liệu, không xác nhận nội dung hộp hoặc hoạt động thực tế.

Điểm quan trọng không phải là chọn một mã “trông hợp lý”. Người phân tích phải chỉ được vì sao một kết luận có căn cứ và phần nào vẫn nằm ngoài khả năng chứng minh.

### 4.4. Sản phẩm đầu-cuối và điều kiện nghiệm thu

**Bối cảnh chấp thuận:** trong tình huống giả lập này, các thẻ nhãn, hai bản trích và phiếu `C2T6` đã được người thẩm định lưu trữ chấp thuận công bố trong gói học tập. Chấp thuận ở đây chỉ cho phép đọc các nhãn và quan hệ phiên bản đã nêu, không cho phép mở hộp và không xác nhận mọi nhãn liên kết đều đúng. Bản trích cũ vẫn có thể được công bố để minh họa một sai lệch đã được chứng minh.

Điểm đầu của bài đối chiếu là gói công bố này. Người đối chiếu chỉ xét các thẻ thuộc phạm vi được đọc, phân biệt hai bản lịch sử bằng chứng cứ đã niêm phong, rồi lập **bảng kết luận ở mục 4.3 và đoạn nhận xét mẫu ngay sau bảng**. Đây là sản phẩm hoàn chỉnh: nó mô tả liên kết trong cả hai bản trích, giữ nhận định sai nhãn của bản cũ, nêu chứng cứ của bản kế tiếp và chặn suy luận liên nguồn. Điểm kết thúc là một kết luận đọc lại được từ đúng gói tài liệu, không phải việc thay đổi hồ sơ hoặc xác nhận hoạt động ngoài đời.

Bốn điểm phân tích thiết kế:

1. **Tách bản trích khỏi đối tượng:** `F8N3` và `Q5R1` là phạm vi quan sát; `V4K8` là đối tượng được nhắc đến. Tách như vậy giữ được hai nhận xét lịch sử mà không biến chúng thành hai đối tượng.
2. **Giữ phiên bản ở cả hai đầu quan hệ:** nhận xét về `N6B2` phải đi cùng bản `D8S1` của `H7M2`. Bỏ phiên bản của một đầu sẽ làm mất khả năng biết chính xác tài liệu nào đã được đối chiếu. Đây chỉ là cách viết nhận xét học tập, không phải cú pháp tham chiếu kỹ thuật.
3. **Tách mô tả khỏi đánh giá:** “`F8N3` công bố liên kết đến `H7M9`, bản `P4T6`” là mô tả; “liên kết ấy bị ghi nhận sai nhãn” là nhận định dựa trên `C2T6`. Nhờ vậy, báo cáo không viết lại quá khứ bằng nhãn của bản kế tiếp.
4. **Giới hạn chứng cứ và quyền đọc:** việc công bố nhãn là điều kiện đọc, còn `C2T6` là căn cứ cho quan hệ lịch sử. Thiếu một trong hai, kết luận phải thu hẹp tương ứng. Không lấy dấu vết xem làm chứng cứ thay thế.

Bộ điều kiện nghiệm thu dưới đây dành cho **văn bản kết luận**, không phải cấu trúc dữ liệu hay kiểm thử kết nối:

| Điều kiện đã cho (Given) | Nhận xét được kiểm tra (When) | Kết quả đạt yêu cầu (Then) |
|---|---|---|
| `F8N3` và `C2T6` thuộc phạm vi đọc đã chấp thuận | Báo cáo mô tả bản lịch sử `J3L7` | Giữ liên kết công bố đến `H7M9`, bản `P4T6`; ghi riêng nhận định sai nhãn có căn cứ `C2T6` |
| `Q5R1` và `C2T6` thuộc phạm vi đọc đã chấp thuận | Báo cáo mô tả bản lịch sử `N6B2` | Nêu đúng nguồn `A6Y3`, đối tượng `V4K8`, bản `N6B2` và liên kết đến `H7M2`, bản `D8S1` |
| Một nhận xét chỉ ghi `A6Y3` và `V4K8` | Người rà soát xét phạm vi kết luận | Đánh dấu chưa xác định phiên bản; không tự chọn một trong hai bản trích |
| Phiếu `C2T6` nằm ngoài quyền đọc trong một ca kiểm tra riêng | Người rà soát xét nhận định “bản sau sửa bản trước” | Không đánh giá nhận định đó trong quyền hiện có; chỉ mô tả các nhãn được phép xem |
| Có thẻ nguồn `B9W5` nhưng không có chứng cứ nhận diện liên nguồn | Báo cáo xét khả năng đồng nhất hai hộp | Giữ riêng nguồn, ghi chưa xác định quan hệ; không thay thế một hộp cho hộp kia |

Hai hàng thiếu phiên bản và ngoài quyền đọc là các **nhánh ngoại lệ độc lập** để nghiệm thu. Chúng không sửa dữ kiện cố định ở mục 4.1. Trong nhánh thiếu phiên bản, sản phẩm chỉ kết luận ở mức đối tượng; trong nhánh ngoài quyền đọc, sản phẩm không tự khẳng định nhãn nào sai. Không nhánh nào yêu cầu mở hộp hoặc thay đổi quan hệ đã niêm phong.

## Lỗi thường gặp và cách sửa

### Có đối tượng nhưng thiếu phiên bản

Nếu bản tóm tắt chỉ nói `A6Y3` — `V4K8` mà không nêu phiên bản, chưa biết nó thuộc phạm vi nhận xét của `F8N3` hay `Q5R1`. Không tự lấy bản xuất hiện ở cuối bảng. Cách diễn đạt phù hợp là: “Nhận diện được đối tượng ở mức nhãn, chưa xác định bản lịch sử cần đối chiếu”.

**Biểu hiện sai:** báo cáo coi riêng nhãn nguồn và đối tượng là đủ để chọn bản lịch sử. **Nguyên nhân và hệ quả:** bỏ mất phạm vi phiên bản làm nhận định về liên kết cũ có thể bị gán sang bản kế tiếp. **Cách sửa:** ghi rõ phần đã nhận diện được và phần phiên bản còn thiếu; không tự hoàn thiện bằng thứ tự trong bảng.

### Có hai bản sao của cùng một bản niêm phong

Giả sử tập học liệu có hai bản sao đọc được của bản trích `Q5R1`. Nếu dấu nhận diện bản trích và các nhãn được công bố đều cho biết đó là cùng bản sao lịch sử, việc xuất hiện hai lần không làm tăng số đối tượng gốc. Báo cáo có thể ghi “hai bản sao của cùng bản trích” thay vì mô tả thành hai sự kiện.

Kết luận này không cho phép tự xóa một hồ sơ nguồn hay tự gộp hai đối tượng khác mã. Bài chỉ phân loại bản sao trong bộ học liệu đã đóng.

**Biểu hiện sai:** đếm mỗi lần xuất hiện của bản trích thành một đối tượng hay một sự kiện mới. **Nguyên nhân và hệ quả:** nhầm bản sao với đối tượng gốc khiến báo cáo phóng đại số trường hợp đã được chứng minh. **Cách sửa:** nêu “hai bản sao của cùng bản trích” khi chứng cứ nhãn xác nhận điều đó; không suy ra quyền xóa hoặc gộp hồ sơ nguồn.

### Nhãn giống nhau nhưng khác nguồn

Đối tượng `V4K8` tại nguồn `B9W5` không được kéo vào chuỗi của nguồn `A6Y3` chỉ vì trùng chữ. Kết luận cần giữ rõ hai phạm vi nguồn. Khi thiếu chứng cứ nhận diện chung, “không xác định quan hệ” chính xác hơn “trùng hồ sơ”.

**Biểu hiện sai:** bỏ tên nguồn vì phần nhãn đối tượng trông giống nhau. **Nguyên nhân và hệ quả:** nhầm phạm vi nhận diện tạo quan hệ liên nguồn chưa từng được chứng minh. **Cách sửa:** giữ nguồn đi kèm đối tượng và phiên bản trong từng nhận xét; thiếu chứng cứ chung thì ghi chưa xác định quan hệ.

### Có bản kế tiếp nhưng không có chứng cứ giải thích quan hệ

Một nhãn phiên bản khác chưa đủ để kết luận đó là bản kế tiếp hoặc là bản sửa của bản nào. Trong tình huống xuyên suốt, chính phiếu `C2T6` cung cấp quan hệ ấy. Nếu bỏ phiếu khỏi bộ tài liệu, mức kết luận phải giảm theo; không được giữ kết luận cũ bằng phỏng đoán.

**Biểu hiện sai:** suy ra quan hệ kế tiếp hoặc sửa nhãn bằng cách sắp thứ tự các mã mờ nghĩa. **Nguyên nhân và hệ quả:** đọc ý nghĩa không có trong mã dẫn đến lịch sử giả. **Cách sửa:** chỉ nêu quan hệ kế tiếp hoặc sửa nhãn khi phiếu chứng cứ được phép đọc đã công bố quan hệ ấy; nếu không, chỉ ghi hai nhãn phiên bản khác nhau.

### Có dấu vết xem nhưng thiếu dấu vết xuất xứ

Thông tin rằng một vai trò đã xem bản trích không giải thích được nhãn liên kết được hình thành ra sao. Không dùng dấu vết truy cập để thay thế chứng cứ quan hệ phiên bản. Tương tự, việc một bản trích có xuất xứ không xác nhận người đang đọc có quyền xem nó.

**Biểu hiện sai:** lấy dòng “đã xem” làm bằng chứng rằng liên kết đúng hoặc mọi người đều có quyền đọc. **Nguyên nhân và hệ quả:** gộp mục đích kiểm toán, xuất xứ và quyền đọc làm kết luận không có đủ căn cứ. **Cách sửa:** đối chiếu riêng phạm vi quyền và chứng cứ quan hệ lịch sử; dòng ghi nhận việc xem không thay thế hai căn cứ đó.

### Kết luận vượt quá nhãn được công bố

Những phát biểu như “sự kiện ngoài đời chắc chắn đã xảy ra”, “không có trong gói tức là chưa xảy ra” hoặc “cùng hồ sơ người bệnh nên là cùng bản ghi” đều vượt quá bộ dữ kiện. Cần thu hẹp nhận xét về đúng loại hồ sơ, bản trích và phiên bản đang có, không bổ sung mô tả về nội dung bị niêm phong.

**Biểu hiện sai:** dùng nhãn loại hoặc sự vắng mặt của một hộp để khẳng định một diễn biến thực tế. **Nguyên nhân và hệ quả:** coi gói học liệu là toàn bộ thực tế khiến kết luận vượt phạm vi chứng minh. **Cách sửa:** viết lại nhận xét với giới hạn “trong gói nhãn được phép đọc”, giữ riêng hồ sơ bối cảnh và bản ghi đang đối chiếu.

## 5. Quyền đọc và trách nhiệm đối với kết luận

Bảng dưới đây là quy ước phân vai của bài tập, không phải vai trò chuẩn FHIR hay hướng dẫn cấu hình hệ thống.

| Vai trò giả lập | Phạm vi thông tin được đọc trong bài | Trách nhiệm đối với nhận xét |
|---|---|---|
| Người đối chiếu nhãn | Những thẻ và quan hệ đã công bố trong gói học liệu được giao | Nêu đúng nguồn, đối tượng, phiên bản và giới hạn kết luận |
| Người thẩm định lưu trữ | Các phiếu chứng cứ niêm phong đã được đưa vào phạm vi thẩm định | Kiểm tra kết luận có dựa trên đúng phiếu và đúng bản trích không |
| Người rà soát quyền | Bản ghi quyền xem và dấu vết truy cập thuộc phạm vi được giao | Xác định hoạt động đọc có phù hợp với quyền đã được cấp trong bài không |

Không vai trò nào trong bài được mở nội dung bị niêm phong hoặc sửa hồ sơ nguồn. Quyền đọc một bản trích không tự mở rộng sang mọi bản trích có cùng mã bối cảnh. Quyền đọc nhãn không phải quyền xem toàn bộ hồ sơ.

Nếu một nhãn không nằm trong phạm vi được phép đọc, kết quả nên ghi “không được đánh giá trong phạm vi quyền hiện có”. Không đổi thành “không tồn tại”, “sai” hay “không phù hợp”. Đây là những kết luận khác nhau:

- **Thiếu chứng cứ:** chưa có tài liệu cần thiết trong gói được giao.
- **Ngoài quyền đọc:** không được đánh giá nhãn/tài liệu đó trong phạm vi bài.
- **Sai lệch được chứng minh:** có chứng cứ hợp lệ trong gói cho thấy một nhãn liên kết bị ghi nhận sai.

Trong báo cáo học tập, chỉ lặp lại những nhãn cần thiết để giải thích nhận xét. Không bổ sung thông tin nhân thân, nội dung chuyên môn hoặc diễn giải chưa được công bố của các hộp.

## Bài thực hành

Năm ca sau **độc lập với nhau và với sản phẩm mẫu**. Mỗi ca chỉ có nhãn giả lập của tài liệu đã niêm phong, đã được chấp thuận công bố trong đúng phạm vi nêu ở đề. Không chuyển chứng cứ từ ca này sang ca khác. Đầu ra đều là văn bản học tập, không phải yêu cầu sửa hồ sơ hoặc triển khai kết nối.

### Bài 1. Phân biệt bản sao và phiên bản

**Đầu vào:** bản trích `K4U7` công bố nguồn `D6P2`, đối tượng `M8V3`, bản `T9C4`. Gói học liệu chứa hai bản sao của chính bản trích `K4U7`; phiếu nhận diện đã công bố xác nhận cả hai có cùng nhãn và cùng phạm vi bản lịch sử. Không có phiên bản khác trong gói.

**Đầu ra yêu cầu:** viết hai câu phân biệt số bản sao với số đối tượng và phiên bản được chứng minh; giải thích vì sao không thể chuyển số bản sao thành số sự kiện ngoài đời.

### Bài 2. Giữ phạm vi nguồn

**Đầu vào:** hai thẻ công bố cùng nhãn đối tượng `R7E2` và cùng nhãn phiên bản `U3H8`, nhưng một thẻ thuộc nguồn `A2K5`, thẻ kia thuộc nguồn `B4N9`. Không có phiếu nhận diện liên nguồn; cả hai chỉ công bố loại “bản ghi lịch sử”.

**Đầu ra yêu cầu:** viết một kết luận tối đa ba câu, giữ đủ nhãn của hai nguồn, nêu mức chứng minh hiện có và bác bỏ hoặc chấp nhận nhận xét “chắc chắn trùng một hồ sơ” kèm lý do.

### Bài 3. Giữ riêng liên kết cũ và liên kết đã được đính chính trong lịch sử

**Đầu vào:** tại nguồn `P6L2`, bản trích `E8Q4` công bố đối tượng `W3N7`, bản `A9F2`, liên kết với đối tượng `Y5K8`, bản `B2D6`. Bản trích `G4T9` công bố cùng đối tượng `W3N7`, bản `C7H3`, liên kết với đối tượng `Z6M4`, bản `D8R5`. Mọi đối tượng được nhắc trong ca đều thuộc nguồn `P6L2`. Phiếu niêm phong `L2V8` nằm trong quyền đọc, xác nhận `C7H3` là bản kế tiếp và khác biệt đã được ghi nhận là sửa nhãn liên kết sai của bản trước. Các quan hệ phiên bản này đã có sẵn trong gói công bố được chấp thuận.

**Đầu ra yêu cầu:** lập bảng hai hàng, mỗi hàng ứng với một bản trích, nêu đủ liên kết lịch sử và căn cứ đánh giá. Thêm một câu giải thích vì sao không thay nội dung mô tả `E8Q4` bằng nhãn của `G4T9`.

### Bài 4. Có nhãn nhưng không có quyền đọc chứng cứ

**Đầu vào:** bản trích `F7D2` và `H3V6` thuộc phạm vi đọc của vai trò người đối chiếu. Chúng công bố cùng đối tượng `N8K4` tại nguồn `S5P9` với hai bản `J2M7` và `L6Q3`, mỗi bản công bố một liên kết khác nhau. Một dòng ghi nhận đã có người xem bản trích cũng được phép đọc. Phiếu quan hệ phiên bản `T4A8` không thuộc quyền đọc của vai trò này; không có chứng cứ quan hệ nào khác trong gói được giao.

**Đầu ra yêu cầu:** viết ba ý: điều mô tả được, điều không được đánh giá trong quyền hiện có, và lý do dòng “đã xem” không chứng minh bản nào sửa bản nào.

### Bài 5. Nghiệm thu nhận xét thiếu phiên bản

**Đầu vào:** gói công bố đã được chấp thuận có hai thẻ cùng nguồn `V2B7`, cùng đối tượng `K9R4`, với các bản `M3F8` và `P6H2`. Phiếu `X7C5` thuộc quyền đọc xác nhận đây là hai bản của cùng đối tượng, nhưng không công bố thứ tự hoặc lý do khác biệt. Một bản tóm tắt chỉ viết: “`V2B7` có `K9R4`”. Người rà soát tự ghi thêm: “bản đúng là `P6H2` vì mã đứng sau `M3F8`”. Gói không công bố nội dung hộp, quan hệ bối cảnh hay chứng cứ nào khác.

**Đầu ra yêu cầu:** sửa bản tóm tắt thành một đoạn không quá bốn câu, chỉ rõ phần nhận diện đã được chứng minh, phần chưa xác định và suy luận phải bỏ. Viết thêm ba điều kiện nghiệm thu cụ thể cho đoạn đã sửa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** có hai bản sao của một bản trích, cùng chỉ đến một đối tượng `M8V3` của nguồn `D6P2` ở phiên bản `T9C4` đã được chứng minh. Đây là số lượng tài liệu trong gói, không phải số sự kiện thực tế, vì không có chứng cứ về nội dung hay diễn biến ngoài đời.

2. **Bài 2:** thẻ `A2K5` và thẻ `B4N9` cùng mang nhãn `R7E2`, bản `U3H8`, nhưng vẫn phải giữ riêng phạm vi nguồn. Nhận xét “chắc chắn trùng một hồ sơ” không được chứng minh. Nhãn giống nhau và cùng loại chưa thay thế được chứng cứ nhận diện liên nguồn.

3. **Bài 3:**

   | Bản trích | Liên kết được công bố tại nguồn `P6L2` | Đánh giá và căn cứ |
   |---|---|---|
   | `E8Q4` | `W3N7`, bản `A9F2`, liên kết với `Y5K8`, bản `B2D6` | Giữ nguyên mô tả lịch sử; ghi riêng nhận định sai nhãn theo `L2V8` |
   | `G4T9` | `W3N7`, bản `C7H3`, liên kết với `Z6M4`, bản `D8R5` | Ghi nhận đây là liên kết trong bản kế tiếp theo `L2V8` |

   Không thay mô tả `E8Q4` bằng nhãn của `G4T9`, vì làm vậy sẽ mất khả năng tái hiện liên kết đã được công bố trong bản cũ. Việc đính chính là quan hệ lịch sử được phiếu xác nhận, không phải thao tác người học thực hiện.

4. **Bài 4:** mô tả được rằng `F7D2` và `H3V6` công bố các bản `J2M7` và `L6Q3` của đối tượng `N8K4`, nguồn `S5P9`, với liên kết khác nhau. Không đánh giá được bản nào kế tiếp hay nhãn nào sai trong quyền hiện có, vì `T4A8` nằm ngoài phạm vi đọc và không có chứng cứ khác. Dòng “đã xem” chỉ ghi nhận việc xem, không cung cấp quan hệ xuất xứ hoặc quyền đọc phiếu bị giới hạn.

5. **Bài 5:** đoạn sửa có thể là: “Trong gói được phép đọc, nguồn `V2B7` có đối tượng `K9R4` với hai bản `M3F8` và `P6H2`, được phiếu `X7C5` xác nhận là cùng đối tượng. Bản tóm tắt chưa xác định phiên bản làm phạm vi nhận xét. Không đủ chứng cứ về thứ tự hay tính đúng của từng bản; thứ tự ký tự của mã mờ nghĩa không cung cấp căn cứ đó.” Ba điều kiện nghiệm thu: nêu đủ nguồn, đối tượng và hai phiên bản đã biết; đánh dấu rõ chưa xác định bản cần đối chiếu; không gọi một bản “đúng” hoặc “kế tiếp” khi `X7C5` không xác nhận. Các điều kiện này kiểm tra đúng ba chỗ bản tóm tắt ban đầu đã gộp hoặc suy diễn.

</details>

## Câu hỏi tự kiểm tra

1. Phân biệt loại bản ghi với nhận diện đối tượng giúp tránh nhầm lẫn nào khi hai mã nhìn giống nhau?
2. Vì sao cùng hồ sơ người bệnh hoặc cùng lượt khám chưa chứng minh hai bản ghi là một?
3. Từ riêng hai nhãn phiên bản mờ nghĩa khác nhau, có biết được quan hệ trước–sau không? Vì sao?
4. Việc một loại bản ghi không xuất hiện trong gói niêm phong cho phép kết luận đến đâu?
5. Xuất xứ và dấu vết truy cập trả lời hai câu hỏi khác nhau như thế nào?
6. Chấp thuận công bố một liên kết lịch sử có đồng nghĩa xác nhận liên kết ấy đúng không? Hãy giải thích bằng ranh giới giữa quyền đọc và chứng cứ.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** loại bản ghi trả lời hồ sơ thuộc nhóm khái niệm nào; nhận diện đối tượng trả lời hồ sơ nào trong một phạm vi nguồn. Hai mã trông giống nhau có thể thuộc hai loại hoặc hai nguồn khác nhau; ngược lại, cùng loại không chứng minh cùng đối tượng.

2. **Câu 2:** hồ sơ người bệnh và lượt khám là bối cảnh, không phải mã chung của mọi bản ghi liên quan. Một bối cảnh có thể đi với nhiều tài liệu; quan hệ đồng nhất đối tượng cần chứng cứ riêng.

3. **Câu 3:** không. Mã mờ nghĩa không công bố thứ tự thời gian; phải có chứng cứ được phép đọc xác nhận quan hệ phiên bản. Có hai phiên bản cũng không chứng minh hai sự kiện thực tế.

4. **Câu 4:** chỉ kết luận loại bản ghi đó không được công bố trong gói đang đọc. Gói không đại diện toàn bộ thực tế nên không chứng minh sự kiện tương ứng chưa từng tồn tại hay xảy ra.

5. **Câu 5:** xuất xứ giúp giải thích nguồn gốc và quan hệ lịch sử của tài liệu; dấu vết truy cập giúp giải thích ai đã xem hoặc có hoạt động hồ sơ nào được ghi nhận. Hai mục đích có thể liên quan nhưng không thay thế nhau, và đều không tự mở rộng quyền đọc.

6. **Câu 6:** không. Chấp thuận công bố xác định nhãn nào được phép đọc; chứng cứ xác định nhận định nào về nhãn được bảo vệ. Một liên kết cũ đã được chứng minh là sai nhãn vẫn có thể được chấp thuận công bố để đối chiếu lịch sử, như `F8N3` trong sản phẩm mẫu.

</details>

## Checklist nghiệm thu

- [ ] Giữ nguyên tên khái niệm của từng loại bản ghi, không biến bảng phân loại thành chuỗi hành động thực tế.
- [ ] Mỗi nhận xét chỉ rõ bản trích và phạm vi nguồn đang được đối chiếu.
- [ ] Mỗi nhận xét đủ nhãn đối tượng và phiên bản, hoặc ghi rõ phần phiên bản chưa xác định.
- [ ] Nêu phiên bản của cả hai đầu khi mô tả một liên kết lịch sử đã được công bố.
- [ ] Giữ riêng liên kết trong bản trích cũ và nhận định đính chính có căn cứ; không viết đè lịch sử.
- [ ] Chỉ nêu quan hệ kế tiếp hoặc sai nhãn khi có phiếu chứng cứ nằm trong quyền đọc.
- [ ] Không đồng nhất hai nguồn chỉ vì cùng mã đối tượng hoặc mã phiên bản.
- [ ] Phân biệt rõ thiếu chứng cứ, ngoài quyền đọc và sai lệch đã được chứng minh.
- [ ] Không dùng dấu vết xem hoặc chấp thuận công bố để thay thế chứng cứ về tính đúng của liên kết.
- [ ] Chỉ nhận xét các nhãn được phép đọc, không mở rộng sang nội dung hộp, sự kiện thực tế hoặc kết luận chuyên môn.

## Ghi nhớ

Điểm chốt của bài: một tham chiếu lịch sử hữu ích không chỉ là mã giống nhau. Nó cần có phạm vi nguồn, đối tượng, phiên bản, chứng cứ và giới hạn quyền đọc rõ ràng; kết luận chỉ được mạnh đến mức các nhãn hồ sơ niêm phong thực sự chứng minh.

## Tài liệu tham khảo

Bài sử dụng tài liệu HL7 FHIR R4 để giữ nhất quán thuật ngữ ở mức khái niệm. R4 là phiên bản được chọn cho việc tham khảo này, không phải tuyên bố về phiên bản đang dùng tại một cơ sở y tế. Các quy ước thẻ, nhãn, quyền đọc và tình huống ở trên là thiết kế học tập riêng, không được coi là quy định của HL7.

1. [HL7 FHIR R4 — MedicationDispense, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/medicationdispense.html): tham khảo tên loại bản ghi và ranh giới khái niệm với các loại liên quan; không dùng nội dung kỹ thuật của trang làm bài triển khai.
2. [HL7 FHIR R4 — MedicationRequest, Scope and Usage](https://hl7.org/fhir/R4/medicationrequest.html): tham khảo việc phân biệt loại bản ghi yêu cầu; không diễn giải thành thao tác thực hiện.
3. [HL7 FHIR R4 — MedicationAdministration, Boundaries and Relationships](https://hl7.org/fhir/R4/medicationadministration.html): tham khảo để không đánh đồng các loại bản ghi; không sử dụng nội dung bên trong loại hồ sơ này.
4. [HL7 FHIR R4 — Provenance, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tham khảo khái niệm xuất xứ, quan hệ phiên bản và sự khác biệt về mục đích với dấu vết kiểm toán.
