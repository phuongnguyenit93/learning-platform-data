# Truy vết quyền phê duyệt hủy dịch vụ, giảm phí và hoàn tiền

> **Trọng tâm bài học:** Lần theo tuyên bố phê duyệt giả lập đến đúng ảnh chụp khai báo, chủ thể, đối tượng có phiên bản và bản ghi quan sát trong gói do giảng viên cung cấp. **Nguyên tắc cốt lõi:** Nhất quán giữa các tham chiếu chỉ cho phép nhận xét về metadata của gói, không chứng minh thẩm quyền thực tế hay việc đã thực hiện một nghiệp vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt nhãn tuyên bố `APPROVED`, bản ghi quan sát và kết luận đọc đối chứng bằng ba câu mô tả riêng.
- Lập đường tham chiếu từ danh mục đến tuyên bố, ảnh chụp và quan sát, giữ nguyên mã đối tượng cùng phiên bản.
- Đối chiếu bộ nhãn chủ thể, ngữ cảnh, phạm vi và khoảng thứ tự theo đúng quy ước của đề.
- Phân loại dữ kiện thiếu, mâu thuẫn và không đủ căn cứ so thứ tự mà không tự bổ sung hiện vật.
- Viết phiếu nhận xét chỉ đọc có căn cứ cụ thể và giới hạn kết luận ngay cạnh nhận xét.

## Phạm vi bài học: đọc bằng chứng giả lập, không thực hiện nghiệp vụ

Trong chương **Nhật ký và đối chứng** của BUSINESS_DOMAIN_HEALTHCARE, bài này xem xét một câu hỏi hẹp: **với một gói metadata phê duyệt giả lập đã niêm phong, người đọc có lần được các tham chiếu để giải thích tuyên bố về người phê duyệt, phạm vi và phiên bản hay không?**

Các cụm “hủy dịch vụ”, “giảm phí” và “hoàn tiền” trong tiêu đề chỉ là ba nhãn ngữ cảnh của tài liệu học tập. Chúng không phải ba bước cần thực hiện. Người học không tạo yêu cầu, không phê duyệt, không thao tác dịch vụ, không tính hoặc thay đổi khoản phải chịu, không thực hiện giao dịch và không cấp hay sửa quyền. Đầu ra duy nhất là phiếu nhận xét về sự đầy đủ, nhất quán và giới hạn của các tham chiếu **bên trong gói giả lập**.

Toàn bộ mã dưới đây là nhãn mờ do đề bài đặt ra. Chúng không đại diện cho người bệnh, nhân viên, tài khoản, dịch vụ hoặc khoản thanh toán có thật. Không có dữ liệu người bệnh hay dữ liệu thanh toán. Không sử dụng tiền tệ, đơn giá hoặc tỷ lệ. Nếu một lớp học dùng điểm để đánh giá bài làm, đó chỉ là điểm không thể quy đổi, không phải đại lượng nghiệp vụ.

Bài không hướng dẫn chẩn đoán, điều trị, tài chính, kế toán, pháp lý, cấu hình bảo mật hoặc triển khai kiểm soát truy cập. “Phạm vi” và “chủ thể” được nhắc đến dưới đây chỉ là các giá trị khai báo trong dữ liệu mẫu đã cố định.

## 1. Điều cần chứng minh khác với điều có thể quan sát

Một dòng tài liệu có nhãn `APPROVED` chưa trả lời được tất cả câu hỏi của người đối chiếu. Trong bài đọc này, cần tách bốn lớp:

| Lớp | Câu hỏi khi đọc | Kết luận tối đa trong bài |
|---|---|---|
| Tuyên bố | Bản ghi nói điều gì? | Có một tuyên bố được ghi trong gói |
| Liên kết | Tuyên bố trỏ đến chủ thể, đối tượng, phạm vi và phiên bản nào? | Có hoặc thiếu đường tham chiếu tương ứng |
| Đối chứng | Các tham chiếu có khớp với danh mục và ảnh chụp khai báo đi kèm không? | Nhất quán, thiếu hoặc mâu thuẫn trong gói |
| Giới hạn | Những dữ kiện nào không có trong gói? | Không kết luận vượt ra ngoài dữ kiện đã niêm phong |

Ví dụ, một bản ghi có thể nêu `actor = X-A` và `snapshot = S-A`. Người đọc thấy được hai nhãn này, nhưng chưa biết `S-A` có chứa đúng dòng khai báo cho `X-A` hay không. Nếu không có dòng đó trong gói, kết luận thích hợp là “thiếu đối chứng cho liên kết chủ thể”, không phải “người đó chắc chắn không có quyền”.

Ngược lại, ngay cả khi mọi dòng trong bài tập khớp nhau, kết luận vẫn chỉ là “tuyên bố có đường đối chứng nhất quán trong gói”. Bài tập không xác thực danh tính ngoài đời, không xác nhận thẩm quyền thực tế và không chứng minh rằng một dịch vụ hay giao dịch đã diễn ra.

### 1.1. Không đánh đồng ba loại kết quả

- **Nhãn của bản ghi:** ví dụ `APPROVED` là một giá trị do gói cung cấp.
- **Kết quả đọc đối chứng:** ví dụ “khớp nhãn chủ thể và phiên bản” là nhận xét của người học.
- **Trạng thái ngoài hệ thống bài tập:** không được xác định trong bài này.

Vì vậy, không viết “đã hoàn tiền thành công” chỉ vì gặp nhãn `APPROVED` ở nhánh có tên tương ứng. Nhãn phê duyệt giả lập không phải bằng chứng thực thi, càng không phải bằng chứng về nghĩa vụ hoặc số dư của bất kỳ bên nào.

## 2. Giữ riêng các đối tượng trong ngữ cảnh cơ sở y tế

Phân tích vận hành cơ sở y tế dễ nhầm lẫn khi dùng một mã chung để nói về mọi thứ. Trong bài này, sự phân biệt chỉ phục vụ **đọc đúng loại tham chiếu**, không mở nội dung hồ sơ:

