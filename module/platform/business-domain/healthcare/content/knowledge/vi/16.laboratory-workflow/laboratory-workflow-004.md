# In lại nhãn mẫu và tránh phát sinh hai mẫu do in lặp

> **Trọng tâm bài học:** Tách định danh bản ghi khỏi hành động in, công việc, bản cấp và phiên bản để giải thích đúng số lượng sau in lại. **Nguyên tắc cốt lõi:** Gửi lặp phải tìm về công việc cũ; tái cấp có thẩm quyền có thể tạo công việc và bản cấp mới nhưng không tự sinh bản ghi nghiệp vụ, kết quả hoặc nghĩa vụ thu tiền.

## Mục tiêu học tập

- Phân biệt bản ghi được định danh với yêu cầu in, lần gửi, công việc in và bản giấy được quản lý.
- Xác định khi nào giữ nguyên mã nghiệp vụ và khi nào phải tham chiếu một quyết định tạo đối tượng khác có thẩm quyền.
- Theo dõi in lần đầu, tái cấp, gửi lại, sửa dữ liệu và thu hồi mà không xóa lịch sử.
- Lập bảng số bản ghi, công việc, lần gửi, bản giấy đã xác nhận và bản hiệu lực tại từng mốc.
- Kiểm chứng quyền, phiên bản và bằng chứng đầu ra trước khi chấp nhận tái cấp, đồng thời đối chiếu riêng nghĩa vụ với tiền đã thu/hoàn.

## 1. Phạm vi: một bản in mới không phải một đối tượng nghiệp vụ mới

Trong hệ thống vận hành y tế, người dùng có thể cần in lại một nhãn vì bản in mờ, thất lạc trong phạm vi quản lý hoặc chưa biết lệnh trước đã có đầu ra hay chưa. Nếu nút “in lại” đồng thời tạo một bản ghi mã mẫu mới, hệ thống sẽ biến một nhu cầu trình bày dữ liệu thành hai đối tượng nghiệp vụ. Các liên kết tới chỉ định, lượt, kết quả và viện phí có thể bị tách đôi dù yêu cầu ban đầu không đổi.

Bài thuộc **BUSINESS_DOMAIN_HEALTHCARE**, vận dụng kiến thức BA đã có trong BUSINESS_ANALYSIS vào chuỗi lịch hẹn → tiếp nhận → lượt khám → chỉ định → bản ghi điều phối → kết quả và viện phí/bảo hiểm. Không trình bày lại phương pháp BA tổng quát; trọng tâm là ranh giới định danh, các loại sự kiện, quyền, phiên bản và đối soát khi phát sinh nhiều bản in.

> **Giới hạn bắt buộc:** Toàn bộ mã, hồ sơ, vai trò, thời điểm và số tiền trong bài đều hư cấu. Người học chỉ làm việc với **thẻ giấy và bản ghi mô phỏng phi sinh học**, không tạo nhãn cho đối tượng thật. Tên “nhãn mẫu” được giữ để nhận diện đề bài, không phải hướng dẫn sử dụng nhãn trong hoạt động chuyên môn. Bài không mô tả kỹ thuật lấy, chuẩn bị, xử lý hay vận chuyển mẫu, không nêu tác nhân, vật liệu thật, thông số hoặc quy trình xét nghiệm, không hướng dẫn chẩn đoán hay điều trị.

Mọi sự kiện thuộc thẩm quyền chuyên môn chỉ được xem là đầu vào đã được nguồn hợp lệ xác nhận. Hệ thống in không tự tạo những xác nhận ấy. Các trạng thái, giới hạn số bản và điều kiện tài chính bên dưới là thiết kế của ca học tập, không phải quy định chung của mọi cơ sở hoặc yêu cầu bắt buộc của FHIR.


## 2. Những đối tượng không được dùng chung một mã

Câu nói “in thêm một mẫu” có thể được hiểu là thêm một bản giấy hoặc tạo thêm một đối tượng được quản lý. BA phải yêu cầu người nói chỉ rõ đối tượng, không đưa nguyên câu mơ hồ ấy thành tên nút hay quy tắc hệ thống.

| Đối tượng | Câu hỏi nó trả lời | Mã giả lập | Điều không thể suy ra từ sự tồn tại của nó |
|---|---|---|---|
| Hồ sơ đại diện người bệnh | Dữ liệu đang thuộc hồ sơ nào? | `HS-P04` | Không chứng minh một sự kiện chuyên môn đã xảy ra |
| Lịch hẹn | Dự kiến phục vụ vào dịp nào? | `LH-P04` | Không phải mã lượt hoặc mã đối tượng điều phối |
| Lượt phục vụ | Ngữ cảnh tiếp nhận nào đang được tham chiếu? | `LK-P04` | Không cho phép mọi người cùng xem mọi dữ liệu |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu nguồn nào đã được xác nhận? | `YC-P41` | Không đồng nghĩa công việc đã được thực hiện |
| Bản ghi mã mẫu mô phỏng | Đối tượng dữ liệu nào đang được quản lý? | `MG-P41` | Không phải số lần in và không tăng khi in lại |
| Yêu cầu in của người dùng | Người dùng muốn hệ thống xử lý hành động nào? | `IR-P41` | Chưa chứng minh lệnh được tiếp nhận hoặc có bản giấy |
| Công việc in | Một công việc nào được hệ thống theo dõi? | `PJ-P41` | Hoàn tất kỹ thuật chưa đủ để nói bản phát hành đã được đối chiếu |
| Lần gửi thông điệp | Có bao nhiêu lần truyền cho cùng một hành động? | `SEND-P41-01` | Gửi hai lần không mặc nhiên là hai công việc |
| Bản giấy được cấp | Bản sao hành chính nào có số cấp riêng? | `CP-P41-A` | Không phải một bản ghi `MG` thứ hai |
| Bản dữ liệu/biểu mẫu | Bản nội dung và bố cục nào được dùng? | `DATA-v3`, `TPL-v2` | Biểu mẫu mới không tự sửa dữ liệu nguồn |
| Kết quả và phiên bản | Đầu ra do nguồn có thẩm quyền phát hành là gì? | `KQ-P41/v1` | Không do lệnh in nhãn tạo ra |
| Khoản phí/giao dịch tiền | Nghĩa vụ, thực thu hoặc hoàn nào có căn cứ? | `PHI-P41`, `THU-P04` | Không phát sinh chỉ vì có thêm bản giấy |

Trong mô hình này, một `MG` có thể liên quan nhiều công việc in và nhiều bản giấy lịch sử. Mỗi bản giấy luôn truy về đúng một `MG` cùng phạm vi phát hành. Không suy ngược từ “có ba bản giấy” thành “có ba đối tượng nghiệp vụ”.

Một lần in theo lô cũng không đổi quy tắc trên. Lô có thể có nhiều dòng; mỗi dòng phải giữ liên kết riêng. Mã lô không được thay mã đối tượng trên mọi dòng, và trạng thái thành công của đầu lô không được che việc một dòng chưa rõ kết quả.

## 3. Hợp đồng định danh: giữ cái gì và thay cái gì?

### 3.1. Mã nghiệp vụ và mã bản cấp có mục đích khác nhau

Giả sử `MG-P41` đã được tạo hợp lệ và liên kết với `YC-P41`. In lại nội dung hiện hành của `MG-P41` vẫn phải tham chiếu `MG-P41`. Một công việc in mới có thể mang mã `PJ-P42`, còn bản giấy mới là `CP-P41-B`; đó là các định danh của **hành động và bản thể hiện**, không phải định danh của đối tượng khác.

Để tránh nhầm giữa các cơ sở hoặc hệ thống nguồn, định danh cần có phạm vi cấp. Cặp “nguồn cấp + giá trị mã” có ý nghĩa rõ hơn một dãy số rời. Việc chuyển một bản sao dữ liệu qua hệ thống khác không phải căn cứ để tạo lại đối tượng nghiệp vụ hoặc cộng thêm phí.