| Loại đối tượng về mặt khái niệm | Ý nghĩa vận hành | Điều không được suy ra từ việc cùng xuất hiện |
|---|---|---|
| Hồ sơ người bệnh | Định danh hồ sơ trong mô hình nghiệp vụ | Không thay cho lịch hẹn, lượt khám hay chỉ định |
| Lịch hẹn | Dự kiến một lần tiếp nhận theo lịch | Không chứng minh lượt khám đã hình thành |
| Lượt khám | Một lần tiếp nhận hoặc phục vụ trong mô hình | Không đồng nghĩa từng chỉ định đều có cùng trạng thái |
| Chỉ định dịch vụ | Một yêu cầu dịch vụ gắn với ngữ cảnh nghiệp vụ | Không phải bản kết quả của dịch vụ |
| Kết quả | Một hiện vật thông tin có thể có nhiều phiên bản | Không phải bằng chứng của phê duyệt ở đối tượng khác |

Trong gói mẫu, các loại này chỉ được thể hiện bằng nhãn `K-A`, `K-B`, `K-C`, `K-D`, `K-E`; phần giải thích loại nằm trong từ điển đề bài. Không có nội dung người bệnh đi kèm. Một tham chiếu `O-A@V1` luôn phải được đọc kèm loại đã khai báo, không được thay bằng đối tượng có mã gần giống.

Một lịch hẹn trùng, một nhóm hồ sơ có nhãn liên quan hoặc một kết quả có phiên bản mới chỉ là bối cảnh có thể làm nảy sinh nhu cầu đối chiếu. Chúng không tự mở rộng phạm vi của một bản ghi phê duyệt. Đặc biệt, việc thấy hai đối tượng “có liên quan” không cho phép người học coi bằng chứng của đối tượng thứ nhất là bằng chứng cho đối tượng thứ hai.

Trong bài này không có thao tác đặt lại lịch, gộp hồ sơ, thay đổi chỉ định hoặc điều chỉnh kết quả. Nếu metadata chỉ nhắc đến một trong các tình huống ấy, người học ghi đúng tham chiếu được cung cấp và dừng ở đó.

## 3. Các thành phần của một đường đối chứng

Một đường đối chứng là chuỗi tham chiếu có thể mô tả bằng lời. Nó không phải chuỗi lệnh hay cơ chế kiểm soát truy cập.

### 3.1. Danh mục gói

Danh mục gói, ký hiệu `M-A`, liệt kê các hiện vật mà đề bài xác nhận thuộc gói `P-A@V1`. Danh mục nêu rõ ranh giới: bài tập chỉ bao gồm những hiện vật nào, phiên bản nào và những trường nào có thể đối chiếu.

Cụm “đã niêm phong” là **giả định của bài tập về tập dữ liệu cố định**. Đây không phải hướng dẫn niêm phong dữ liệu, kiểm tra chữ ký, kiểm tra hệ thống bảo mật hoặc chứng nhận tính xác thực của một hồ sơ ngoài đời. Người học không tìm dữ liệu ngoài gói để lấp chỗ trống.

### 3.2. Bản ghi tuyên bố phê duyệt

Một bản ghi `D-A` chứa nhãn ngữ cảnh, chủ thể được ghi nhận, đối tượng có phiên bản, mã phạm vi và tham chiếu ảnh chụp khai báo. Những trường này cho biết bản ghi **nói gì**. Chúng chưa tự chứng minh sự thật ngoài tài liệu.

### 3.3. Ảnh chụp khai báo phạm vi

Ảnh chụp `S-A@V1` là một bảng tĩnh đi kèm đề bài. Nó nêu quan hệ giữa một nhãn chủ thể, một nhãn ngữ cảnh, một nhãn phạm vi và một khoảng thứ tự giả lập.

Đây không phải bảng quyền đang hoạt động. Người học không dựng vai trò, không phân quyền và không dùng bảng này để quyết định ai được làm gì trên hệ thống thật. Mục đích duy nhất là xem tuyên bố `D-A` có khớp với ảnh chụp mà chính nó viện dẫn hay không.

### 3.4. Bản ghi quan sát

Bản ghi `E-A` nói rằng trong thế giới của đề bài có một quan sát liên quan đến `D-A`. Phải phân biệt nhãn **chủ thể trong tuyên bố** với nhãn **nguồn ghi nhận quan sát**. Nếu cả hai đều xuất hiện, chúng không nhất thiết là một thực thể.

HL7 FHIR R4 mô tả AuditEvent là bản ghi sự kiện phục vụ nhật ký kiểm toán; tài nguyên có các thành phần như tác nhân, nguồn và thực thể liên quan. Bài này chỉ mượn sự phân biệt khái niệm đó, không dùng một cấu trúc FHIR hoàn chỉnh. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 3.5. Tham chiếu nguồn gốc và phiên bản

Bản ghi `L-A` mô tả quan hệ giữa các phiên bản hiện vật trong gói. Nó giúp trả lời “tuyên bố đang nhắc đến bản nào?”, không trả lời “bản mới hơn tự động thay thế mọi liên kết cũ hay không?”.

HL7 FHIR R4 Provenance mô tả bối cảnh hình thành hoặc sửa đổi tài nguyên và mối liên hệ với đích, bao gồm khả năng chỉ rõ phiên bản. Bài tập vận dụng ý tưởng gắn bằng chứng với phiên bản đích; các mã và bảng dưới đây đều do bài học tự đặt, không phải trường hoặc quy tắc bắt buộc của FHIR. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

## 4. Từ điển đọc metadata của bài tập

Bảng sau là quy ước riêng cho gói giả lập. Không được dùng như đặc tả triển khai phần mềm.

| Trường đọc | Ví dụ nhãn | Cách hiểu trong lớp học |
|---|---|---|
| `packet_ref` | `P-A@V1` | Gói dữ kiện cố định đang được đọc |
| `manifest_ref` | `M-A@V1` | Danh mục hiện vật của gói |
| `declaration_ref` | `D-A` | Mã một tuyên bố phê duyệt giả lập |
| `context_label` | `B-A` | Một trong ba nhãn ngữ cảnh của tiêu đề |
| `actor_label` | `X-A` | Nhãn mờ của chủ thể trong tuyên bố |
| `object_ref` | `O-A@V1` | Nhãn đối tượng và phiên bản đích |
| `scope_label` | `Q-A` | Mã phạm vi được ghi trong đề bài |
| `snapshot_ref` | `S-A@V1` | Ảnh chụp khai báo được viện dẫn |
| `declared_order` | `T-20` | Thứ tự giả lập của tuyên bố |
| `observed_order` | `T-21` | Thứ tự giả lập lúc quan sát được ghi nhận |
| `declared_label` | `APPROVED` | Nội dung nhãn, không phải kết luận của người học |
| `evidence_ref` | `E-A` | Hiện vật quan sát đi kèm |
| `lineage_ref` | `L-A` | Hiện vật mô tả liên hệ phiên bản, nếu được liệt kê |

### 4.1. Quy ước thứ tự, không phải thời gian thực

`T-10`, `T-20`, `T-21` là các vị trí trên cùng một trục giả lập do đề bài định nghĩa. Số nhỏ hơn đứng trước số lớn hơn. Chúng không phải giờ khám, thời điểm giao dịch hoặc thời hạn có giá trị ngoài bài tập.

Khoảng `[T-10, T-30)` có nghĩa là gồm `T-10` và không gồm `T-30`, chỉ theo quy ước đọc đề. Để đối chiếu một tuyên bố, dùng `declared_order` của nó với khoảng mà ảnh chụp khai báo nêu ra. `observed_order` dùng để mô tả lúc quan sát được ghi trong mô hình, không được tự thay cho thứ tự của tuyên bố.

Nếu một gói khác không nêu được các mốc có chung trục hay không, người học phải ghi “không đủ dữ kiện để so thứ tự”. Không quy đổi mốc và không suy ra đồng hồ hệ thống từ các nhãn này.

### 4.2. Quy ước phạm vi khớp chính xác

Trong đề bài này, `Q-A` chỉ khớp `Q-A`. Không có thứ bậc, không có quan hệ bao trùm ngầm và không có ủy quyền suy đoán giữa các mã phạm vi. `B-A`, `B-B`, `B-C` cũng là ba nhãn độc lập.

Quy ước ấy làm cho bài đọc có lời giải rõ ràng. Nó không phải đề xuất mô hình quyền cho cơ sở y tế. Nếu dữ liệu không nêu quan hệ giữa hai nhãn, kết luận là chưa có căn cứ nối chúng.

## 5. Gói mẫu P-A: đọc ba nhánh độc lập

### 5.1. Giả định được niêm phong cùng đề

Gói `P-A@V1` chỉ gồm metadata mô tả ở các bảng trong mục 5. Danh mục `M-A@V1` xác nhận các bản ghi được nêu dưới đây thuộc gói. Các bảng cùng dùng từ điển và trục thứ tự tại mục 4.

Ba nhãn ngữ cảnh được gắn tên để người học liên hệ với tiêu đề:

| Nhãn | Tên ngữ cảnh của tuyên bố trong gói |
|---|---|
| `B-A` | Hủy dịch vụ |
| `B-B` | Giảm phí |
| `B-C` | Hoàn tiền |

Ba nhánh này độc lập. Không có quan hệ “xong nhánh trước thì làm nhánh sau”, không có kết quả thực thi đi kèm và không có thông tin về khoản thu, chi, nghĩa vụ hay bên phải chịu. Không cộng gộp hoặc suy ra tác động tài chính từ ba nhãn.

Danh mục đối tượng chỉ có:

| Tham chiếu | Nhãn loại | Ghi chú của đề |
|---|---|---|
| `O-A@V1` | `K-D` | Đối tượng trừu tượng loại chỉ định dịch vụ |
| `O-B@V1` | `K-D` | Đối tượng trừu tượng khác, cùng loại |
| `O-C@V1` | `K-D` | Đối tượng trừu tượng thứ ba, cùng loại |

Không có dữ liệu người bệnh gắn vào ba nhãn. Việc cùng thuộc `K-D` không biến ba đối tượng thành một và không tạo quan hệ kế thừa bằng chứng.

### 5.2. Ảnh chụp khai báo S-A@V1

| Dòng | Chủ thể | Ngữ cảnh | Phạm vi | Khoảng thứ tự được khai báo |
|---|---|---|---|---|
| `S-A-R1` | `X-A` | `B-A` | `Q-A` | `[T-10, T-30)` |
| `S-A-R2` | `X-B` | `B-B` | `Q-B` | `[T-10, T-30)` |
| `S-A-R3` | `X-C` | `B-C` | `Q-C` | `[T-10, T-30)` |

Bảng không chứa tên người, chức danh hoặc cấu trúc vai trò. Mỗi dòng chỉ là một khai báo để đối chiếu. Không có dòng nào nói rằng `X-A` được suy rộng sang `B-B` hoặc `B-C`.

### 5.3. Các tuyên bố trong danh mục

Tất cả các dòng dưới đây có `packet_ref = P-A@V1`, `snapshot_ref = S-A@V1` và `declared_label = APPROVED`.

| Tuyên bố | Ngữ cảnh | Chủ thể | Đối tượng | Phạm vi | `declared_order` | Quan sát viện dẫn |
|---|---|---|---|---|---|---|
| `D-A` | `B-A` | `X-A` | `O-A@V1` | `Q-A` | `T-20` | `E-A` |
| `D-B` | `B-B` | `X-B` | `O-B@V1` | `Q-B` | `T-22` | `E-B` |
| `D-C` | `B-C` | `X-C` | `O-C@V1` | `Q-C` | `T-24` | `E-C` |

Danh mục có đủ `D-A`, `D-B`, `D-C` và các đối tượng đích đúng phiên bản. Như vậy, các tham chiếu có thể được đọc trong gói mà không cần tìm thêm tài liệu.

### 5.4. Các bản ghi quan sát

| Quan sát | Tuyên bố được nhắc | Chủ thể được nhắc | Đối tượng được nhắc | Nguồn nhãn mờ | `observed_order` |
|---|---|---|---|---|---|
| `E-A` | `D-A` | `X-A` | `O-A@V1` | `Z-A` | `T-21` |
| `E-B` | `D-B` | `X-B` | `O-B@V1` | `Z-A` | `T-23` |
| `E-C` | `D-C` | `X-C` | `O-C@V1` | `Z-A` | `T-25` |

`Z-A` chỉ là nhãn nguồn của bản ghi quan sát. Không được thay `actor_label` bằng `Z-A`. Các quan sát này cũng không chứa tuyên bố rằng dịch vụ đã đổi trạng thái hoặc giao dịch đã thực hiện.

### 5.5. Minh họa một đường đọc

```mermaid
flowchart LR
    M["M-A@V1: danh mục gói"] --> D["D-A: tuyên bố giả lập"]
    D --> S["S-A@V1 / dòng S-A-R1"]
    D --> O["O-A@V1: đích được ghi"]
    D --> E["E-A: quan sát trong gói"]
    S --> X["X-A · B-A · Q-A · khoảng T"]
    E --> R["Đối chiếu tham chiếu và nêu giới hạn"]
    O --> R
    X --> R
```