FHIR R4 phân biệt định danh bản ghi trên máy chủ với định danh nghiệp vụ dùng để nhận diện khái niệm tương ứng qua các biểu diễn. Có thể tham khảo sự phân biệt này khi viết từ điển dữ liệu, nhưng các mã `MG`, `PJ`, `CP` trong bài là thiết kế nội bộ của ca, không phải tên tài nguyên FHIR. [HL7 FHIR R4: Resource Identity](https://hl7.org/fhir/R4/resource.html#identifiers).

### 3.2. Không giấu thao tác tạo mới sau nút in

| Nhu cầu | Xử lý hành chính cần mô tả | Không được thực hiện ngầm |
|---|---|---|
| Bản giấy của cùng nội dung không còn dùng được | Mở yêu cầu tái cấp theo quyền; giữ mã nghiệp vụ; theo dõi bản cũ/mới | Thêm `MG` và liên kết sang chỉ định mới |
| Mất phản hồi của yêu cầu vừa gửi | Tra công việc theo mã hành động ban đầu; đối soát đầu ra | Tạo mã hành động mới để bỏ qua trạng thái chưa rõ |
| Cần một bản phục vụ đối chiếu, không phải bản đang có hiệu lực | Áp dụng loại bản và quyền khác theo chính sách giả lập | Đánh dấu cả hai là bản cấp chính thức mà không rõ phạm vi |
| Phát hiện liên kết nguồn sai | Tạo hồ sơ sửa sai có chủ, thẩm quyền và phiên bản | In lại để “sửa cho khớp” rồi xóa dấu vết sai |
| Có quyết định hợp lệ tạo đối tượng nghiệp vụ khác | Đi qua luồng tạo mới riêng, lưu căn cứ và quan hệ nếu có | Coi mọi in lại là bằng chứng có đối tượng mới |
| Chỉ đổi bố cục trình bày | Ghi phiên bản biểu mẫu; xác nhận dữ liệu nguồn vẫn đúng | Dùng thay biểu mẫu để sửa định danh hay sự kiện nguồn |

Nếu một hành động thực sự cần tạo mã nghiệp vụ khác, người có thẩm quyền phải quyết định trong quy trình riêng. Bài này không xác định căn cứ chuyên môn của quyết định đó. Quy trình in chỉ tiếp nhận tham chiếu tới quyết định đã hợp lệ, không tự phát minh hoặc thực hiện thay.

## 4. Hợp đồng của một yêu cầu in và in lại

Một yêu cầu đủ rõ cần trả lời được: in cho đối tượng nào, theo bản dữ liệu nào, thuộc lần cấp nào, ai yêu cầu, vì sao và trạng thái công việc trước đó ra sao?

| Nhóm dữ liệu | Trường nghiệp vụ gợi ý | Ý nghĩa kiểm soát |
|---|---|---|
| Đích | Phạm vi cơ sở, mã `MG`, mã chỉ định, lượt tham chiếu | Tránh in đúng mã nhưng sai ngữ cảnh |
| Nội dung | Phiên bản dữ liệu đã duyệt, phiên bản biểu mẫu | Không lấy bản mới nhất bất kỳ khi người dùng đã duyệt bản khác |
| Loại hành động | Lần đầu, tái cấp, bản đối chiếu, hủy yêu cầu chưa gửi | Không xử lý mọi loại như “thêm một” |
| Nguồn quyết định | Mã hồ sơ yêu cầu, lý do, người duyệt và phạm vi duyệt | Thẩm quyền tái cấp phải truy được |
| Chống xử lý lặp | Mã hành động ổn định, dấu nhận diện nội dung đã chấp nhận | Cùng hành động gửi lại phải tìm về công việc cũ |
| Thực thi | Mã công việc, nơi phát hành được phép, thời điểm nhận | Biết ai theo dõi khi công việc chưa hoàn tất |
| Bản cấp | Số cấp, mã bản giấy, trạng thái, quan hệ thay thế | Tách một đối tượng khỏi nhiều bản giấy lịch sử |
| Đối soát | Kết quả nguồn, người xác nhận đầu ra, thời điểm và ngoại lệ | Không coi mất phản hồi là thất bại chắc chắn |
| Bảo vệ dữ liệu | Vai trò xem/in/duyệt/thu hồi, phạm vi trường được hiện | Không in toàn bộ thông tin vì mẫu biểu có chỗ trống |

Mã hành động không nên được mô tả chỉ bằng “cùng người dùng trong vài giây”. Hai thao tác gần nhau có thể khác mục đích; hai lần gửi cách xa nhau có thể là cùng một hành động còn chờ. Trong bài tập, hệ thống cấp một mã hành động rõ ràng và trả lại mã công việc tương ứng.

Nếu cùng mã hành động nhưng nội dung thay đổi, yêu cầu không còn là bản gửi lặp hợp lệ. Phải ghi xung đột để người có quyền xử lý, không lặng lẽ cập nhật công việc đã được chấp nhận. Chặn một yêu cầu mâu thuẫn không được làm mất công việc ban đầu hoặc mất chủ theo dõi.

Ví dụ bản ghi minh họa, không phải schema triển khai hay tài nguyên FHIR:

```text
Hành động: IR-P41
Loại: LẦN_ĐẦU
Đích: cơ sở CS-P04 / MG-P41 / YC-P41 / LK-P04
Bản dữ liệu đã chọn: DATA-P41-v3
Biểu mẫu: TPL-P04-v2
Bản cấp dự kiến: CP-P41-A
Người yêu cầu: NV-P07
Công việc sau tiếp nhận: PJ-P41
Trạng thái: CHỜ_XÁC_MINH_ĐẦU_RA
Chủ việc: ĐP-P02
Số lần gửi nhận được: 2
Số công việc nghiệp vụ: 1
Số bản giấy đã được đối chiếu: CHƯA_BIẾT
```

Giá trị chưa biết phải được thể hiện là chưa biết. Thay bằng số 0 có thể khiến màn hình bật quyền in lại dù đầu ra trước vẫn đang được đối soát.

## 5. Ba trục trạng thái thay cho một cờ “đã in”

### 5.1. Trạng thái đối tượng nguồn

Bản ghi `MG` có trạng thái quản trị dữ liệu riêng: đã đăng ký, đang xác minh liên kết, liên kết được xác nhận, không còn dùng trong phạm vi hiện tại hoặc đã được đính chính. Các trạng thái này chỉ thay đổi theo sự kiện nguồn có quyền.

In xong, hết giấy hoặc tái cấp nhãn không phải bằng chứng để chuyển `MG` sang “sự kiện chuyên môn đã hoàn tất”. Không dùng thời điểm in làm thời điểm xảy ra sự kiện nguồn.

### 5.2. Trạng thái công việc in

Có thể dùng các nhãn thiết kế: chờ kiểm tra quyền, đã chấp nhận, đã giao xử lý, chờ xác minh đầu ra, đầu ra đã đối chiếu, thất bại có căn cứ, bị hủy trước phát hành. BA phải định nghĩa tín hiệu cho từng chuyển trạng thái.

“Đã gửi”, “hệ thống bên nhận đã tiếp nhận” và “người có quyền đã đối chiếu bản cấp” là ba bằng chứng khác nhau. Tên trạng thái cần phản ánh đúng phạm vi đó; không nâng một xác nhận kỹ thuật thành kết luận về đối tượng được quản lý.

### 5.3. Trạng thái bản giấy được cấp

Trong **chính sách mô phỏng P-PRINT-04**, mỗi `MG` có tối đa một bản cấp đang hiệu lực trong phạm vi bài tập. Bản cũ có thể ở trạng thái đề nghị thu hồi, đã vô hiệu hóa trong sổ, đã đối chiếu thu hồi hoặc chưa xác định vị trí. “Đã vô hiệu hóa trong sổ” không khẳng định tờ giấy đã biến mất.

Chính sách một bản này chỉ là giả định để luyện đối soát. Nếu cơ sở có nhiều loại bản hoặc nhiều phạm vi được phép đồng thời, phải mô tả từng loại và giới hạn riêng; không gộp chúng thành một bộ đếm chung.

| Sự kiện | Trục công việc in | Trục bản cấp | Trục đối tượng nguồn |
|---|---|---|---|
| Hệ thống chấp nhận yêu cầu | Đã chấp nhận | Chưa phát hành | Không đổi |
| Gửi lệnh nhưng mất phản hồi | Chờ xác minh đầu ra | Chưa đủ căn cứ kết luận | Không đổi |
| Người được quyền xác nhận đầu ra đúng bản | Đầu ra đã đối chiếu | Bản tương ứng được ghi hiệu lực nếu đủ điều kiện | Không đổi chỉ vì sự kiện in |
| Duyệt tái cấp, bản cũ đã bị vô hiệu hóa theo phạm vi | Công việc mới tham chiếu công việc cũ | Bản cũ lịch sử; bản mới chờ đối chiếu | Giữ cùng `MG` |
| Nguồn xác nhận sửa liên kết | Công việc cũ cần kiểm tra ảnh hưởng | Xác định bản bị ảnh hưởng theo phiên bản | Chuyển theo quyết định sửa có thẩm quyền |

## 6. Luồng in lại có kiểm soát

Luồng dưới đây là quy trình quản trị dữ liệu giả lập, không mô tả thao tác với vật liệu thật hoặc cấu hình thiết bị.

```mermaid
flowchart TD
    A["Nhận yêu cầu in cho mã đã có"] --> B["Kiểm tra quyền và phiên bản nguồn"]
    B --> C{"Đủ căn cứ?"}
    C -- Không --> D["Giữ hồ sơ ngoại lệ có chủ xử lý"]
    C -- Có --> E{"Cùng mã hành động đã tiếp nhận?"}
    E -- Có --> F["Đối chiếu nội dung và trả công việc cũ"]
    E -- Không --> G{"Có công việc trước chưa rõ đầu ra?"}
    G -- Có --> H["Đối soát công việc trước"]
    H --> D
    G -- Không --> I["Áp dụng phê duyệt lần cấp tương ứng"]
    I --> J["Ghi công việc và bản cấp dự kiến"]
    J --> K["Theo dõi kết quả phát hành"]
    K --> L{"Đầu ra đã được xác minh?"}
    L -- Chưa --> D
    L -- Rồi --> M["Đối chiếu bản cấp và lưu bằng chứng"]
    F --> N["Không thêm đối tượng hoặc phí"]
    M --> N
```

Các cổng cần làm rõ:

1. **Kiểm tra đích trước nội dung:** đúng mã nhưng sai cơ sở hoặc sai lượt vẫn là ngoại lệ, không được giải quyết bằng một bản in mới.
2. **Kiểm tra phiên bản tại lúc cam kết:** người dùng có thể mở màn hình khi bản v3 còn hiện hành nhưng xác nhận khi v4 đã được duyệt. Hệ thống phải thông báo cần xem lại, không tự in bản mà người dùng chưa chấp nhận.
3. **Đối soát hành động trước khi tái cấp:** tra được công việc cũ và kết quả của nó; mất phản hồi không đủ để kết luận không có bản giấy.
4. **Áp dụng quyền của đúng loại bản:** quyền xem dữ liệu không tự cho quyền in; quyền in ban đầu không tự cho quyền vô hiệu hóa bản cũ hoặc duyệt tái cấp.
5. **Chốt bản cũ và mới theo chính sách:** lưu quan hệ thay thế, thời điểm có hiệu lực, bằng chứng và ngoại lệ còn mở. Không xóa bản cũ để giữ bộ đếm bằng một.
6. **Kiểm tra hậu quả, không chỉ nút thành công:** bản ghi nguồn, số chỉ định, kết quả và sổ phí không được tăng ngoài căn cứ nghiệp vụ riêng.

## 7. Sản phẩm mẫu: ba bản giấy, hai bản ghi và một lần gửi lặp

### 7.1. Dữ kiện cố định

Cơ sở giả lập `CS-P04` tổ chức lớp học quản trị dữ liệu. Người học dùng hai thẻ giấy trống quy ước cho hai bản ghi trong lượt `LK-P04` của hồ sơ hư cấu `HS-P04`. Không có người bệnh thật, mẫu thật hoặc thao tác chuyên môn.

- Hai yêu cầu nguồn đã được xác nhận hợp lệ: `YC-P41` và `YC-P42`.
- Hai bản ghi đã tồn tại trước khi in: `MG-P41` và `MG-P42`, liên kết một-một với hai yêu cầu trong **ca này**.
- Dữ liệu hành chính được duyệt của `MG-P41` là `DATA-P41-v3`; của `MG-P42` là `DATA-P42-v1`.
- Biểu mẫu được phép là `TPL-P04-v2`; bản in chỉ cần mã giả lập, mã lượt, mã yêu cầu nguồn, mã bản cấp và phiên bản hành chính cần đối chiếu.
- Mỗi bản ghi có tối đa một bản cấp hiệu lực theo P-PRINT-04. Bản đối chiếu, nếu có, là loại khác; ca này không yêu cầu bản đối chiếu.
- Mã bản cấp được ghi trong sổ cùng thông tin hiện trên thẻ mô phỏng, đủ để phân biệt `CP-P41-A` với `CP-P41-B`. Nếu đầu vào chỉ chứa `MG-P41`, hệ thống không được giả rằng đã nhận biết được bản A hay B.

### 7.2. Dòng thời gian đã được đối soát

Mọi thời điểm thuộc ngày giả lập D, múi giờ UTC+07:00. Các mốc chỉ dùng cho vận hành lớp học, không biểu thị thời hạn chuyên môn.

| Mốc | Sự kiện được cung cấp | Kết luận được phép | Điều không được suy ra |
|---|---|---|---|
| 09:00 | `MG-P41`, `MG-P42` đã tồn tại và đúng liên kết | Có hai bản ghi nghiệp vụ | Không có bằng chứng in hoặc sự kiện nguồn khác |
| 09:02 | Hệ thống nhận `IR-P41`, cấp `PJ-P41`, dự kiến bản `CP-P41-A` | Một công việc in lần đầu cho `MG-P41` | Không tạo bản ghi `MG` thứ ba |
| 09:03 | Nơi theo dõi mất phản hồi đầu ra của `PJ-P41` | Chờ xác minh; chủ việc `ĐP-P02` tiếp tục theo dõi | Chưa được ghi số bản giấy bằng 0 hoặc tự in thêm |
| 09:04 | Cùng `IR-P41` và cùng nội dung được gửi lại | Trả `PJ-P41`; lưu lần gửi thứ hai; không giao lại thành một công việc khác | Không cấp `MG` hoặc bản cấp mới |
| 09:05 | Người có quyền trong lớp xác nhận `CP-P41-A` đã xuất hiện nhưng phần trình bày không dùng được; sổ ghi vô hiệu hóa A | Đã biết có bản A; lỗi thuộc bản trình bày, không phải đối tượng nguồn | Không xóa `MG-P41` hoặc đổi liên kết nguồn |
| 09:06 | `DUYET-P04-01` cho phép tái cấp A thành B trên cùng v3; `IR-P41-R1` được nhận thành `PJ-P42` | Một công việc mới có mục đích tái cấp, tham chiếu `PJ-P41` và bản A | Không biến tái cấp thành yêu cầu dịch vụ mới |
| 09:07 | Đầu ra của `PJ-P42` và bản `CP-P41-B` được người có quyền đối chiếu đầy đủ | B là bản cấp hiệu lực của `MG-P41`; A vẫn là bản lịch sử bị vô hiệu hóa | Không khẳng định một sự kiện chuyên môn đã hoàn thành |
| 09:08 | `IR-P42` được nhận thành `PJ-P43`; `CP-P42-A` được đối chiếu đúng v1 | Một bản cấp hiệu lực cho `MG-P42` | Không tính `PJ-P43` thành chỉ định thứ ba |
| 09:10 | Báo cáo chốt các sự kiện trên | Hai bản ghi; ba công việc; ba bản giấy đã được xác nhận từng tồn tại; hai bản hiệu lực; một bản lịch sử vô hiệu | Không cộng các loại số đếm thành một tổng “số mẫu” |

Ca xác nhận có ba lần giao xử lý tương ứng ba công việc. Lần gửi lại 09:04 được nhận diện trước khi giao thành công việc khác nên không làm tăng số lần giao xử lý trong ca. Không suy quy tắc “gửi lại luôn không có đầu ra” cho mọi hệ thống; đó là điều phải chứng minh bằng cơ chế và bằng chứng triển khai cụ thể.

### 7.3. Sổ đối tượng giữ nguyên

| Bản ghi | Yêu cầu nguồn | Lượt | Phiên bản hành chính tại lúc in | Bản cấp hiệu lực 09:10 |
|---|---|---|---|---|
| `MG-P41` | `YC-P41` | `LK-P04` | `DATA-P41-v3` | `CP-P41-B` |
| `MG-P42` | `YC-P42` | `LK-P04` | `DATA-P42-v1` | `CP-P42-A` |

Bản in A và B của `MG-P41` là hai biểu diễn lịch sử của cùng một đối tượng trong ca. Không có `MG-P43`, không có yêu cầu nguồn thứ ba và không có kết quả mới được tạo vì tái cấp.

### 7.4. Sổ công việc và bản cấp

| Công việc | Hành động | Đích | Bản cấp | Quan hệ và kết luận |
|---|---|---|---|---|
| `PJ-P41` | `IR-P41` | `MG-P41/v3` | `CP-P41-A` | Nhận hai lần gửi, chỉ một công việc; bản A đã được xác nhận rồi vô hiệu hóa |
| `PJ-P42` | `IR-P41-R1` | `MG-P41/v3` | `CP-P41-B` | Tái cấp theo `DUYET-P04-01`; B thay A trong phạm vi hiệu lực |
| `PJ-P43` | `IR-P42` | `MG-P42/v1` | `CP-P42-A` | Lần đầu, đối chiếu đúng |

Dòng đầu không bị đổi thành “không có đầu ra” sau khi tái cấp. Nó là nguồn giải thích vì sao đã có A, ai kết luận A không dùng được và tại sao được phép cấp B.

### 7.5. Các số đếm cần công bố đúng đơn vị

```text
Số yêu cầu nguồn trong ca                         2
Số bản ghi mã nghiệp vụ                           2
Số công việc in                                   3
Số lần gửi yêu cầu hệ thống nhận được              4
Số bản giấy đã được xác nhận từng tồn tại          3
Số bản cấp hiệu lực tại 09:10                      2
Số bản giấy lịch sử đã bị vô hiệu hóa              1
Số bản ghi mới phát sinh do lần gửi lại            0
Số bản ghi mới phát sinh do tái cấp                0
Số kết quả mới phát sinh do việc in                0
```

Hai đẳng thức chỉ đúng khi cùng phạm vi và cùng mốc: công việc trong ca là ba; bản đã xác nhận trong ca là ba. Sự bằng nhau này là ngẫu nhiên của dữ kiện, không phải quy luật “mỗi công việc luôn cho đúng một bản”. Một công việc thất bại hoặc chưa biết đầu ra có thể làm hai số khác nhau.

### 7.6. Biên bản nghiệm thu tại 09:10 và lý do thiết kế

Bộ sản phẩm `BB-P04/v1` dùng đúng ảnh chụp ở 09:10: sổ đối tượng ở mục 7.3, sổ công việc/bản cấp ở mục 7.4, bảng đếm ở mục 7.5 và bảng tiền ca chính ở mục 13.1. Đây là biên bản dữ liệu của lớp học, không phải phiếu dùng trong hoạt động chuyên môn.

| Phần kết luận | Dữ liệu nghiệm thu đầy đủ | Căn cứ và phần không được kết luận thay |
|---|---|---|
| Bản ghi nguồn | `MG-P41/v3` thuộc `YC-P41`; `MG-P42/v1` thuộc `YC-P42`; cùng `HS-P04/LK-P04` | Đối chiếu nguồn đã có trước 09:00; không tạo `MG` thứ ba vì in |
| Công việc | `PJ-P41`, `PJ-P42`, `PJ-P43`: ba công việc; `IR-P41` nhận hai lần, hai hành động còn lại mỗi hành động một lần | Bốn lần gửi được nối đúng ba công việc; lần gửi lại 09:04 không tạo giao việc thứ tư |
| Bản cấp | A của P41 đã được xác nhận rồi vô hiệu hóa; B của P41 và A của P42 đã được đối chiếu, đang hiệu lực | Ba bản đã biết từng tồn tại, hai bản hiệu lực, một bản lịch sử vô hiệu; không tuyên bố mọi bản sao ngoài quan sát đã biến mất |
| Phiên bản và quyền | B tham chiếu `DATA-P41-v3/TPL-P04-v2`, `DUYET-P04-01` và vai trò theo mục 11 | Lưu người/giờ xác nhận và quyết định; nguồn v4 xuất hiện sau đó không sửa ảnh chụp này |
| Viện phí | Phí 500.000; NB chịu/đã nộp 200.000; bên chi trả chịu 300.000 nhưng thực nộp 0 | Phải thu 300.000, không thu thêm do ba công việc; nhánh H-04 không được cộng vào biên bản ca chính |

Bốn lựa chọn thiết kế có mục đích riêng:

1. **Tách mã nguồn, hành động và công việc:** `IR-P41` có thể được nhận hai lần nhưng vẫn chỉ một `PJ-P41`. Nếu dùng lần gửi làm khóa công việc, báo cáo sẽ tăng sai cả công việc và quyền tái cấp.
2. **Sổ bản cấp có lịch sử riêng:** A bị vô hiệu hóa nhưng vẫn giải thích được sự tồn tại của A và căn cứ tạo B. Xóa A hoặc `MG-P41` sẽ làm mất lý do của ba bản lịch sử và đứt quan hệ tới nguồn.
3. **Lưu ảnh chụp dữ liệu lẫn biểu mẫu:** B được duyệt và đối chiếu trên v3/v2, không phải trên một nhãn “mới nhất”. Hai phiên bản riêng giúp chỉ ra thay đổi nội dung hay chỉ đổi trình bày và tránh sửa quá khứ.
4. **Đối soát tiền bằng căn cứ dịch vụ:** 500.000 = 200.000 + 300.000 không phụ thuộc ba công việc hoặc bốn lần gửi. Quyền in không đủ để thêm phí; nhánh hủy cần quyết định và chứng từ riêng.

Các tiêu chí Given–When–Then bổ sung giúp nghiệm thu bộ đầu ra, không thay thế các tiêu chí chi tiết ở mục Bộ yêu cầu:

| Mã | Given — trạng thái đã biết | When — sự kiện được kiểm tra | Then — kết quả phải giữ |
|---|---|---|---|
| SP-01 | `IR-P41` đã thành `PJ-P41`, đúng cùng đích/v3 | Nhận lại tại 09:04 | Tăng số lần gửi lên hai cho hành động này, vẫn một công việc; số `MG` toàn ca là hai |
| SP-02 | 09:03 chưa có căn cứ đầu ra, `ĐP-P02` là chủ | Xuất bảng điều phối | Hiện chờ xác minh, số bản thực tồn tại là chưa biết; không gọi mất phản hồi là thất bại chắc chắn |
| SP-03 | 09:05 đã xác minh A và vô hiệu hóa trong sổ; có quyết định tái cấp | 09:07 B được đối chiếu đủ trên cùng v3 | B hiệu lực, A còn lịch sử; không thêm yêu cầu nguồn hoặc kết quả |
| SP-04 | Bộ nguồn và vai trò hợp lệ tại 09:10 | Kết luận biên bản | Khớp 2 bản ghi/3 công việc/4 lần gửi/3 bản lịch sử/2 hiệu lực cùng đúng mốc; phí ca chính 500.000 và phải thu 300.000 |
| SP-05 | B đã cấp theo v3; sau 09:10 nguồn v4 được duyệt | Đọc lại biên bản cũ và mở rà soát ảnh hưởng | Giữ `BB-P04/v1`, B/v3 và căn cứ cũ; người có quyền xử lý ảnh hưởng bằng việc mới, không tự thay dữ liệu lịch sử |

**Nhánh biên độc lập tại 09:03:** nếu đến mốc rà soát hành chính 09:06 vẫn chưa có kết luận về đầu ra `PJ-P41`, không được đi tiếp theo chuỗi 09:05–09:07 của ca chính vì thiếu chính dữ kiện cho phép tái cấp. `ĐP-P02` giữ việc xác minh nguồn/đầu ra và lịch sử bốn khả năng: đã có, chưa có, không còn quan sát được hoặc đang mâu thuẫn. Chỉ ghi kết luận nào có bằng chứng; mốc quá hạn không tự cấp quyền B hoặc tạo `MG` mới. Bốn khả năng là phân loại thông tin cần làm rõ, không phải khẳng định có bốn bản giấy.

## 8. Phiên bản và sửa sai: in lại không phải quyền sửa nguồn

Giả sử sau 09:10, quản trị dữ liệu duyệt `DATA-P41-v4` để sửa một tham chiếu hành chính. Cần phân tích riêng:

1. Quyết định sửa v3 thành v4 thuộc ai, dựa trên hồ sơ nào và có hiệu lực khi nào?
2. Trường bị sửa có hiện trên bản giấy hoặc ảnh hưởng việc diễn giải bản đó không?
3. Bản `CP-P41-B` đang được đánh giá theo ảnh chụp v3 hay theo góc nhìn hiện hành?
4. Ai được quyết định B còn phù hợp trong phạm vi nào, cần thu hồi hay cần tái cấp?
5. Có nơi nhận nào đã nhận bản cũ và phải được thông báo theo quyền không?

Không sửa ảnh chụp lịch sử của `PJ-P42` thành v4 để làm như B đã được in từ v4. Nếu có tái cấp sau sửa, công việc mới phải tham chiếu v4 và quan hệ với bản trước. Việc bảo toàn lịch sử không có nghĩa tiếp tục cho phép dùng một bản đã bị xác định không còn hiệu lực.

Nếu lỗi liên quan hồ sơ nghi trùng, việc thấy cùng họ tên hoặc mã tương tự không cho phép tự gộp hồ sơ. Mở vụ việc xác minh, giữ mã nguồn và chủ xử lý; chỉ sau quyết định đúng quyền mới cập nhật góc nhìn hiện hành. Luồng in không được trở thành đường tắt để thay người bệnh, thay lượt hoặc viết lại quan hệ kết quả.

Bản biểu mẫu cũng cần tách khỏi bản dữ liệu. Đổi `TPL-v2` sang `TPL-v3` có thể chỉ thay vị trí trường. Nếu dữ liệu không đổi, đây không phải bằng chứng có sự kiện nguồn mới. Nếu bố cục mới làm lộ thêm trường, phải kiểm tra quyền và mục đích sử dụng trước khi cho phép phát hành.

## 9. Mất phản hồi, gửi lặp và công việc chưa rõ đầu ra

### 9.1. Chưa biết khác với thất bại

Ở 09:03 của ca chính, có ít nhất hai khả năng: không có đầu ra hoặc đầu ra đã có nhưng phản hồi chưa tới nơi theo dõi. Vì chưa đủ căn cứ phân biệt, trạng thái đúng là chờ xác minh. Số “đã xác nhận đầu ra” bằng 0 tại mốc đó không phải số “đầu ra thực sự tồn tại” bằng 0.

Bảng điều phối nên hiện ba thông tin riêng: công việc trước, kết luận hiện biết và người theo dõi. Nút thao tác tiếp cần phản ánh phạm vi quyền, không khuyến khích người dùng liên tiếp tạo mã hành động mới để thoát màn hình chờ.

### 9.2. Gửi lại cùng hành động

Khi `IR-P41` quay lại cùng nội dung, kết quả nghiệp vụ phải tìm về `PJ-P41`. Hệ thống có thể ghi nhiều sự kiện nhận thông điệp để truy vết nhưng không cộng chúng thành nhiều công việc được phép thực hiện.

Cùng mã hành động mà khác đích hoặc phiên bản phải được báo xung đột. Không lấy nội dung của lần tới sau ghi đè lần đã nhận, cũng không trả một thông báo thành công khiến người dùng tưởng bản thay đổi đã được chấp nhận.

### 9.3. Tạo yêu cầu tái cấp khác

`IR-P41-R1` là hành động khác vì có mục đích tái cấp, lý do, quyết định và bản thay thế rõ ràng. Nó được phép tạo công việc mới, nhưng vẫn không tạo một `MG` khác. Cơ chế nhận diện gửi lặp không được chặn mọi tái cấp hợp lệ chỉ vì cùng mã `MG`.

Ngược lại, hai yêu cầu tái cấp do hai người cùng gửi phải được đối chiếu với trạng thái và phiên bản của bản cấp hiện hành. Cả hai không được tự giành quyền cấp một bản hiệu lực riêng cho cùng phạm vi nếu chính sách chỉ cho một. Yêu cầu chưa được chấp nhận vẫn có chủ việc và phản hồi lý do, không biến mất khỏi lịch sử.

## 10. Thu hồi bản cấp và giới hạn điều hệ thống biết

Thu hồi cần có đối tượng cụ thể. Thu hồi `CP-P41-A` không đồng nghĩa hủy `MG-P41`; hủy quyền in của một tài khoản cũng không đồng nghĩa mọi bản tài khoản ấy từng in đã được thu hồi.

| Phạm vi | Bằng chứng cần giữ | Kết luận không nên nói quá |
|---|---|---|
| Vô hiệu hóa trong sổ | Quyết định, phạm vi, bản cấp, thời điểm áp dụng | Không nói tờ giấy đã được thu về nếu chưa có xác nhận |
| Đã đối chiếu thu hồi thẻ mô phỏng | Người xác nhận, bản nào, khi nào, kết quả | Không suy ra không tồn tại bản sao ngoài phạm vi quan sát |
| Chưa biết vị trí bản cũ | Hồ sơ ngoại lệ, người theo dõi, dữ kiện còn thiếu | Không đổi thành “đã thu hồi” để mở trạng thái đẹp |
| Ngăn cấp mới từ bản nguồn cũ | Bản nguồn hiện hành, quyết định và quy tắc quyền | Không sửa lịch sử để nói chưa từng cấp bản cũ |
| Bên nhận đã xem bản cũ | Bằng chứng bàn giao/tiếp nhận và việc thông báo cập nhật | Không khẳng định xóa được mọi hiểu nhầm chỉ vì đã gửi thông báo |

Trong môi trường mô phỏng, khi nhận thông tin chỉ chứa `MG-P41` mà không có mã bản cấp, hệ thống có thể tìm thấy đối tượng nhưng **chưa biết đang nói tới A hay B**. Phải dùng nguồn đối chiếu phù hợp hoặc đưa vào ngoại lệ. Không được coi khả năng tìm thấy bản ghi là bằng chứng nhận diện chính xác bản giấy.

Nếu bài tập cho phép số cấp và trạng thái hiệu lực được đối chiếu, một bản lịch sử có thể được nhận ra và phản hồi là không còn hiệu lực trong phạm vi quy định. Điều đó vẫn không phải bảo đảm tuyệt đối về thế giới ngoài hệ thống. Yêu cầu BA phải chỉ rõ giới hạn quan sát và đầu mối xử lý phần không thể xác minh.

## 11. Quyền hạn và thông tin được in

Quyền nên được mô tả bằng hành động + đối tượng + phạm vi + thời điểm, không chỉ tên chức danh. Hai người cùng vai trò nhưng khác cơ sở hoặc khác thời hạn phân công có thể không cùng quyền.

| Vai trò giả lập | Được thực hiện trong phạm vi bài | Không tự có quyền |
|---|---|---|
| Nhân viên phát hành `NV-P07` | Yêu cầu lần đầu cho đối tượng đã được phép; xem kết quả công việc của mình theo phạm vi | Sửa liên kết nguồn, duyệt tái cấp hoặc mở rộng trường nhạy cảm |
| Điều phối `ĐP-P02` | Theo dõi ngoại lệ, đối chiếu công việc và chuyển đúng đầu mối | Tự công nhận sự kiện chuyên môn hoặc phê duyệt tài chính |
| Người duyệt `QL-P01` | Duyệt tái cấp/thu hồi theo phân công, đúng phiên bản | Ghi đè dữ liệu gốc hoặc xóa nhật ký |
| Quản trị dữ liệu `DL-P03` | Xác minh và đề nghị/duyệt sửa dữ liệu theo quy trình được phân quyền | Dùng in lại thay cho quyết định sửa có bằng chứng |
| Viện phí `VP-P04` | Xem thông tin tối thiểu để kiểm tra tác động phí | Xem toàn bộ dữ liệu khác không phục vụ đối soát hoặc đổi quyền in |
| Kiểm tra được phân công `KT-P05` | Tra lịch sử, bằng chứng và báo cáo theo phạm vi được cấp | Tái cấp bản đang hiệu lực chỉ vì có quyền đọc nhật ký |

Bản giấy tối thiểu của ca chỉ dùng mã giả lập cần cho đối chiếu. Không thêm nội dung kết quả, địa chỉ, thông tin thanh toán hoặc chi tiết không liên quan vì “có sẵn trong hệ thống”. Các bản xem trước, tệp xuất và lịch sử in cũng có thể làm lộ dữ liệu; quyền tải hoặc xem lại phải được đặc tả, không bỏ qua vì đầu ra chính là giấy.

Quyền hết hạn giữa lúc mở màn hình và lúc xác nhận phải được kiểm tra lại. Nếu bị từ chối, công việc nguồn và bản cấp hiện hành không tự biến mất. Nhật ký ghi người yêu cầu, đích, kết quả quyết định quyền và lý do phản hồi ở mức phù hợp, không đưa dữ liệu nhạy cảm thừa vào thông báo lỗi.

## 12. Nhật ký ba lớp và khả năng dựng lại lịch sử

Một bảng chỉ có cột “số lần in” không trả lời được ai đã in bản nào, vì sao tái cấp và nội dung khi đó là gì. Cần liên kết ít nhất ba lớp:

1. **Lịch sử đối tượng:** mã nguồn, phiên bản, quan hệ chỉ định/lượt, người có quyền xác nhận thay đổi.
2. **Lịch sử công việc và bản cấp:** hành động, các lần gửi, công việc, bản dự kiến/thực tế, trạng thái, lý do, quan hệ thay thế.
3. **Nhật ký truy cập và quyết định quyền:** tài khoản, hành động, đích, thời điểm ghi nhận, thành công/thất bại, phạm vi và mã tương quan.

Provenance có thể được tham khảo để biểu diễn nguồn gốc của một phiên bản; AuditEvent giúp tham khảo dấu vết sự kiện và quyết định truy cập. Chúng có phần giao nhau nhưng không thay cho nhau, không thay chứng từ tài chính và cũng không tự chứng minh số tờ giấy thực tế. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Đối với một quyết định tái cấp, người rà soát phải trả lời được:

- Đối tượng nào đã có trước và bản dữ liệu nào được chọn?
- Công việc trước đã được chấp nhận bao nhiêu lần, nhận lại thông điệp bao nhiêu lần?
- Đã biết đầu ra hay chưa, căn cứ từ đâu và tại mốc nào?
- Ai duyệt cấp B, bản A bị xử lý trong phạm vi nào?
- Bản B được đối chiếu theo dữ liệu, biểu mẫu và quyền nào?
- Bản ghi, yêu cầu nguồn, kết quả hoặc phí có tăng ngoài căn cứ không?

Mốc xảy ra ở nguồn và mốc hệ thống nhận thông tin có thể khác nhau. Báo cáo 09:03 không được sửa lại thành “đã biết A hỏng” chỉ vì kết luận ấy đến 09:05. Có thể lập ảnh chụp mới hoặc bổ sung sự kiện liên kết; vẫn giữ khả năng giải thích quyết định tại từng mốc.

## 13. Viện phí: tính theo căn cứ dịch vụ, không theo số tờ giấy

### 13.1. Sổ nghĩa vụ của ca chính

Đây là mô hình tài chính học tập cho hai dịch vụ trừu tượng của lớp quản trị dữ liệu, không phải biểu phí xét nghiệm, quyền lợi bảo hiểm thực tế hoặc hướng dẫn kế toán triển khai.

| Yêu cầu | Phí đã được xác nhận trong ca | Người bệnh chịu | Bên chi trả giả lập chịu | Người bệnh đã nộp | Bên chi trả đã trả |
|---|---:|---:|---:|---:|---:|
| `YC-P41` | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| `YC-P42` | 200.000 | 80.000 | 120.000 | 80.000 | 0 |
| **Tổng** | **500.000** | **200.000** | **300.000** | **200.000** | **0** |

Giả định trách nhiệm của bên chi trả đã được xác nhận bởi nguồn có quyền; không dùng phản hồi quyền lợi dự kiến làm bằng chứng đã trả. Ca quy định không có khoản thu cho in lần đầu hoặc tái cấp. Vì vậy ba công việc in vẫn đi cùng phí 500.000, không phải 700.000 hoặc 800.000.

Đối chiếu tại 09:10: **500.000 = 200.000 thu ròng + 300.000 còn phải thu bên chi trả**. Không phát sinh khoản hoàn chỉ vì A bị vô hiệu hóa, vì đây là bản giấy bị thay trong ca chứ không phải quyết định hủy dịch vụ.

Nếu một tình huống khác có phí hành chính riêng, nó phải có căn cứ được duyệt và chứng từ riêng. Không thể lấy tên “in lại” làm căn cứ tự thu. Quyền yêu cầu in và quyền quyết định khoản phí cũng phải tách biệt.

### 13.2. Nhánh hủy độc lập, không cộng vào ca chính

Bắt đầu lại từ sổ tiền ở trên. Trong **nhánh thay thế H-04**, sau một quyết định có thẩm quyền đã được cung cấp, toàn bộ `YC-P42` được hủy hợp lệ; giả định không có phí hủy. Đây là đầu vào của bài tập, không do lỗi bản in hay số lần in suy ra.

- Giữ dòng phí gốc 200.000 và lập điều chỉnh -200.000 có tham chiếu.
- Nghĩa vụ người bệnh giảm 80.000, nghĩa vụ bên chi trả giảm 120.000.
- Người bệnh đã nộp 200.000 trong khi nghĩa vụ hiện hành chỉ 120.000, nên có 80.000 cần được phê duyệt/xử lý hoàn theo ca.
- Bên chi trả chưa nộp, nên giảm phải thu 120.000; không gọi đó là tiền hoàn cho bên chi trả.
- Việc hủy `YC-P42` có thể yêu cầu rà lại hiệu lực bản cấp liên quan; tác vụ này vẫn khác với lập chứng từ hoàn.

| Mốc tài chính của nhánh H-04 | Phí ròng | Tiền cơ sở đang giữ | Phải thu bên chi trả | Phải hoàn người nộp |
|---|---:|---:|---:|---:|
| Sau giảm nghĩa vụ, trước hoàn thành công | 300.000 | 200.000 | 180.000 | 80.000 |
| Sau chứng từ hoàn 80.000 đã xác nhận thành công | 300.000 | 120.000 | 180.000 | 0 |

Trước hoàn: **300.000 = 200.000 + 180.000 − 80.000**. Sau hoàn: **300.000 = 120.000 + 180.000**. Một mã yêu cầu hoàn không làm tiền cơ sở đang giữ giảm; phải có bằng chứng giao dịch thành công. Lỗi in, thu hồi thẻ, giảm phí và chi hoàn là bốn việc không được nhập thành một trạng thái.

## 14. Ngoại lệ cần thiết kế trước

| Tình huống | Kết quả nghiệp vụ cần thể hiện | Chủ hoặc bằng chứng còn cần |
|---|---|---|
| Người dùng bấm lại sau mất phản hồi | Tìm công việc gốc; không tạo thêm `MG`; nếu chưa rõ đầu ra thì giữ việc đối soát | Điều phối, mã hành động/công việc, nguồn phản hồi |
| Cùng mã hành động nhưng khác phiên bản nguồn | Báo xung đột và giữ nội dung đã chấp nhận | Người có quyền yêu cầu thay đổi, bản trước/sau |
| Bản cũ chưa biết vị trí | Không báo đã thu hồi vật lý; xử lý ngoại lệ theo phạm vi chính sách | Người được giao xác minh, quyết định và mốc rà soát |
| Hai người đồng thời yêu cầu tái cấp | Chỉ một chuyển hiệu lực được chấp nhận theo chính sách một bản của ca; người còn lại thấy trạng thái cập nhật | Phiên bản bản cấp và dấu vết hai đề nghị |
| Một lô có một dòng chưa rõ kết quả | Theo dõi từng dòng; không tái cấp tất cả dòng thành công | Mã dòng, công việc tương ứng, trạng thái từng đầu ra |
| Thông tin nguồn sửa trong khi công việc đang chờ | Đánh giá ảnh hưởng, ngăn phát hành dựa trên bản không còn phù hợp theo quyết định | Quản trị dữ liệu và người có quyền phát hành |
| Quét/nhập được mã đối tượng nhưng thiếu mã bản cấp | Chưa kết luận bản giấy nào; mở đối chiếu phù hợp | Nguồn nhận diện bản, không đoán A/B |
| Nơi theo dõi nhận xác nhận thành công muộn sau khi mở ngoại lệ | Nối về công việc cũ, cập nhật kết luận có mốc; kiểm tra tác động tới tái cấp nếu đã xảy ra | Bằng chứng nguồn và lịch sử quyết định |
| Yêu cầu đổi mã hồ sơ chỉ để in được | Từ chối sửa bằng đường in; mở xác minh định danh riêng | Quản trị hồ sơ, quyết định sửa có quyền |
| Bên nhận chỉ xác nhận đã nhận tệp | Không coi đã đối chiếu bản cấp hoặc đã nhận trách nhiệm chuyên môn | Xác nhận đúng phạm vi và đúng phiên bản |

Thời hạn xem lại là mục tiêu hành chính của ví dụ, không được tự biến thành căn cứ chuyên môn. Khi quá hạn, giữ chủ và escalations nội bộ theo chính sách giả lập; không xóa ngoại lệ hoặc tự công nhận đầu ra.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nghiệp vụ | Hướng sửa yêu cầu |
|---|---|---|
| Hàm tạo mã được mô tả như bước bắt buộc của mọi lần in | In lại sinh đối tượng mới, chia tách chỉ định và kết quả | Tách tạo đối tượng khỏi yêu cầu in cho đối tượng đã tồn tại |
| Dùng cùng mã cho đối tượng và công việc in | Không phân biệt một đối tượng nhiều lần cấp với nhiều đối tượng | Từ điển định danh riêng và quan hệ truy vết rõ |
| Mất phản hồi được ghi thành thất bại chắc chắn | Cho phép cấp thêm khi đầu ra trước có thể đã tồn tại | Trạng thái chưa rõ, tra công việc gốc, có chủ đối soát |
| Chống trùng bằng cách cấm in lại cùng mã | Tái cấp có thẩm quyền cũng bị chặn, người dùng tìm đường vòng | Phân biệt gửi lặp cùng hành động với tái cấp có lý do/phê duyệt |
| Thu hồi bản giấy bằng xóa `MG` | Mất đối tượng nguồn và đứt lịch sử kết quả/tiền | Trạng thái bản cấp riêng; giữ đối tượng và quan hệ lịch sử |
| Đổi biểu mẫu làm như dữ liệu nguồn đã sửa | Không tái dựng được bản nào đã được duyệt hoặc phát hành | Ghi riêng phiên bản dữ liệu và biểu mẫu |
| Đếm bản in thành số dịch vụ | Báo cáo sản lượng và viện phí tăng giả | Tổng hợp từng sổ theo khóa nghiệp vụ đúng, không theo số dòng nối |
| Một cờ “đã in” bao trùm cả quyền và đầu ra | Thành công kỹ thuật bị coi là dữ liệu đúng, bản hiệu lực và sự kiện hoàn tất | Tách các trục, nêu bằng chứng cho mỗi kết luận |
| Không ghi phạm vi thu hồi | Người dùng nghĩ bản sao ngoài quan sát đã hết tồn tại | Hiện giới hạn biết được, phần còn theo dõi và người chịu trách nhiệm |
| Nhật ký chỉ lưu số lần bấm | Không biết lần nào tạo công việc, lần nào chỉ gửi lại | Gắn hành động, công việc, bản cấp, phiên bản, người và kết quả |

## 15. Bộ yêu cầu và tiêu chí nghiệm thu của ca học tập

Các tiêu chí sau kiểm thử dữ liệu giả lập, không yêu cầu thao tác trên hệ thống hoặc đối tượng thật.

| Mã | Dữ kiện/đầu vào | Kết quả cần quan sát |
|---|---|---|
| AC-01 | `MG-P41` đã tồn tại; người có quyền gửi `IR-P41` lần đầu | Một `PJ-P41` liên kết đúng `MG-P41/v3`; không sinh `MG` khác |
| AC-02 | `IR-P41` đã chấp nhận, cùng mã và nội dung được gửi lại | Trả cùng công việc; lưu lần gửi lại; số bản ghi nghiệp vụ vẫn hai trong ca |
| AC-03 | `IR-P41` được gửi lại nhưng đổi từ v3 sang v4 | Phản hồi xung đột, không sửa công việc đã chấp nhận hoặc phát hành âm thầm bản khác |
| AC-04 | Đầu ra `PJ-P41` chưa rõ | Hiện chưa rõ và chủ việc; không ghi “không có đầu ra” chỉ vì hết thời gian phản hồi |
| AC-05 | Bản A đã được xác minh và vô hiệu hóa, có `DUYET-P04-01` | Tạo công việc tái cấp B trên cùng `MG-P41`, lưu quan hệ A→B và căn cứ |
| AC-06 | B mới được giao xử lý, chưa có đối chiếu đầu ra | Không báo B đã được xác nhận đầy đủ; không biến mốc gửi thành mốc đối chiếu |
| AC-07 | Ca hoàn thành tại 09:10 | Hai bản ghi, ba công việc, bốn lần gửi, ba bản giấy lịch sử, hai bản hiệu lực; đúng đơn vị từng số |
| AC-08 | Người chỉ có quyền xem yêu cầu in hoặc duyệt tái cấp | Từ chối hành động vượt quyền; bản hiện hành không đổi; có dấu vết phù hợp |
| AC-09 | Nguồn chuyển v3→v4 sau khi B đã phát hành | Giữ ảnh chụp công việc B/v3; tạo việc đánh giá ảnh hưởng và quyết định bản cấp, không ghi đè lịch sử |
| AC-10 | Chỉ có `MG-P41`, không biết mã bản cấp | Chưa kết luận là A hay B; đưa vào đối chiếu, không chấp nhận bản lịch sử bằng suy đoán |
| AC-11 | Chốt viện phí ca chính sau ba công việc in | Phí 500.000, thu ròng 200.000, phải thu 300.000; không thu thêm vì in lại |
| AC-12 | Nhánh H-04 mới duyệt hoàn 80.000, chưa xác nhận giao dịch | Tiền còn giữ 200.000, phải hoàn 80.000; không báo đã chi; các sổ bản cấp và đối tượng vẫn độc lập |

Sản phẩm BA nên kèm từ điển định danh, bảng chuyển trạng thái và chủ việc, sổ đối tượng, sổ công việc/bản cấp, bảng đối soát tiền và danh mục ngoại lệ. Người kiểm thử phải truy từ một dòng báo cáo về căn cứ, không chỉ nhìn số tổng bằng nhau.

## Bài thực hành

Mỗi bài bắt đầu từ dữ kiện riêng, không cộng số hoặc trạng thái sang ca chính và không cộng dồn các bài với nhau.

### Bài A: Mất phản hồi nhưng chưa biết đầu ra

Một bản ghi `MG-A` đã có trước. `IR-A` cùng v2 được tiếp nhận thành `PJ-A`. Người dùng gửi lại cùng `IR-A` ba lần vì chưa có phản hồi; hệ thống xác nhận tổng cộng bốn lần nhận yêu cầu nhưng chỉ có một công việc. Chưa có nguồn nào xác nhận đầu ra.

Hãy lập bảng số đối tượng, công việc, lần gửi và số bản giấy được biết. Viết một thông báo tránh hai hiểu nhầm: “chắc chắn chưa in” và “đã có bốn bản”. Chỉ rõ người theo dõi và dữ kiện cần có trước khi quyết định tái cấp.

### Bài B: Hai đề nghị tái cấp cùng lúc

Theo chính sách một bản hiệu lực trong ca, `CP-B-1` thuộc `MG-B/v5` đang hiệu lực ở phiên bản sổ cấp 7. Hai nhân viên cùng đề nghị thay bản này bằng `CP-B-2` và `CP-B-3`, đều nhìn phiên bản 7. Chỉ quyết định cho B-2 được chấp nhận và sổ cấp đã chuyển sang phiên bản 8; chưa có xác nhận đầu ra B-2. B-3 đến sau nhưng vẫn mang phiên bản 7. Trong dữ kiện bài này, quyết định đã vô hiệu hóa B-1 trong sổ; B-2 còn chờ đối chiếu, chưa đủ điều kiện hiệu lực. Bản lịch sử B-1 không bị xóa.

Mô tả kết quả của B-3, trạng thái được phép công bố cho B-2 và số bản ghi nghiệp vụ. Viết ba điều kiện kiểm tra giữ lịch sử B-1, không tự báo B-2 đã được đối chiếu và không tạo thêm bản hiệu lực từ đề nghị cũ.

### Bài C: Đổi phiên bản không phải tạo lại lịch sử

`MG-C` có dữ liệu v1 và biểu mẫu t1. Bản `CP-C-1` đã phát hành theo v1/t1. Quản trị dữ liệu sau đó duyệt v2 để sửa liên kết hành chính; người phụ trách đang đánh giá ảnh hưởng tới bản cũ. Một nhân viên muốn sửa lịch sử công việc cũ thành v2 rồi in lại ngay trên biểu mẫu t2 mới xuất hiện nhưng chưa được duyệt cho phạm vi của họ.

Chỉ ra ba quyết định khác nhau cần tách. Lập danh sách bằng chứng phải giữ, vai trò cần xử lý và kết luận nào chưa được phép đưa ra. Không giả định nội dung v2 hay t2 đã được mọi người chấp nhận.

### Bài D: Số lần in không quyết định khoản hoàn

Một ca độc lập có hai dịch vụ giả lập X 400.000 và Y 100.000. Nghĩa vụ người nộp tương ứng 160.000 và 40.000; bên chi trả chịu 240.000 và 60.000 nhưng chưa nộp. Người nộp đã trả đủ 200.000. X có ba công việc in lịch sử, Y có một công việc, không có phí in riêng.

Theo quyết định có thẩm quyền đã được cung cấp, Y được hủy toàn bộ và không có phí hủy. Điều chỉnh phí/giảm nghĩa vụ đã ghi hợp lệ; khoản hoàn 40.000 mới được duyệt, chưa có giao dịch thành công.

Tính phí ròng, tiền còn giữ, phải thu bên chi trả và phải hoàn; đối chiếu trước/sau hoàn. Giải thích vì sao không lấy bốn công việc in làm bốn dịch vụ và vì sao bên chi trả không nhận 60.000 tiền hoàn trong dữ kiện này.

Gợi ý hướng làm: xác định khóa của từng sổ trước khi đếm; dùng “chưa biết” khi thiếu căn cứ; tách ảnh chụp lịch sử khỏi bản hiện hành; tính nghĩa vụ, tiền nhận và tiền hoàn riêng. Mọi quyết định thay bản cấp hoặc sửa nguồn đều cần đúng vai trò, phạm vi và phiên bản.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành A–D</summary>

**Bài A.** Bảng cần ghi một `MG-A`, một `PJ-A`, bốn lần nhận/gửi và **chưa biết số bản giấy thực tồn tại**. Số bản đã được xác nhận có thể ghi 0 với tên cột đúng phạm vi, nhưng không đổi thành “chắc chắn không có bản”. Thông báo mẫu: “IR-A đã được chấp nhận thành PJ-A; bốn lần nhận thuộc cùng hành động. Đầu ra chưa được xác minh; điều phối được phân công tiếp tục đối soát.” Cần người theo dõi cụ thể theo ca, nguồn phản hồi của `PJ-A`, mã bản dự kiến/thực tế, đích/v2, thời điểm và kết luận có quyền. Không tự tạo hành động mới để vượt trạng thái chưa rõ; chưa có căn cứ cho quyết định tái cấp.

**Bài B.** B-3 phải nhận phản hồi xung đột phiên bản: sổ đã từ 7 sang 8, nên không thể dùng căn cứ cũ để cấp thêm. B-2 đang chờ xác minh/đối chiếu đầu ra, không phải bản đã hiệu lực; một `MG-B` vẫn là một bản ghi nghiệp vụ. Theo dữ kiện bổ sung, B-1 đã vô hiệu hóa trong sổ và B-2 chưa hiệu lực, nên số bản hiệu lực tạm thời bằng 0; chưa được suy rằng số bản giấy ngoài hệ thống bằng 0.

- Given B-1 đã được thay trong sổ, When tra lịch sử, Then vẫn thấy bản v5, quyết định vô hiệu hóa, quan hệ tới B-2 và thời điểm, không xóa B-1.
- Given B-2 chưa có đối chiếu, When xuất báo cáo, Then ghi chờ đối chiếu có chủ và chưa công bố hiệu lực; chấp thuận đề nghị chưa đủ chứng minh đầu ra.
- Given B-3 gửi sổ phiên bản 7, When sổ hiện hành là 8, Then từ chối áp dụng căn cứ cũ và trả trạng thái cập nhật theo quyền, không thêm bản hiệu lực. Muốn đề xuất lại phải xem căn cứ hiện hành và đi đúng luồng, không tự ghi đè.

**Bài C.** Tách ba quyết định: sửa dữ liệu v1→v2; đánh giá hiệu lực/ảnh hưởng của `CP-C-1`; phê duyệt sử dụng t2 và phát hành/tái cấp theo phạm vi. Quyết định thứ nhất đã được nêu nhưng không chứng minh hai việc còn lại đã xong. Giữ ảnh chụp v1/t1, mã công việc và bản cấp cũ, quyết định v2, nguồn/người/thời điểm/lý do, hồ sơ đánh giá ảnh hưởng và phiên bản biểu mẫu được phép. Quản trị dữ liệu xử lý nguồn; người được giao quản lý bản cấp đánh giá bản cũ; người có thẩm quyền biểu mẫu/phát hành duyệt phạm vi t2. Chưa được nói C-1 đã dùng v2, t2 đã được phép hay cần tạo một `MG` khác. Không sửa lịch sử; nếu có tái cấp hợp lệ thì tạo công việc riêng trên cùng `MG-C` với các căn cứ mới.

**Bài D.** Chỉ X còn nghĩa vụ: phí ròng **400.000**, người nộp chịu **160.000**, bên chi trả chịu **240.000**. Giảm Y 100.000 không có nghĩa chi hoàn 100.000, vì 60.000 là phần chưa nhận của bên chi trả.

| Mốc của bài D | Phí ròng | Tiền còn giữ | Phải thu bên chi trả | Phải hoàn người nộp | Tiền đã hoàn |
|---|---:|---:|---:|---:|---:|
| Đã điều chỉnh, mới duyệt hoàn | 400.000 | 200.000 | 240.000 | 40.000 | 0 |
| Sau chứng từ hoàn thành công | 400.000 | 160.000 | 240.000 | 0 | 40.000 |

Trước chi: **400.000 = 200.000 + 240.000 − 40.000**; sau chi: **400.000 = 160.000 + 240.000**. Bốn công việc in không đại diện bốn dịch vụ: chúng phải nối về X/Y và không có phí riêng. Bên chi trả đã nộp 0 nên không có 60.000 tiền hoàn; chỉ giảm nghĩa vụ/phải thu từ 300.000 về 240.000 bằng điều chỉnh có nguồn. Giữ chứng từ thu, điều chỉnh, duyệt và chi hoàn riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `MG`, mã hành động, công việc và bản cấp không được dùng chung một mã?
2. Cùng mã hành động nhưng nội dung chuyển từ v3 sang v4 có còn là gửi lặp hợp lệ không?
3. Tại sao “số bản đã xác nhận bằng 0” có thể cùng tồn tại với “chưa biết số bản thực có”?
4. Khi vô hiệu hóa một bản trong sổ, hệ thống đã chứng minh được và chưa chứng minh được điều gì?
5. Quyền xem nhật ký hoặc quyền in ban đầu có đủ để duyệt tái cấp hay sửa liên kết nguồn không?
6. Vì sao phiếu duyệt hoàn và xác nhận chi thành công cần được kiểm tra riêng, dù phí ròng đã giảm?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Mỗi mã nhận diện một phạm vi: đối tượng dữ liệu, ý định thao tác, công việc xử lý hoặc bản được cấp. Gộp mã làm nhiều lần gửi biến thành nhiều đối tượng, hoặc không truy được bản nào đã bị thay.
2. Không. Đó là xung đột nội dung trên khóa đã được chấp nhận. Phải giữ v3 của công việc cũ và chuyển yêu cầu thay đổi tới đúng quyền/phiên bản, không âm thầm coi v4 đã được thực hiện.
3. Cột đầu chỉ đếm bằng chứng đã có; cột sau nói giới hạn hiểu biết về đầu ra. Thiếu bằng chứng không chứng minh không có đầu ra, nên chưa đủ căn cứ tự cấp thêm.
4. Đã chứng minh quyết định và hiệu lực quản trị trong phạm vi sổ. Chưa chứng minh bản giấy đã được đối chiếu thu hồi hoặc mọi bản sao ngoài quan sát không còn tồn tại; phải có bằng chứng/ngoại lệ riêng.
5. Không. Quyền được đánh giá theo hành động, đối tượng, phạm vi và thời điểm. Đọc nhật ký không cấp quyền phát hành; in không cấp quyền sửa dữ liệu hoặc duyệt thay thế.
6. Giảm phí thay đổi nghĩa vụ; duyệt hoàn cho phép xử lý nhưng chưa chứng minh tiền đã ra. Nhánh H-04 trước chi còn giữ 200.000 và phải hoàn 80.000; chỉ sau chứng từ thành công mới còn 120.000, không dùng cùng một trạng thái cho cả hai mốc.

</details>

## Checklist trước khi xuất bản

- [ ] Từ điển phân biệt `MG`, yêu cầu nguồn, hành động, lần gửi, công việc, bản cấp và phiên bản.
- [ ] Mỗi bản cấp truy được đúng cơ sở, đối tượng, lượt, dữ liệu và biểu mẫu đã được phép.
- [ ] Quyền xem/in/duyệt/thu hồi/sửa nguồn được kiểm tra riêng tại lúc cam kết.
- [ ] Gửi lại cùng hành động và nội dung tìm về công việc cũ; khác nội dung trả xung đột, không ghi đè.
- [ ] Trạng thái chưa rõ đầu ra có chủ việc, căn cứ còn thiếu và mốc rà soát, không bị đổi thành thất bại chỉ vì quá hạn.
- [ ] Tái cấp có căn cứ, quan hệ cũ→mới và điểm hiệu lực; không tạo đối tượng nguồn khác ngầm.
- [ ] Đã giữ bản cũ và giới hạn thu hồi; không khẳng định mọi bản sao ngoài hệ thống đã biến mất.
- [ ] Ảnh chụp v3/biểu mẫu v2 của ca không bị viết thành v4 sau khi nguồn sửa.
- [ ] Báo cáo 09:10 đối chiếu đúng 2 bản ghi/3 công việc/4 lần gửi/3 bản lịch sử/2 bản hiệu lực, không cộng khác đơn vị.
- [ ] Tiền ca chính khớp 500.000 = 200.000 + 300.000; số công việc in không làm tăng phí.
- [ ] Nhánh H-04 độc lập: trước hoàn 300.000 = 200.000 + 180.000 − 80.000; chỉ sau chứng từ thành công mới ghi đã chi 80.000.
- [ ] Mọi bài tập, ví dụ và đầu ra chỉ dùng thẻ phi sinh học giả lập, không chứa dữ liệu thật hoặc hướng dẫn chuyên môn.

## Kết luận

Một lần in lại có thể là công việc mới nhưng vẫn thuộc cùng bản ghi nghiệp vụ. Giữ riêng mã đối tượng, mã hành động, công việc, bản cấp và phiên bản; đối soát cái biết được theo từng mốc; không dùng một tờ giấy mới để tạo thêm đối tượng, sự kiện chuyên môn hoặc nghĩa vụ thu tiền không có căn cứ.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu khái niệm dữ liệu và trách nhiệm. Chúng không quy định toàn bộ chính sách in, số bản hiệu lực, giá hoặc điều kiện tái cấp của ca học tập.

1. [HL7 FHIR R4: Resource Identity và Business Identifiers](https://hl7.org/fhir/R4/resource.html#identifiers): tham khảo sự khác nhau giữa định danh bản ghi và định danh nghiệp vụ qua các biểu diễn; không suy rằng mã công việc in là mã đối tượng.
2. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): tham khảo việc mô tả một công việc, tiến trình và bên chịu trách nhiệm; công việc in không thay cho sự kiện nghiệp vụ nguồn.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo dấu vết nguồn tạo/sửa của phiên bản dữ liệu và các tác nhân liên quan.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký sự kiện và kiểm soát truy cập; không dùng nhật ký làm bằng chứng thay cho xác nhận đầu ra hoặc chứng từ tiền.