Sơ đồ biểu diễn đường tham chiếu để đọc, không biểu diễn luồng thực thi. Không có nút hủy, giảm, hoàn, ghi sổ hoặc thay đổi quyền.

### 5.6. Diễn giải kết quả của gói mẫu

Với `D-A`, danh mục có tuyên bố và `O-A@V1`. Tuyên bố viện dẫn `S-A@V1`; dòng `S-A-R1` khớp bộ nhãn `X-A / B-A / Q-A`. `T-20` nằm trong khoảng đã khai báo. `E-A` nhắc đúng `D-A`, `X-A`, `O-A@V1` và có thứ tự quan sát sau thứ tự tuyên bố theo trục của đề.

Vì vậy, có thể ghi:

> Trong P-A@V1, các tham chiếu của D-A nhất quán với S-A-R1 và E-A đối với O-A@V1. Nhận xét chỉ áp dụng cho đường đối chứng metadata đã cho; không xác nhận quyền ngoài đời hoặc kết quả thực thi.

`D-B` khớp `S-A-R2` và `E-B`; `D-C` khớp `S-A-R3` và `E-C` theo cùng quy ước. Mỗi nhận xét giữ riêng ngữ cảnh, chủ thể, đối tượng, phạm vi và thứ tự của nhánh đó. Không lấy sự nhất quán của `D-A` để bù cho dữ kiện thiếu ở nhánh khác.

Đây là một bài đọc hoàn chỉnh: đầu vào được cố định, đường tham chiếu có thể mô tả lại, kết luận bám đúng dữ kiện, và những điều không được chứng minh được nói rõ. Không có hành động tiếp nối lên một hệ thống nghiệp vụ.

## 6. Các kiểu đứt đường đối chứng thường gặp

Các ví dụ dưới đây là **gói giả lập riêng biệt**, không phải thay đổi cần áp dụng vào `P-A@V1`. Mỗi gói chỉ có sai khác được nêu, còn những dữ kiện tham chiếu khác giống bản mô tả mẫu. Người học chỉ viết nhận xét, không sửa hiện vật.

| Gói | Dữ kiện được đề cho | Phân loại đọc | Cách diễn đạt có căn cứ |
|---|---|---|---|
| `P-B` | `D-A` viện dẫn `S-B@V1`, nhưng danh mục không liệt kê hiện vật đó | Thiếu | Không có đối chứng ảnh chụp được viện dẫn trong gói |
| `P-C` | Dòng được viện dẫn ghi `Q-C`, còn `D-A` ghi `Q-A`; đề không cho quan hệ bao trùm | Mâu thuẫn | Mã phạm vi của tuyên bố không khớp dòng đối chứng |
| `P-D` | `E-A` nhắc `O-A@V2`, trong khi `D-A` chỉ nhắc `O-A@V1` | Mâu thuẫn | Bản quan sát và tuyên bố không cùng phiên bản đích |
| `P-E` | `D-A` có `declared_order = T-30`, ảnh chụp vẫn nêu `[T-10, T-30)` | Không khớp khoảng của đề | Mốc tuyên bố nằm ngoài khoảng đã khai báo vì cận cuối không được bao gồm |
| `P-F` | `E-A` có nhãn nguồn `Z-A`, trường chủ thể được nhắc để trống | Thiếu | Có nhãn nguồn, nhưng thiếu dữ kiện để đối chiếu chủ thể của quan sát |
| `P-G` | Hai hiện vật cùng được gọi `E-A` nhưng nhắc hai đối tượng khác nhau; danh mục không phân biệt phiên bản | Mâu thuẫn | Tham chiếu quan sát không đơn nghĩa trong gói |
| `P-H` | `D-A` và `E-A` dùng hai trục thứ tự khác nhau, đề không nêu cách liên hệ | Không đủ dữ kiện | Không thể kết luận quan sát đứng trước hay sau tuyên bố |

### 6.1. Thiếu không đồng nghĩa với bị từ chối

Ở `P-B`, người học không được viết “chủ thể không có quyền” chỉ vì không thấy ảnh chụp. Từ dữ liệu bài tập, chỉ biết thiếu hiện vật được viện dẫn. Nguyên nhân ngoài gói không được xác định.

Tương tự, không có `E-C` trong một gói không tự chứng minh rằng không từng có quan sát. Một gói giả lập là ranh giới của bài đọc, không phải toàn bộ lịch sử của một tổ chức.

### 6.2. Mâu thuẫn không tự chỉ ra dòng nào sai

Ở `P-D`, hai phiên bản khác nhau tạo ra mâu thuẫn giữa tuyên bố và quan sát. Người học có thể chỉ ra chính xác hai trường không khớp, nhưng không được tự chọn `V2` vì “mới hơn”, cũng không tự sửa `E-A` thành `V1` cho đẹp bảng.

Ở `P-G`, nhãn trùng không đủ để hợp nhất hai hiện vật. Nhận xét phải giữ nguyên sự không đơn nghĩa của dữ liệu đầu vào.

### 6.3. Có đủ trường không đồng nghĩa với đủ đối chứng

Một gói có thể điền đầy mọi cột mà vẫn thiếu đường nối đúng. Ví dụ, `snapshot_ref` có giá trị nhưng không trỏ đến ảnh chụp trong danh mục. Đó là tham chiếu có chữ, chưa phải tham chiếu có thể đối chiếu.

Trong bài đọc, chất lượng không nằm ở số cột có dữ liệu mà ở khả năng giải thích mối liên hệ cụ thể giữa các hiện vật đúng phiên bản.

## 7. Phiên bản và nguồn gốc: không đổi đích bằng suy luận

Xét gói riêng `P-I@V1`. Danh mục có hai hiện vật `O-D@V1`, `O-D@V2` và một dòng nguồn gốc `L-D` nói rằng `O-D@V2` là phiên bản tiếp nối của `O-D@V1`. Tuyên bố `D-D` viện dẫn rõ `O-D@V1`; quan sát `E-D` cũng viện dẫn `D-D` và `O-D@V1`.

Những dữ kiện này cho phép nói:

- Có hai phiên bản của cùng nhãn đối tượng trong gói.
- Có dòng nguồn gốc mô tả mối liên hệ giữa chúng.
- Đường đối chứng của `D-D` đang gắn với `V1`.

Chúng **không** cho phép nói:

- Tuyên bố `D-D` tự động chuyển sang `V2`.
- `V1` phải bị bỏ khỏi lịch sử.
- `V2` đã nhận được cùng tuyên bố chỉ vì là phiên bản tiếp nối.
- Một quyền, nghĩa vụ hoặc tác động thực tế nào đã thay đổi.

Phân biệt này hữu ích khi đọc tài liệu về kết quả có lưu vết hoặc hồ sơ có nhiều bản. Tuy nhiên, bài này không mở nội dung kết quả và không hướng dẫn sửa kết quả. Tất cả những gì được đọc là các nhãn phiên bản trong gói.

Một nhận xét đầy đủ phải nêu **đích mà bằng chứng thực sự tham chiếu**, không chỉ nêu tên đối tượng chung. Viết “đối chiếu cho O-D” là chưa đủ chính xác khi gói có nhiều phiên bản. Viết “đối chiếu metadata cho O-D@V1” phản ánh đúng phạm vi quan sát.

## 8. Tách trách nhiệm giải thích khỏi suy đoán trách nhiệm thực tế

Trong ngữ cảnh vận hành y tế, từ “trách nhiệm” có thể được dùng với nhiều nghĩa. Bài này chỉ sử dụng nghĩa **trách nhiệm giải thích một kết luận đọc tài liệu**: người học phải chỉ ra dòng nào làm căn cứ cho câu mình viết.

Bài không xác định bên nào phải chịu viện phí, bên nào có nghĩa vụ hoàn trả, hoặc một thẩm quyền thực tế có hợp lệ hay không. Các câu hỏi ấy không thể được trả lời bằng ba nhãn ngữ cảnh và một tập metadata giả lập. Đặc biệt, việc hai bản ghi cùng xuất hiện không phân bổ trách nhiệm tài chính giữa các bên.

Tương tự, về truy cập, người học chỉ đọc phần metadata đã có trong đề. Không suy ra quyền xem nội dung hồ sơ từ quyền được nhắc trong một tuyên bố. Không vì gói có mã đối tượng mà tìm đến hồ sơ thật. “Được nhắc trong tài liệu” và “được phép truy cập hệ thống” là hai vấn đề khác nhau; bài này không giải quyết vấn đề thứ hai.

### 8.1. Ghi nhận giới hạn ở ngay cạnh kết luận

Một kết luận tốt luôn giữ điều kiện đi kèm:

| Câu viết dễ vượt phạm vi | Câu viết phù hợp với dữ kiện mẫu |
|---|---|
| `X-A` có quyền phê duyệt mọi trường hợp cùng loại | Dòng `S-A-R1` khớp bộ nhãn của `D-A` trong gói đã cho |
| Nhánh `B-C` đã thực hiện xong | `D-C` mang nhãn `APPROVED`; gói không có bằng chứng thực thi |
| `Z-A` là người phê duyệt | `Z-A` là nhãn nguồn ở `E-A`; chủ thể trong tuyên bố là `X-A` |
| Phiên bản mới nhất đã được bao phủ | Tuyên bố đang tham chiếu phiên bản được ghi cụ thể |
| Không có tài liệu nghĩa là không có quyền | Gói thiếu hiện vật cần để đối chiếu tuyên bố |
| Các bên đã chịu đúng phần của mình | Gói không chứa dữ liệu để nhận xét về nghĩa vụ hay thanh toán |

Không dùng lời cảnh báo để che một khẳng định vượt dữ kiện. Nếu không có bằng chứng thực thi, câu chính phải nói rõ điều đó, thay vì khẳng định thực thi rồi thêm chú thích nhỏ phía sau.

## 9. Sản phẩm mẫu: phiếu nhận xét chỉ đọc

Đầu vào của ví dụ hoàn chỉnh là gói `P-A@V1` do giảng viên cung cấp tại mục 5, với từ điển tại mục 4. Người học lần từ `M-A@V1` qua `D-A`, `S-A@V1 / S-A-R1`, `O-A@V1` và `E-A`, rồi tạo phiếu dưới đây. Đó là toàn bộ đường từ dữ kiện đầu vào đến sản phẩm đầu ra; không có bước thực thi hoặc xác minh ngoài gói.

Phiếu dưới đây là mẫu trình bày kết quả học tập, không phải biểu mẫu phê duyệt và không gửi đến tổ chức hay dịch vụ nào.

```text
PHIEU DOC METADATA GIA LAP
Goi va phien ban: P-A@V1
Tuyen bo duoc doc: D-A
Dich duoc ghi: O-A@V1
Duong doi chieu: M-A@V1 -> D-A -> S-A@V1 / S-A-R1
Quan sat lien quan: E-A

Dieu quan sat duoc:
- Bo nhan X-A / B-A / Q-A khop dong S-A-R1.
- T-20 nam trong khoang [T-10, T-30) cua de bai.
- E-A nhac D-A va O-A@V1; nguon la Z-A.

Nhan xet trong goi:
- Duong tham chieu nhat quan theo cac truong duoc cung cap.

Gioi han:
- Khong xac thuc danh tinh hoac tham quyen ngoai doi.
- Khong chung minh thuc thi, giao dich, nghia vu hay thay doi quyen.
- Khong suy rong sang doi tuong, phien ban hoac nhanh khac.
```

Khi gặp gói thiếu hoặc mâu thuẫn, giữ cấu trúc phiếu nhưng thay nhận xét bằng mô tả cụ thể. Ví dụ: “D-A viện dẫn S-B@V1; M-B@V1 không liệt kê hiện vật đó”. Không điền hộ dữ kiện thiếu, không chọn một dòng để thay thế và không viết đề xuất thao tác nghiệp vụ.

Phiếu nên đủ ngắn để một người khác có thể đọc lại cùng gói và hiểu vì sao có nhận xét đó. Nêu đúng tham chiếu quan trọng hơn dùng các từ mạnh như “chắc chắn”, “hợp lệ toàn bộ” hoặc “đã hoàn tất”.

### 9.1. Ba lựa chọn thiết kế của phiếu

| Lựa chọn | Vì sao chọn | Dấu hiệu kiểm chứng trên sản phẩm |
|---|---|---|
| Ghi cả mã gói và phiên bản đích | Một tên đối tượng chung không phân biệt các bản đang được đọc | Phiếu nêu `P-A@V1` và `O-A@V1`, không chỉ `P-A` hoặc `O-A` |
| Tách đường tham chiếu khỏi điều quan sát được | Người đọc sau cần biết căn cứ nằm ở đâu, không chỉ thấy kết luận | Có dòng `S-A-R1`, quan sát `E-A` và bộ nhãn khớp cụ thể |
| Đặt giới hạn ngay trong cùng phiếu | Nhất quán metadata dễ bị đọc thành xác nhận quyền hoặc hành động thực tế | Phiếu nêu rõ không chứng minh thực thi và không suy rộng sang nhánh khác |

### 9.2. Tiêu chí nghiệm thu sản phẩm và nhánh biên

Các tiêu chí sau đánh giá **bài làm đọc tài liệu**, không ra quyết định phê duyệt:

| Mã | Cho trước (Given) | Khi đọc (When) | Kết quả cần có trên phiếu (Then) |
|---|---|---|---|
| `AC-A` | Các hiện vật của `P-A@V1` tại mục 5 | Lần đường của `D-A` | Nêu `S-A-R1`, `E-A`, đích `O-A@V1` và nhận xét nhất quán trong gói |
| `AC-B` | `T-20` và khoảng `[T-10, T-30)` trên cùng trục | Đối chiếu mốc tuyên bố | Nêu mốc nằm trong khoảng; không thay bằng `observed_order = T-21` |
| `AC-C` | `D-A`, `D-B`, `D-C` độc lập | Tổng hợp bài đọc | Mỗi nhánh có căn cứ riêng, không lấy nhận xét của `D-A` thay cho hai nhánh kia |
| `AC-D` | Gói riêng `P-E` ở mục 6, với mốc tuyên bố `T-30` | Đọc cận cuối khoảng | Ghi không khớp khoảng vì cận cuối bị loại trừ; không ghi thành quyết định từ chối thực tế |

**Nhánh ngoại lệ:** Nếu giảng viên giao `P-B` thay cho `P-A@V1`, ảnh chụp `S-B@V1` được viện dẫn lại không có trong danh mục. Phiếu phải thay câu “đường tham chiếu nhất quán” bằng “thiếu ảnh chụp được viện dẫn trong gói”, giữ nguyên mô tả phần còn đọc được và nêu rằng chưa có căn cứ kết luận về liên kết đó. Không tìm ảnh chụp bên ngoài hoặc sửa bản ghi đầu vào để đạt tiêu chí.

## Lỗi thường gặp và cách sửa

“Cách sửa” ở đây chỉ là sửa **nhận xét của người học**. Các hiện vật do giảng viên cung cấp luôn được giữ nguyên.

| Biểu hiện / cách viết sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên bài làm |
|---|---|---|
| Viết “đã thực hiện” khi chỉ thấy `APPROVED` | Đánh đồng tuyên bố với quan sát thực thi, khiến câu kết vượt dữ kiện | Viết “bản ghi mang nhãn `APPROVED`; gói không chứng minh thực thi” |
| Dùng `Z-A` làm chủ thể của `D-A` | Nhầm nguồn của quan sát với chủ thể được nhắc, làm sai đường đối chiếu | Ghi riêng `X-A` là chủ thể được nêu và `Z-A` là nguồn của `E-A` |
| Bỏ `@V1` rồi đối chiếu bằng tên chung `O-A` | Mất định danh phiên bản, che khuất bất đồng giữa hai đích | Chép nguyên đích của từng bản ghi; nêu rõ `O-A@V1` khác `O-A@V2` |
| Viết “không có quyền” khi thiếu ảnh chụp | Suy từ ranh giới gói sang thực tế ngoài gói | Chỉ ghi “thiếu ảnh chụp được viện dẫn nên chưa đối chiếu được liên kết này” |
| Dùng `observed_order` để thay `declared_order` | Đối chiếu nhầm loại mốc, có thể đổi kết quả đọc khoảng | Nêu hai mốc riêng; dùng mốc tuyên bố cho khoảng được khai báo tại mục 4 |
| Cho rằng cùng loại `K-D` hoặc có dòng nguồn gốc là kế thừa bằng chứng | Nhầm liên hệ khái niệm với liên kết được nêu, bỏ qua từng đối tượng và phiên bản | Nêu đúng đường của từng tuyên bố; ghi “không có căn cứ suy rộng” khi thiếu liên kết |

## Bài thực hành

Bốn gói dưới đây độc lập và chỉ gồm dữ kiện giảng viên đã cho. Mọi mã là nhãn mờ, mọi mốc là thứ tự giả lập; không có tên thật, tiền tệ hoặc giao dịch. Áp dụng quy ước khớp chính xác và cận khoảng tại mục 4. Chỉ viết phiếu hoặc bảng nhận xét, không sửa dữ kiện và không thao tác hệ thống.

### Bài 1. Lần một đường đối chứng đầy đủ

**Đầu vào:** `P-J@V1` có danh mục `M-J@V1` liệt kê `D-J`, `O-J@V1` loại `K-D`, `S-J@V1` và `E-J`. Tuyên bố `D-J` mang nhãn `APPROVED`, ghi `X-J / B-A / Q-J`, đích `O-J@V1`, ảnh chụp `S-J@V1`, quan sát `E-J`, mốc tuyên bố `T-18`. Ảnh chụp có đúng một dòng `S-J-R1`: `X-J / B-A / Q-J / [T-10, T-30)`. `E-J` nhắc `D-J`, `X-J`, `O-J@V1`, nguồn `Z-J`, mốc quan sát `T-19`. Hai mốc nằm trên cùng trục.

**Đầu ra:** Viết phiếu có sáu phần: gói, tuyên bố và đích, đường tham chiếu, điều quan sát được, nhận xét trong gói, giới hạn. Phải chỉ ra chủ thể khác nguồn ở đâu.

### Bài 2. Đọc cận khoảng mà không thay mốc

**Đầu vào:** Danh mục `M-K@V1` của `P-K@V1` liệt kê tất cả hiện vật trong bảng sau và `S-K@V1`. Ảnh chụp có dòng `S-K-R1`: `X-K / B-B / Q-K / [T-10, T-30)`. Cả hai tuyên bố mang nhãn `APPROVED`, dùng bộ nhãn trên và viện dẫn đúng ảnh chụp đó. Mọi mốc cùng trục; hai đối tượng đều thuộc loại `K-D`.

| Tuyên bố | Đích của tuyên bố | Mốc tuyên bố | Quan sát được viện dẫn | Nội dung quan sát | Mốc quan sát |
|---|---|---|---|---|---|
| `D-K1` | `O-K1@V1` | `T-30` | `E-K1` | Nhắc `D-K1`, `X-K`, `O-K1@V1`; nguồn `Z-K` | `T-31` |
| `D-K2` | `O-K2@V1` | `T-29` | `E-K2` | Nhắc `D-K2`, `X-K`, `O-K2@V1`; nguồn `Z-K` | `T-32` |

**Đầu ra:** Lập bảng hai dòng nêu kết quả đọc khoảng, căn cứ về cận và mốc đã dùng; viết thêm một câu giải thích vì sao mốc quan sát không thay kết luận. Không đưa ra quyết định phê duyệt hoặc từ chối.

### Bài 3. Tách hai phát hiện trong một gói thiếu và mâu thuẫn

**Đầu vào:** `M-L@V1` của `P-L@V1` chỉ liệt kê `D-L`, `O-L@V1`, `O-L@V2`, `E-L`; hai đối tượng cùng loại `K-D`. `D-L` ghi `APPROVED`, `X-L / B-C / Q-L`, đích `O-L@V1`, viện dẫn `S-L@V1`, `E-L`, mốc tuyên bố `T-20`. Không có ảnh chụp nào trong gói. `E-L` nhắc `D-L`, `X-L`, nhưng đích là `O-L@V2`, nguồn `Z-L`, mốc quan sát `T-21` trên cùng trục với tuyên bố. Không có dữ kiện nguồn gốc giữa hai phiên bản.

**Đầu ra:** Lập hai dòng phát hiện, mỗi dòng gồm tham chiếu, loại vấn đề, căn cứ và điều chưa thể kết luận. Kết thúc bằng một câu giới hạn; không chọn một phiên bản thay cho bản còn lại.

### Bài 4. Tổng hợp phiên bản và tiêu chí đọc phiếu

**Đầu vào:** `P-N@V1` có danh mục `M-N@V1` liệt kê `D-N1`, `D-N2`, `O-N@V1`, `O-N@V2`, `S-N@V1`, `E-N1`, `E-N2`, `L-N`. Hai phiên bản đối tượng mang loại `K-E`, không chứa nội dung kết quả. `L-N` chỉ mô tả `V2` là bản tiếp nối `V1`. Ảnh chụp có một dòng `S-N-R1`: `X-N / B-A / Q-N / [T-10, T-30)`. Cả hai tuyên bố mang nhãn `APPROVED`, ghi `X-N / B-A / Q-N` và viện dẫn `S-N@V1`. Các mốc cùng trục.

| Tuyên bố | Đích | Mốc tuyên bố | Quan sát viện dẫn | Quan sát nhắc đến | Nguồn | Mốc quan sát |
|---|---|---|---|---|---|---|
| `D-N1` | `O-N@V1` | `T-20` | `E-N1` | `D-N1`, `X-N`, `O-N@V1` | `Z-N` | `T-21` |
| `D-N2` | `O-N@V2` | `T-22` | `E-N2` | `D-N2`, `X-N`, `O-N@V1` | `Z-N` | `T-23` |

**Đầu ra:** Viết bảng kết luận riêng cho hai tuyên bố, một câu về giới hạn của `L-N`, và ba tiêu chí Given–When–Then để giảng viên kiểm tra phiếu: định danh phiên bản, phát hiện đích không khớp, không suy rộng bằng chứng. Các tiêu chí chỉ đánh giá văn bản bài làm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Gói: `P-J@V1`; tuyên bố và đích: `D-J → O-J@V1`. Đường: `M-J@V1 → D-J → S-J@V1 / S-J-R1`, cùng quan sát `E-J`. Quan sát được: bộ nhãn `X-J / B-A / Q-J` khớp; `T-18` nằm trong `[T-10, T-30)`; `E-J` nhắc đúng tuyên bố, chủ thể và phiên bản đích, ở mốc `T-19` sau `T-18`. `X-J` là chủ thể được nhắc, còn `Z-J` là nguồn, vì hai nhãn nằm ở hai trường khác nhau. Nhận xét: đường tham chiếu nhất quán trong gói. Giới hạn: không xác thực thẩm quyền, quyền truy cập hoặc kết quả thực thi ngoài bài.

**Bài 2.**

| Tuyên bố | Kết quả đọc khoảng | Căn cứ |
|---|---|---|
| `D-K1` | Không khớp khoảng đã khai báo | Dùng `declared_order = T-30`; cận cuối của `[T-10, T-30)` không được bao gồm |
| `D-K2` | Khớp khoảng đã khai báo | Dùng `declared_order = T-29`; mốc sau hoặc bằng `T-10` và trước `T-30` |

`T-31` và `T-32` mô tả quan sát, không phải mốc tuyên bố để đọc khoảng. Các quan sát vẫn nhắc đúng đích của từng tuyên bố, nhưng không làm `T-30` trở thành mốc nằm trong khoảng; kết quả trên không phải quyết định nghiệp vụ.

**Bài 3.**

| Tham chiếu | Loại vấn đề | Căn cứ | Chưa thể kết luận |
|---|---|---|---|
| `D-L → S-L@V1` | Thiếu | Danh mục không liệt kê ảnh chụp nào | Chưa đối chiếu được bộ nhãn và khoảng; không suy ra có hay không có thẩm quyền thực tế |
| `D-L ↔ E-L` về đích | Mâu thuẫn | Tuyên bố nhắc `O-L@V1`, quan sát nhắc `O-L@V2` | Không biết dòng nào sai hoặc phiên bản nào cần thay đổi |

Hai phát hiện cùng tồn tại nên phải báo riêng, không lấy việc thiếu ảnh chụp để bỏ qua bất đồng phiên bản. Kết luận chỉ mô tả dữ kiện trong `P-L@V1`, không chứng minh hành vi thực tế hoặc lý do thiếu dữ liệu.

**Bài 4.**

| Tuyên bố | Nhận xét trong gói và căn cứ |
|---|---|
| `D-N1` | Nhất quán theo các trường đã cho: bộ nhãn khớp `S-N-R1`, `T-20` trong khoảng, `E-N1` nhắc `D-N1 / X-N / O-N@V1` |
| `D-N2` | Bộ nhãn khớp `S-N-R1` và `T-22` trong khoảng, nhưng đích của `E-N2` là `O-N@V1`, khác đích `O-N@V2` của tuyên bố; đường này có mâu thuẫn phiên bản |

`L-N` mô tả quan hệ tiếp nối, không chuyển bằng chứng của `V1` sang `V2`, vì không có tuyên bố nào trong đề quy định sự chuyển đó.

- Given có hai phiên bản trong gói, When đọc từng dòng phiếu, Then dòng về `D-N1` nêu `O-N@V1` và dòng về `D-N2` nêu đích tuyên bố `O-N@V2`, không dùng tên chung thay thế.
- Given `D-N2` và `E-N2` nhắc hai phiên bản khác nhau, When đọc phát hiện mâu thuẫn, Then phiếu nêu chính xác hai đích và không tự chọn một bản đúng.
- Given chỉ có liên hệ tiếp nối `L-N`, When đọc kết luận tổng hợp, Then phiếu giữ riêng hai nhận xét và nêu không suy rộng đối chứng từ `D-N1` sang `D-N2`.

Ba tiêu chí này kiểm tra tính đầy đủ của phiếu, không xác nhận nội dung kết quả hoặc thẩm quyền ngoài đời.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `APPROVED` và “đường tham chiếu nhất quán” là hai loại thông tin khác nhau?
2. Một nguồn quan sát có cùng nhãn với chủ thể có làm hai vai trò đó đồng nghĩa không?
3. Nếu mọi cột đều có chữ nhưng ảnh chụp được viện dẫn không có trong danh mục, còn thiếu điều gì?
4. Vì sao hai đối tượng cùng loại `K-D` không thể dùng chung kết luận đối chứng một cách tự động?
5. Có thể so trước–sau khi hai mốc thuộc các trục không được đề liên hệ với nhau không?
6. Vì sao giới hạn phải nằm cạnh kết luận thay vì chỉ xuất hiện trong lời mở đầu bài học?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `APPROVED` là nội dung tuyên bố do đề cho; “nhất quán” là nhận xét của người học sau khi đối chiếu. Không loại nào tự chứng minh đã thực hiện nghiệp vụ.
2. Không. Vai trò do trường dữ liệu xác định: nguồn ghi nhận và chủ thể được nhắc trả lời hai câu hỏi khác nhau. Dù giá trị nhãn trùng, vẫn phải đọc riêng vai trò, không suy ra danh tính thực tế.
3. Thiếu hiện vật đích để lần tham chiếu và đối chiếu. Trường có giá trị không bảo đảm rằng gói chứa đối chứng tương ứng.
4. Nhãn loại chỉ phân nhóm khái niệm; đường đối chứng gắn với đối tượng và phiên bản cụ thể. Cùng loại không tạo quan hệ kế thừa giữa các tuyên bố.
5. Không thể kết luận thứ tự nếu không có quan hệ chung do đề cung cấp. Phải ghi không đủ dữ kiện, không tự quy đổi các mốc.
6. Người khác có thể chỉ đọc riêng phiếu hoặc một dòng kết luận. Giữ giới hạn ngay đó ngăn câu nhận xét nội bộ bị hiểu nhầm thành xác nhận thẩm quyền hoặc thực thi ngoài gói.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng mã gói và phiên bản trong mọi phiếu, không ghép dữ kiện từ các gói độc lập.
- [ ] Mỗi tuyên bố trong bài làm có đường tham chiếu đến đúng ảnh chụp và dòng được viện dẫn hoặc nêu rõ hiện vật thiếu.
- [ ] Chép đầy đủ mã đối tượng và phiên bản của cả tuyên bố lẫn quan sát.
- [ ] Đối chiếu riêng nhãn chủ thể, ngữ cảnh và phạm vi theo quy ước khớp chính xác của đề.
- [ ] Dùng `declared_order` khi đọc khoảng và chỉ so các mốc trên trục được đề xác nhận.
- [ ] Có nhận xét rõ về cận cuối không bao gồm khi xét mốc bằng cận cuối.
- [ ] Tách nguồn của quan sát khỏi chủ thể được nhắc trong phần trình bày căn cứ.
- [ ] Ghi thiếu, mâu thuẫn và không đủ dữ kiện đúng với từng phát hiện, không tự điền hoặc sửa hiện vật.
- [ ] Không chuyển đối chứng từ một nhánh hoặc một phiên bản sang nhánh hay phiên bản khác bằng suy luận.
- [ ] Đặt giới hạn kết luận trên cùng phiếu; không xác nhận thực thi, quyền truy cập hay thẩm quyền thực tế.
- [ ] Chỉ dùng metadata giả lập do giảng viên cung cấp; bài làm không chứa dữ liệu cá nhân, tiền tệ, chỉ dẫn giao dịch hoặc cấu hình hệ thống.

## 10. Kết luận

Truy vết trong bài học này là khả năng **giải thích một tuyên bố bằng đường tham chiếu rõ ràng và giới hạn kết luận đúng với gói bằng chứng**. Người đọc phân biệt tuyên bố với quan sát, chủ thể với nguồn ghi, đối tượng với phiên bản, và sự nhất quán nội bộ với sự thật ngoài đời.

Ba nhãn hủy dịch vụ, giảm phí và hoàn tiền không kế thừa bằng chứng của nhau. Quan hệ giữa hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả cũng không tự tạo ra sự bao phủ phê duyệt. Bản ghi nào nhắc đối tượng nào, phiên bản nào và ảnh chụp nào thì nhận xét phải bám đúng những tham chiếu ấy.

Kết quả cuối cùng là một phiếu nhận xét chỉ đọc trên dữ liệu giả lập. Không có trạng thái dịch vụ, khoản phải chịu, giao dịch, quyền truy cập hoặc dữ liệu lâm sàng nào bị thay đổi.

## Tài liệu tham khảo

- [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): tham khảo cách phân biệt sự kiện, tác nhân, nguồn và thực thể liên quan trong nhật ký.
- [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tham khảo ý niệm nguồn gốc và liên hệ với phiên bản đích.

- [HL7 FHIR R4 — Resource References](https://hl7.org/fhir/R4/references.html): tra cứu ý nghĩa tham chiếu nguồn–đích và lý do không mặc định kế thừa ngữ cảnh qua các quan hệ. Bài chỉ mượn cách đọc tham chiếu, không hướng dẫn gọi API hay ánh xạ dữ liệu triển khai.

Ba trang trên được mở để đối chiếu khái niệm khi soạn bài. Mọi quy ước `P-*`, `D-*`, `S-*`, `E-*`, `O-*`, `Q-*`, `T-*` và các bảng dữ liệu trong bài là mô hình học tập tự đặt. Không diễn giải chúng thành yêu cầu tiêu chuẩn FHIR, hướng dẫn vận hành cơ sở y tế hoặc thiết kế triển khai hệ thống.
