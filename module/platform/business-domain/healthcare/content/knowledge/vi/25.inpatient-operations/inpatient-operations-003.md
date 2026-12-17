# Phân biệt giường vật lý, suất giường và lần sử dụng giường

> **Trọng tâm bài học:** Tách tài sản giường, vị trí giường, suất công suất và lần sử dụng để đối chiếu đúng số lượng, thời đoạn và nguồn dữ liệu. **Nguyên tắc cốt lõi:** Mỗi lớp có định danh, hiệu lực và lịch sử riêng; chỉ ghi nhận kết quả hành chính đã được chấp thuận, không biến số dư trên sổ thành quyết định bố trí hay căn cứ tính viện phí.

## Mục tiêu học tập

- Phân loại đúng tài sản, vị trí, suất, giữ chỗ và lần sử dụng từ một bộ sổ giả lập.
- Mô tả được quan hệ có hiệu lực giữa tài sản, vị trí, suất và đợt lưu trú mà không gộp khóa định danh.
- Tính đúng công suất, sử dụng, giữ chỗ và số dư cam kết tại một mốc; đối chiếu suất-giờ trên một cửa sổ báo cáo.
- Phát hiện khoảng chồng, sự kiện truyền lại và sửa sai thiếu bằng chứng mà không tự thay đổi quyết định nguồn.
- Thiết kế tiêu chí nghiệm thu cho lịch sử phiên bản, giới hạn xuất dữ liệu và việc tách sổ sử dụng khỏi dòng viện phí.

## 1. Một chữ “giường”, ba đối tượng nghiệp vụ

Trong báo cáo nội trú, câu “khoa có ba giường” có thể nói về ba tài sản đang hiện diện, ba đơn vị công suất đã công bố hoặc ba bản ghi sử dụng đang mở. Ba nghĩa này không tương đương. Nếu hệ thống chỉ có một bảng `giuong` với cột `nguoi_benh_hien_tai`, việc thay đổi vị trí, tạm ngưng công suất hoặc sửa một bản ghi nhập sai có thể làm mất lịch sử và sai số liệu viện phí.

Bài này thuộc phạm vi **phân tích nghiệp vụ vận hành nội trú** của cơ sở y tế. Các quy tắc dưới đây chỉ quản lý tài nguyên, công suất và bản ghi lưu trú hành chính. Mọi mã, thời điểm, số lượng và số tiền đều là dữ liệu giả lập. Việc một bản ghi được mở, kết thúc hay thay đổi tham chiếu phải dựa trên quyết định đã được bộ phận có thẩm quyền chấp thuận. Hệ thống trong bài chỉ tiếp nhận mã quyết định và kết quả hành chính; không suy luận nội dung chuyên môn phía sau quyết định đó.

**Không dùng bài học để quyết định bố trí người bệnh, lựa chọn giường, đánh giá điều kiện tiếp nhận hay thời điểm đủ điều kiện kết thúc lưu trú.** Một số dư công suất trên màn hình không phải kết luận rằng một vị trí phù hợp hoặc được phép sử dụng cho một người bệnh cụ thể.

Sau bài học, người học cần phân loại được một dữ kiện vào đúng đối tượng; đọc được quan hệ giữa tài sản, công suất và lịch sử sử dụng; đối chiếu được số lượng theo thời điểm và khoảng thời gian mà không đồng nhất chúng với số người bệnh hay đơn vị thu tiền.

| Khái niệm | Câu hỏi nó trả lời | Định danh minh họa | Điều không thể suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Giường vật lý | Tài sản giường nào đang được quản lý? | `BED-A01` | Có bao nhiêu suất đang có hiệu lực; ai đang có bản ghi sử dụng |
| Suất giường | Trong một phạm vi và thời đoạn, có bao nhiêu đơn vị công suất được công bố theo cấu hình đã duyệt? | `CAP-01` | Tài sản nào luôn gắn với nó; có người bệnh thực tế; điều kiện chuyên môn phù hợp |
| Lần sử dụng giường | Đợt lưu trú nào được ghi nhận gắn với đơn vị công suất và tài nguyên trong khoảng nào? | `USE-001` | Số ngày được tính phí, số tiền bảo hiểm chịu, toàn bộ thời gian của đợt nội trú |

Trong bài, “suất giường” là **thuật ngữ mô hình hóa nội bộ** cho một đơn vị công suất. Tổ chức khác có thể dùng nghĩa khác, chẳng hạn đơn vị trong chỉ tiêu thống kê hay một quyền lợi theo hợp đồng. BA phải chốt định nghĩa trong từ điển nghiệp vụ trước khi hợp nhất dữ liệu; không coi tên trường giống nhau là cùng nghĩa.

## 2. Giường vật lý: tài sản không phải công suất

### 2.1. Định danh tài sản và định danh vị trí

Giường vật lý là đối tượng thuộc danh mục tài sản. Những thông tin hành chính thường cần gồm mã tài sản ổn định, mã kiểm kê, đơn vị quản lý, thời hạn hiệu lực và lịch sử thay đổi trạng thái tài sản.

Tuy nhiên, “giường số 01 phòng A” còn có thể là tên của một **vị trí giường** trong sơ đồ cơ sở. Một tài sản có thể được chuyển tới vị trí khác; vị trí có thể giữ nguyên tên khi tài sản được thay thế. Vì vậy:

- `bed_asset_id = BED-A01`: nhận diện tài sản vật lý.
- `bed_place_id = PLACE-A01`: nhận diện vị trí trong cấu trúc địa điểm.
- `asset_location_period`: lưu mối liên hệ giữa tài sản và vị trí theo thời gian.
- Tên hiển thị như “A-01” không được dùng thay khóa định danh cho cả hai đối tượng.

Ví dụ, một sự kiện tài sản được phê duyệt ghi nhận thay `BED-A01` bằng `BED-A05` tại `PLACE-A01`. Danh mục vị trí không cần đổi mã. Lịch sử sử dụng trước đó vẫn phải trả lời đúng tài sản nào được ghi nhận ở thời đoạn cũ, thay vì tra danh mục hiện tại rồi gán ngược `BED-A05` cho tất cả quá khứ.

Trong HL7 FHIR R4, `Location` mô tả địa điểm vật lý và có thể ở mức phòng hoặc giường. Đây là gợi ý để tách lớp **địa điểm** khỏi tài sản di động; không phải khẳng định một bản ghi `Location` mặc nhiên là bản ghi kiểm kê tài sản. [Tham khảo HL7 FHIR R4 Location](https://hl7.org/fhir/R4/location.html).

### 2.2. Tồn tại trong kiểm kê không đồng nghĩa được tính vào công suất

Một tài sản có thể vẫn tồn tại trong danh mục nhưng không nằm trong tập công suất của báo cáo đang xét. Ngược lại, một quyết định công suất có thể đã được công bố cho tương lai mà chưa xuất hiện trong ảnh chụp số liệu hiện tại.

Không nên tạo công thức:

```text
số tài sản giường đang quản lý = số suất giường có hiệu lực
```

Phải có nguồn dữ liệu riêng cho từng vế. Khi chênh lệch, báo cáo nêu lý do hành chính như “tài sản dự phòng chưa thuộc cấu hình công suất đã duyệt”, thay vì tự thêm suất giường để làm hai số bằng nhau.

## 3. Suất giường: công suất có phạm vi và thời hạn

### 3.1. Một đơn vị công suất không phải một tài sản mới

Trong mô hình minh họa, mỗi suất là một đơn vị công suất có thể được tham chiếu bởi các bản ghi sử dụng kế tiếp nhau. Hồ sơ suất cần làm rõ:

| Thuộc tính | Ý nghĩa nghiệp vụ |
|---|---|
| `capacity_unit_id` | Mã suất ổn định, không tái sử dụng cho một suất khác |
| `scope_id` | Phạm vi báo cáo: cơ sở, đơn vị hành chính hoặc nhóm công suất đã xác định |
| `effective_from`, `effective_to` | Khoảng hiệu lực của cấu hình công suất |
| `capacity_state_period` | Các khoảng được tính hoặc không được tính vào công suất vận hành của bài toán |
| `mapping_period` | Quan hệ theo thời gian với vị trí và tài sản, nếu hệ thống quản lý đến mức này |
| `decision_ref`, `version` | Bằng chứng phê duyệt và phiên bản cấu hình |

Ở ca học tập này, mỗi suất có một vị trí và một tài sản được ghi nhận tại cùng thời điểm, và một tài sản không đại diện cho hai suất đồng thời. Đây là **ràng buộc của mô hình ví dụ**, không phải tuyên bố mọi cơ sở y tế đều có cấu trúc như vậy. Nếu hệ thống nguồn chỉ cung cấp số tổng hợp của một nhóm, không được tự sinh các mã suất cá thể rồi coi chúng là dữ kiện thực tế.

Việc điều chỉnh công suất phải có hiệu lực từ thời điểm được duyệt và có lịch sử. Không sửa con số hiện tại rồi dùng nó cho tất cả kỳ báo cáo trước đó.

### 3.2. Công suất công bố, phần tạm không tính và phần đang được sử dụng

Để tránh nhập nhằng, bài này dùng ba lớp số liệu riêng:

1. **Công suất công bố:** số đơn vị thuộc cấu hình được duyệt trong phạm vi và thời đoạn.
2. **Công suất vận hành theo sổ hành chính:** phần công suất công bố sau khi loại các khoảng tạm không tính đã có quyết định hợp lệ.
3. **Sử dụng ghi nhận:** các khoảng sử dụng thực tế đã được xác nhận trong sổ hành chính, không bao gồm dự kiến hoặc giữ chỗ.

Các từ “công bố” và “vận hành” ở đây là định nghĩa của bộ dữ liệu giả lập, không đại diện cho chỉ tiêu pháp lý hay một mẫu báo cáo bắt buộc. Nếu triển khai thực tế, phải ghi rõ nguồn cấu hình, công thức, múi giờ, cách chốt kỳ và người sở hữu chỉ tiêu.

### 3.3. Giữ chỗ không phải lần sử dụng

Một bản ghi giữ chỗ hành chính chỉ ghi nhận cam kết trong khoảng đã xác định theo quyết định được duyệt. Nó có thể được giải phóng hoặc hết hạn mà không phát sinh lần sử dụng nào. Không tạo một lần sử dụng với giờ bắt đầu bằng giờ đặt lịch để làm cách giữ chỗ.

Tương tự, một lịch hẹn không đồng nghĩa có một suất giường, một hồ sơ nhập viện dự kiến không chứng minh đã bắt đầu sử dụng và một bản ghi sử dụng đã kết thúc không tự chứng minh tài nguyên được phép sử dụng tiếp. Các kết luận khác nhau phải có nguồn xác nhận riêng.

FHIR R4 `Slot` là khoảng thời gian trên lịch phục vụ đặt hẹn. Không dịch máy chữ “suất” thành `Slot` rồi mặc nhiên ánh xạ suất công suất nội trú sang tài nguyên đặt lịch này. [Tham khảo phạm vi HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html).

## 4. Lần sử dụng giường: một đoạn lịch sử của đợt lưu trú

### 4.1. Bản ghi sự kiện sử dụng, không phải hồ sơ người bệnh

Một lần sử dụng trong bài là đoạn thời gian được xác nhận, liên kết một đợt lưu trú với suất, vị trí và tài sản theo dữ kiện hành chính đã được chấp thuận. Bản ghi tối thiểu có:

```text
usage_id
stay_id
capacity_unit_id
bed_place_id
bed_asset_id
start_at
end_at hoặc đang mở
record_state
source_event_id
accepted_decision_ref
recorded_at
version và correction_ref nếu có
```

`accepted_decision_ref` chỉ là tham chiếu tới quyết định hợp lệ. Việc kiểm tra quyền gửi, chữ ký hoặc trạng thái phê duyệt là kiểm soát hành chính; không thay thế việc đánh giá nội dung chuyên môn của người có thẩm quyền.

Phân biệt các đối tượng quanh bản ghi này:

| Đối tượng | Vai trò | Quan hệ với lần sử dụng |
|---|---|---|
| Hồ sơ người bệnh | Định danh người được quản lý | Một người có thể có nhiều đợt lưu trú khác nhau |
| Lịch hẹn | Thông tin dự kiến và cam kết lịch | Không phải bằng chứng bắt đầu sử dụng |
| Lượt tiếp nhận/lượt khám | Đơn vị tương tác nghiệp vụ theo quy ước hệ thống | Có thể liên quan tới đợt nội trú nhưng không dùng chung khóa với lần sử dụng |
| Đợt lưu trú nội trú | Hồ sơ hành chính của một đợt | Có thể gồm nhiều đoạn sử dụng kế tiếp nhau |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu một dịch vụ cụ thể | Không thay cho bản ghi lưu trú hay bản ghi sử dụng |
| Kết quả dịch vụ | Đầu ra có phiên bản của dịch vụ | Đính chính kết quả không tự sửa lịch sử sử dụng |
| Dòng viện phí | Khoản phải thu theo chính sách đã duyệt | Có nguồn tính tiền và bên chịu riêng, không đồng nhất với số lần sử dụng |

Một đợt có hai đoạn sử dụng không có nghĩa có hai người bệnh hoặc hai lần nhập viện. Ngược lại, một tài sản có bốn đoạn sử dụng trong một ngày không có nghĩa có bốn người sử dụng đồng thời.

### 4.2. Thời điểm nghiệp vụ khác thời điểm nhập dữ liệu

Giả sử việc kết thúc `USE-001` được xác nhận có hiệu lực lúc 09:00 nhưng được hệ thống ghi nhận lúc 09:08:

- `end_at = 09:00`: mốc nghiệp vụ đã được chấp thuận.
- `recorded_at = 09:08`: lúc hệ thống nhận và lưu sự kiện.
- Báo cáo “sự việc theo dữ liệu hiện đã biết” và báo cáo “hệ thống biết gì vào 09:05” có thể khác nhau.

Nếu bản ghi chưa có giờ kết thúc, không tự điền giờ kết thúc bằng thời điểm dự kiến, thời điểm hết hẹn hoặc thời điểm thanh toán. Trong phép tính đến một mốc báo cáo, hệ thống có thể cắt khoảng đang mở tại mốc đó nhưng phải ghi rõ là thời lượng quan sát tạm thời, không phải sự kiện kết thúc đã được xác nhận.

Trong FHIR R4, `Encounter.location` có tham chiếu địa điểm, trạng thái và `period`. Đây là điểm tham khảo cho lịch sử địa điểm của một lượt tương tác; việc một đợt nội trú được biểu diễn bằng một hay nhiều `Encounter` vẫn phải thống nhất theo quy ước tích hợp. Nó không định nghĩa sẵn mô hình suất công suất nội bộ của bài này. [Tham khảo HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html).

## 5. Mô hình quan hệ cần giữ độc lập

```mermaid
flowchart LR
    P[Hồ sơ người bệnh] --> ST[Đợt lưu trú hành chính]
    ST --> U[Lần sử dụng có thời đoạn]
    U --> C[Suất công suất]
    U --> L[Vị trí giường]
    U --> B[Tài sản giường]
    C --> M[Ánh xạ công suất theo thời gian]
    M --> L
    M --> B
    D[Quyết định đã được chấp thuận] --> U
    D --> M
    U -. Tham chiếu nguồn khi áp dụng .-> F[Dòng viện phí riêng]
    ST --> S[Yêu cầu dịch vụ riêng]
    S --> R[Kết quả và phiên bản riêng]
```

Sơ đồ là mô hình khái niệm để truy vết, không phải sơ đồ hướng dẫn bố trí người bệnh. Chẳng hạn, thay đổi tài sản trong danh mục không cho phép tự thay các tham chiếu của một lần sử dụng đang mở. Hệ thống phải có sự kiện hành chính tương ứng và kiểm tra phiên bản, thay vì lấy trạng thái danh mục hiện tại làm bằng chứng rằng một thay đổi sử dụng đã diễn ra.

Các trục trạng thái cũng cần tách riêng:

| Trục | Ví dụ trạng thái nội bộ | Không được tự động suy ra |
|---|---|---|
| Tài sản | Đang quản lý, ngừng quản lý | Công suất đã tăng hoặc giảm |
| Suất | Có hiệu lực, tạm không tính, hết hiệu lực | Có người bệnh thực tế hay đủ điều kiện sử dụng |
| Giữ chỗ | Có hiệu lực, đã giải phóng, hết hạn | Đã bắt đầu sử dụng |
| Lần sử dụng | Đang mở, đã kết thúc, ghi nhận sai được thay thế | Hóa đơn đã thanh toán hoặc quyết định chuyên môn tiếp theo |
| Dòng viện phí | Dự thảo, đã ghi nhận, đã điều chỉnh | Trạng thái sử dụng hiện tại |

Đây là các trạng thái ví dụ, không phải bộ mã chuẩn FHIR. Một màn hình tổng quan có thể hiển thị nhiều trục, nhưng không nên gom chúng vào một nhãn “trống/đầy” duy nhất rồi làm mất nguồn gốc.

## 6. Ràng buộc đối chiếu dữ liệu

Các ràng buộc sau áp dụng cho **sổ hành chính giả lập**. Nếu phát hiện mâu thuẫn, hệ thống giữ nguyên chứng cứ, đánh dấu cần đối chiếu và chuyển người có thẩm quyền xử lý. Không tự chọn một tài nguyên khác hoặc tự tạo ra quyết định bố trí.

### 6.1. Khoảng thời gian và chống đếm trùng

Mọi khoảng được quy ước dạng `[bắt đầu, kết thúc)`: tính mốc bắt đầu, không tính mốc kết thúc. Hai bản ghi `[08:00, 09:00)` và `[09:00, 10:00)` không chồng thời gian chỉ vì chung mốc 09:00. Đây là quy ước tính dữ liệu, không khẳng định có thể sử dụng kế tiếp ngoài thực tế.

Hai khoảng `A`, `B` có giao nhau khi:

```text
A.start < B.end và B.start < A.end
```

Trong mô hình một suất chỉ có một lần sử dụng đồng thời, hai bản ghi hiện hành cùng suất có khoảng giao nhau là xung đột sổ. Cũng phải kiểm tra tài sản và vị trí: đổi mã suất không được dùng để che việc hai bản ghi đồng thời tham chiếu cùng tài sản đơn lẻ. Chỉ đối chiếu các phiên bản hiện hành hợp lệ; không đếm cả bản cũ đã được thay thế.

### 6.2. Hiệu lực và lịch sử

- Lần sử dụng phải tham chiếu đúng đợt lưu trú và khoảng hiệu lực của suất/ánh xạ tương ứng trong dữ liệu đã được xác nhận.
- Thay đổi cấu hình có hiệu lực hồi tố cần đi kèm danh sách bản ghi chịu ảnh hưởng. Không âm thầm viết lại công suất quá khứ để che xung đột.
- Trong mô hình này, một đợt lưu trú không có hai lần sử dụng cùng loại chồng nhau. Nếu dữ liệu nguồn ghi giữ chỗ hoặc hiện diện tại cấp phòng lẫn cấp giường, phải phân loại chúng riêng trước khi kiểm tra.
- Kết thúc sử dụng không tự tạo sự kiện “tăng công suất”. Suất vẫn là cùng suất; chỉ phần sử dụng trong thời gian thay đổi.
- Không xóa tài sản hoặc suất còn được lịch sử tham chiếu. Ngừng hiệu lực giữ nguyên khả năng truy vết.

### 6.3. Ghi nhận lặp và sửa sai

Sự kiện gửi lại cùng `source_event_id` và cùng nội dung phải được nhận diện là một lần truyền lại, không tạo `usage_id` mới. Cùng mã sự kiện nhưng khác nội dung là mâu thuẫn cần đối chiếu, không phải một phiên bản hợp lệ mặc định.

Khi một bản ghi sử dụng được xác nhận là nhập sai, giữ bản trước, lý do, người đề nghị, người phê duyệt, thời điểm sửa và liên kết phiên bản thay thế. Một sửa lỗi dữ liệu không được trình bày như một sự kiện di chuyển đã xảy ra. Nếu có hai người cùng sửa, phiên bản cũ phải bị phát hiện; hệ thống không dùng nguyên tắc “ai lưu sau thì thắng” để làm mất lịch sử.

## 7. Ví dụ hoàn chỉnh: bốn tài sản nhưng không phải bốn suất đang vận hành

### 7.1. Dữ kiện đầu vào đã được chấp thuận

Xét cửa sổ báo cáo từ **08:00 đến 12:00 ngày 15/06/2026, múi giờ UTC+07:00**, tại đơn vị hành chính `UNIT-A`. Ca này chỉ là đối chiếu sổ. Các sự kiện, ánh xạ, giữ chỗ và khoảng sử dụng dưới đây đã có quyết định hành chính được chấp thuận; không yêu cầu người học lựa chọn hoặc thay đổi tài nguyên cho người bệnh.

**Danh mục và công suất:**

| Tài sản | Vị trí ghi nhận | Suất | Khoảng công suất công bố | Khoảng tạm không tính vào công suất vận hành |
|---|---|---|---|---|
| `BED-A01` | `PLACE-A01` | `CAP-01` | `[08:00, 12:00)` | Không có |
| `BED-A02` | `PLACE-A02` | `CAP-02` | `[08:00, 12:00)` | Không có |
| `BED-A03` | `PLACE-A03` | `CAP-03` | `[08:00, 12:00)` | `[09:00, 10:00)`, quyết định `DEC-C03` |
| `BED-A04` | `PLACE-SPARE` | Không có trong cấu hình này | Không có | Không áp dụng |

`BED-A04` là tài sản dự phòng trong kiểm kê. Không có sự kiện công bố công suất cho tài sản này trong cửa sổ báo cáo. Các ánh xạ trong ba dòng đầu giữ nguyên suốt cửa sổ.

**Lịch sử sử dụng đã xác nhận:**

| Lần sử dụng | Đợt lưu trú | Suất | Tài sản | Khoảng sử dụng | Tham chiếu quyết định |
|---|---|---|---|---|---|
| `USE-001` | `ST-101` | `CAP-01` | `BED-A01` | `[08:00, 09:00)` | `DEC-U01` |
| `USE-002` | `ST-102` | `CAP-01` | `BED-A01` | `[09:30, 11:00)` | `DEC-U02` |
| `USE-003` | `ST-103` | `CAP-02` | `BED-A02` | `[08:30, 10:30)` | `DEC-U03` |
| `USE-004` | `ST-104` | `CAP-03` | `BED-A03` | `[10:00, 12:00)` | `DEC-U04` |

Ngoài ra, sổ giữ chỗ có `HOLD-01` đối với `CAP-01`, khoảng `[09:00, 09:30)`, tham chiếu `DEC-H01`. Nó không trùng khoảng sử dụng nào. Đây là bản ghi giữ chỗ riêng, không phải `USE-005`. Trong ca này, một giữ chỗ hiện hành tiêu thụ một đơn vị trong phép tính số dư cam kết hành chính.

### 7.2. Đối chiếu ảnh chụp tại ba thời điểm

Đặt:

- `K(t)`: số suất thuộc công suất vận hành tại `t`.
- `O(t)`: số suất có bản ghi sử dụng hiện hành tại `t`.
- `H(t)`: số suất có giữ chỗ hiện hành nhưng chưa có sử dụng tại `t`.
- `B(t) = K(t) - O(t) - H(t)`: số dư cam kết hành chính của mô hình này, chỉ tính sau khi kiểm tra không trùng đối tượng.

`B(t)` không phải danh sách tài nguyên đủ điều kiện bố trí. Nếu kết quả âm hoặc bản ghi sử dụng nằm ngoài công suất, đó là tín hiệu dữ liệu cần đối chiếu; không cắt về 0 để che lỗi.

| Thời điểm | Tài sản trong kiểm kê | Suất công bố | `K(t)` | `O(t)` | `H(t)` | `B(t)` |
|---|---:|---:|---:|---:|---:|---:|
| 09:15 | 4 | 3 | 2 | 1 | 1 | 0 |
| 10:15 | 4 | 3 | 3 | 3 | 0 | 0 |
| 11:15 | 4 | 3 | 3 | 1 | 0 | 2 |

Giải thích mốc 09:15: `CAP-03` đang trong khoảng tạm không tính; `USE-001` đã kết thúc; `USE-003` là lần sử dụng duy nhất đang có hiệu lực; `HOLD-01` còn hiệu lực. Do đó không thể lấy `4 tài sản - 1 lần sử dụng = 3 giường trống`.

Tại đúng 10:00, khoảng tạm không tính của `CAP-03` đã kết thúc và `USE-004` bắt đầu theo dữ kiện chấp thuận. Quy tắc nửa mở tránh đếm cả hai trạng thái tại cùng mốc. Nó không thay thế bất kỳ xác nhận thực tế hay thẩm quyền nào ngoài sổ.

### 7.3. Đối chiếu cả cửa sổ báo cáo

Số lần sử dụng trong cửa sổ là **4**. Số đợt lưu trú khác nhau trong bộ dữ liệu cũng là **4**, nhưng đây chỉ là sự trùng hợp của ca: nếu `ST-102` có hai đoạn kế tiếp, số lần sử dụng tăng mà số đợt không tăng.

Tổng thời lượng sử dụng được ghi nhận:

```text
USE-001 = 1 giờ
USE-002 = 1,5 giờ
USE-003 = 2 giờ
USE-004 = 2 giờ
Tổng = 6,5 suất-giờ sử dụng
```

Tổng công suất vận hành theo thời gian:

```text
CAP-01 = 4 suất-giờ
CAP-02 = 4 suất-giờ
CAP-03 = 3 suất-giờ
Tổng = 11 suất-giờ vận hành
Tỷ lệ sử dụng theo thời lượng của ca = 6,5 / 11 ≈ 59,09%
```

Không lấy `4 lần sử dụng / 3 suất` làm tỷ lệ chiếm dụng. Không lấy số tài sản dự phòng làm mẫu số của chỉ tiêu công suất vận hành. Nếu mẫu số bằng 0, báo “không xác định” kèm dữ kiện, không báo 0% hoặc 100% tùy ý.

Tỷ lệ 59,09% là **chỉ tiêu đối chiếu do bài định nghĩa**, không phải công thức tính ngày giường thanh toán hay một chuẩn báo cáo bắt buộc. Đơn vị suất-giờ dùng để kiểm tra thời đoạn, không được tự làm tròn thành ngày thu phí.

### 7.4. Một lỗi sổ cần phát hiện, không phải yêu cầu bố trí lại

Giả sử nguồn gửi thêm bản ghi `USE-X`, `ST-999`, `CAP-01`, `[10:00, 10:20)`. Nó giao với `USE-002` trên cùng suất và tài sản. Kết quả kiểm tra phải nêu rõ hai mã, khoảng xung đột và nguồn sự kiện; không tự chuyển `USE-X` sang `CAP-03` hoặc tài sản dự phòng.

Nếu một quyết định sửa sai hợp lệ xác nhận `USE-X` là bản nhập nhầm, bản này được đánh dấu không còn tham gia phép tính hiện hành với đầy đủ lịch sử. Nó không trở thành một lần sử dụng đã xảy ra rồi kết thúc, và không làm phát sinh khoản thu chỉ vì từng xuất hiện trong sổ.

### 7.5. Sản phẩm bàn giao và tiêu chí nghiệm thu đầu-cuối

**Luồng đối chiếu:** Nhận danh mục, cấu hình và sự kiện đã được chấp thuận → kiểm tra nguồn, quyền và phiên bản → kiểm tra hiệu lực, giao khoảng và sự kiện lặp → lập báo cáo theo thời điểm/cửa sổ → xuất phần dữ liệu được phép. Nếu có mâu thuẫn, giữ nguyên đầu vào và lập danh sách cần đối chiếu; không phát hành kết quả như thể bộ dữ liệu đã sạch. Bộ báo cáo cơ sở chỉ dùng bốn lần sử dụng đã xác nhận ở mục 7.1; `USE-X` là nhánh thử lỗi riêng, không được cộng vào 6,5 suất-giờ.

**Sản phẩm hoàn chỉnh:** Gói đối chiếu gồm bảng đầu vào ở mục 7.1, ba ảnh chụp ở mục 7.2, bảng thời lượng ở mục 7.3 và danh sách lỗi ở mục 7.4. Mỗi lần chạy ghi mã báo cáo, `UNIT-A`, cửa sổ `[08:00, 12:00)`, ngày 15/06/2026, múi giờ UTC+07:00, mốc dữ liệu đã biết, các phiên bản nguồn và phiên bản công thức. Nhờ đó, người rà soát phân biệt được số liệu thay đổi do sự kiện nhập muộn với số liệu thay đổi do công thức; bản xuất tổng hợp không cần chứa định danh người bệnh.

| Mã | Given — dữ kiện | When — phép kiểm tra | Then — kết quả phải thấy |
|---|---|---|---|
| AC-01 | Bộ cơ sở có 4 tài sản, 3 suất công bố, 4 lần sử dụng | Lập báo cáo kiểm kê/công suất/sử dụng | Giữ ba số ở ba cột riêng, không gọi chung là 4 giường đang vận hành |
| AC-02 | `CAP-03` tạm không tính và `HOLD-01` còn hiệu lực lúc 09:15 | Tính ảnh chụp | `K=2`, `O=1`, `H=1`, `B=0`; không tăng công suất từ tài sản dự phòng |
| AC-03 | Đến đúng 10:00, khoảng tạm không tính kết thúc và `USE-004` bắt đầu | Áp dụng quy ước nửa mở | `CAP-03` thuộc công suất, `USE-004` được tính đúng một lần; không đếm trạng thái cũ ở mốc kết thúc |
| AC-04 | Bộ cơ sở không có lỗi chưa xử lý | Tính toàn cửa sổ | 6,5 suất-giờ sử dụng, 11 suất-giờ vận hành, khoảng 59,09%; không đổi sang ngày tính phí |
| AC-05 | Nguồn truyền lại sự kiện của `USE-002` cùng mã và nội dung | Tiếp nhận lại | Giữ một lần sử dụng; lưu dấu tiếp nhận lặp, không nhân đôi thời lượng |
| AC-06 | Có `USE-X` như mục 7.4 | Đối chiếu giao khoảng | Ghi cặp `USE-X`/`USE-002` và khoảng `[10:00, 10:20)` vào lỗi; chưa kết luận báo cáo sạch, không tự đổi suất |
| AC-07 | Có quyết định sửa sai hợp lệ xác nhận `USE-X` nhập nhầm | Phát hành phiên bản đối chiếu mới | Lưu bản gốc và liên kết sửa; bản hiện hành không tính `USE-X`, không ghi một lần di chuyển hay phát sinh thu mới |
| AC-08 | Người dùng chỉ có quyền báo cáo tổng hợp `UNIT-A` | Yêu cầu xuất thêm định danh hoặc sửa giờ để khớp tiền | Từ chối phần vượt quyền, ghi nhật ký; không sửa sổ sử dụng hoặc sổ viện phí theo yêu cầu này |

**Các lựa chọn thiết kế cần giải thích:**

1. **Khóa riêng và ánh xạ có hiệu lực:** Nhờ đó, thay tài sản không làm viết lại lịch sử suất hoặc vị trí; báo cáo vẫn tái hiện được trạng thái quá khứ.
2. **Khoảng nửa mở và đơn vị suất-giờ:** Loại đếm trùng ở mốc nối tiếp, đồng thời tránh lấy số lần phát sinh chia cho số suất ở một thời điểm.
3. **Giữ chỗ tách sử dụng:** `HOLD-01` chỉ ảnh hưởng số dư cam kết đã định nghĩa, không làm tăng thời lượng sử dụng hay số đợt lưu trú.
4. **Nguồn quyết định và phiên bản bất biến:** Bằng chứng giải thích vì sao một bản ghi được tính hoặc bị loại; lỗi dữ liệu không bị che bằng tự đổi tài nguyên, xóa lịch sử hay sửa số tiền.

## 8. Ranh giới với viện phí và các luồng liên quan

### 8.1. Số lần sử dụng không phải số đơn vị phải thu

Một dòng viện phí cần nguồn chính sách tính tiền, phiên bản giá, đơn vị tính, bên chịu và căn cứ ghi nhận riêng. Dù có tham chiếu tới `stay_id` hoặc `usage_id`, nó không được lấy mặc định số lần sử dụng làm số ngày tính tiền. Thời điểm chốt hóa đơn cũng không được dùng để đóng lần sử dụng.

Ví dụ tài chính độc lập trong cùng đợt `ST-102`: dòng dịch vụ giả lập `CHG-09` có giá trị **600.000 đồng**, theo phân bổ đã được chấp thuận là người bệnh **240.000 đồng**, bên bảo hiểm giả lập **360.000 đồng**. Người bệnh đã nộp 240.000 đồng; bảo hiểm chưa trả. Khi đó giá trị dịch vụ ròng là 600.000 đồng, tiền đã nhận là 240.000 đồng và số dư phải thu còn 360.000 đồng, toàn bộ thuộc bên bảo hiểm giả lập. Các số này không được suy ra từ 1,5 giờ của `USE-002`.

Nếu có quyết định hợp lệ hủy toàn bộ `CHG-09` và hoàn đúng khoản người bệnh đã nộp, sổ phải có điều chỉnh giảm 600.000 đồng, xóa nghĩa vụ bằng chứng từ điều chỉnh tương ứng cho từng bên và ghi hoàn 240.000 đồng. Sau khi hoàn thành cả điều chỉnh lẫn chi hoàn: giá trị ròng 0, người bệnh chịu 0, bảo hiểm chịu 0, tiền thu ròng 0. Giữ chứng từ gốc và liên kết điều chỉnh; **không xóa `USE-002` để làm hóa đơn về 0**. Trước khi hoàn tiền thực sự được xác nhận, 240.000 đồng vẫn là khoản phải hoàn, không được ghi “đã hoàn”. Đây là tình huống kế toán mô phỏng, không phải quy định quyền lợi bảo hiểm ngoài thực tế.

### 8.2. Không dùng các nghiệp vụ khác để viết lại lịch sử sử dụng

| Tình huống liên quan | Cách giữ ranh giới dữ liệu |
|---|---|
| Hai lịch hẹn giả lập trùng nhau | Đối chiếu ở sổ lịch hẹn; không biến cả hai thành hai lần sử dụng trước khi có sự kiện xác nhận độc lập |
| Hồ sơ `PAT-A` và `PAT-B` được đề nghị gộp | Chỉ sau phê duyệt có kiểm toán mới cập nhật liên kết định danh theo quy tắc; giữ mã nguồn và lịch sử. Không gộp các đợt/lần sử dụng chỉ vì chúng cùng trỏ về một người |
| Dịch vụ đã thu tiền được hủy hợp lệ | Điều chỉnh dòng dịch vụ và chứng từ tiền; không coi hủy thu là hủy sự kiện sử dụng giường |
| Kết quả `RES-01/v1` được đính chính thành `v2` | Giữ bản gốc, lý do, phê duyệt và liên kết phiên bản. Không tự đổi giờ sử dụng, suất hoặc bên chịu phí theo nội dung kết quả |
| Đợt lưu trú đã kết thúc nhưng còn công nợ | Theo dõi công nợ ở sổ tài chính; không kéo dài lần sử dụng đến lúc nhận đủ tiền |

Các luồng này có thể dùng chung mã người bệnh hoặc đợt lưu trú để truy vết, nhưng không dùng chung vòng đời và không sửa chéo theo suy đoán.

## 9. Quyền truy cập và bằng chứng thay đổi

Màn hình tài nguyên không cần mặc định hiển thị toàn bộ hồ sơ người bệnh. Báo cáo công suất tổng hợp thường có thể làm việc bằng mã suất, khoảng thời gian và số tổng; quyền xem định danh chi tiết phải được xét riêng theo nhiệm vụ và phạm vi đơn vị.

| Vai trò nghiệp vụ giả lập | Dữ liệu cần cho nhiệm vụ | Giới hạn cần thể hiện |
|---|---|---|
| Quản trị tài sản | Mã tài sản, vị trí, lịch sử danh mục | Không vì quyền sửa tài sản mà có quyền xem kết quả hoặc sửa lần sử dụng |
| Quản trị cấu hình công suất | Suất, khoảng hiệu lực, quyết định công suất | Không tự phát hành quyết định bố trí hoặc mở bản ghi sử dụng |
| Nhân viên ghi nhận lưu trú | Đợt lưu trú và sự kiện hành chính được phép xử lý | Chỉ ghi theo quyết định hợp lệ; không ghi đè cấu hình và lịch sử đã chốt |
| Bộ phận viện phí | Tham chiếu dịch vụ, thời đoạn cần thiết, phân bổ bên chịu, chứng từ | Không sửa giờ sử dụng để khớp số tiền |
| Người đối chiếu/kiểm toán | Phiên bản, nguồn sự kiện, quyết định và nhật ký trong phạm vi được giao | Quyền đọc lịch sử không mặc định có quyền sửa hoặc xuất toàn bộ hồ sơ |

Mỗi thay đổi nhạy cảm cần lưu đối tượng, trước/sau, người hoặc hệ thống thực hiện, thời điểm nghiệp vụ, thời điểm ghi nhận, lý do và quyết định liên quan. Tách người đề nghị và người duyệt theo chính sách của cơ sở; không để một lần sửa không có dấu vết làm biến mất xung đột.

Khi xuất báo cáo ra ngoài phạm vi đơn vị, quyền xuất phải được kiểm tra riêng. Chỉ mang theo định danh người bệnh khi mục đích đã được phép thực sự cần đến, không vì sổ sử dụng có khóa `stay_id` mà công khai toàn bộ thông tin đợt lưu trú.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa ở mô hình nghiệp vụ |
|---|---|---|
| Một mã vừa là tài sản, vị trí và suất | Thay tài sản làm đổi nhầm lịch sử vị trí/công suất | Tách `BED-A01`, `PLACE-A01`, `CAP-01` và ánh xạ có hiệu lực; không thay khóa lịch sử bằng tên hiện tại |
| Cột `nguoi_benh_hien_tai` là nguồn lịch sử duy nhất | Ghi người mới làm mất người và thời đoạn trước | Lưu `USE-001`, `USE-002` thành hai đoạn riêng; ảnh chụp hiện tại chỉ được suy ra từ các đoạn hợp lệ |
| Tài sản dự phòng tự tăng mẫu số công suất | Báo cáo sử dụng bị giảm giả tạo | Loại `BED-A04` khỏi mẫu số 11 suất-giờ; vẫn báo 4 tài sản kiểm kê và 3 suất công bố ở cột riêng |
| Mỗi giữ chỗ được tính như sử dụng | Tăng khống thời lượng, sai số lượt | Giữ `HOLD-01` trong sổ cam kết và `H(t)`; không thêm vào bốn lần sử dụng hoặc 6,5 suất-giờ |
| Dùng thời điểm nhập thay thời điểm hiệu lực | Báo cáo theo ca bị lệch khi nhập muộn | Lưu `end_at=09:00`, `recorded_at=09:08`; gắn mốc dữ liệu đã biết vào báo cáo để giải thích chênh lệch |
| Gộp hồ sơ trùng kéo theo gộp mọi đợt | Mất các lần lưu trú độc lập, phát sinh chồng thời đoạn giả | Sau phê duyệt gộp `PAT-A`/`PAT-B`, giữ khóa đợt và nguồn cũ; đối chiếu riêng từng lần sử dụng |
| Hủy hóa đơn bằng cách xóa lần sử dụng | Mất chứng cứ hoạt động và sai công suất | Điều chỉnh `CHG-09` và chứng từ hoàn riêng; giữ `USE-002` nếu bản ghi sử dụng vẫn hợp lệ |
| Thấy số dư dương rồi tự phát quyết định | Nhầm số liệu hành chính thành kết luận chuyên môn | Gắn nhãn “số dư cam kết hành chính”; tại 11:15 báo `B=2` nhưng không đề xuất hoặc tự chọn tài nguyên |

## Bài thực hành

Bốn bài độc lập, đi từ phân loại đến kiểm tra báo cáo, xử lý ngoại lệ và thiết kế nghiệm thu. Chỉ đối chiếu dữ liệu giả lập; không quyết định bố trí hay đánh giá điều kiện chuyên môn.

### Bài tập 1: Phân loại dữ kiện

Xếp từng dữ kiện vào tài sản, vị trí, suất, giữ chỗ, lần sử dụng hoặc tài chính:

1. Mã kiểm kê `BED-A04` vẫn thuộc đơn vị nhưng không có trong cấu hình công suất.
2. `CAP-03` tạm không tính trong `[09:00, 10:00)` theo `DEC-C03`.
3. `PLACE-A01` giữ nguyên mã khi thay tài sản theo một sự kiện danh mục hợp lệ.
4. `ST-102` có đoạn sử dụng `[09:30, 11:00)` được xác nhận.
5. `HOLD-01` có hiệu lực đến trước 09:30.
6. Có yêu cầu hoàn 240.000 đồng nhưng chưa có xác nhận chi hoàn.

**Đầu ra:** Bảng sáu dòng gồm loại đối tượng, bằng chứng liên quan và một điều không được tự suy ra từ mỗi dữ kiện.

### Bài tập 2: Kiểm tra một đề xuất báo cáo

Một báo cáo ghi: “Có 4 giường, phát sinh 4 lần sử dụng, tỷ lệ sử dụng 100%; 6,5 giờ sử dụng tương đương số ngày cần thu tiền sau khi làm tròn”. Dựa vào ca ở mục 7, chỉ ra ít nhất ba chỗ đánh đồng đối tượng hoặc đơn vị. Viết lại các chỉ tiêu mà bộ dữ liệu thực sự đủ căn cứ để tính, không đề xuất bố trí hay thay đổi tài nguyên cho bất kỳ ai.

**Đầu ra:** Một đoạn sửa báo cáo và bảng tại mốc 09:15, kèm tử số, mẫu số, đơn vị của tỷ lệ theo cửa sổ. Không đưa `USE-X` của nhánh thử lỗi vào bộ cơ sở.

### Bài tập 3: Sửa sai và tiếp nhận lặp

Nguồn truyền lại sự kiện đã tạo `USE-002` với cùng `source_event_id` và cùng nội dung, vẫn tham chiếu quyết định `DEC-U02`. Sau đó một người dùng muốn sửa `USE-002` thành bắt đầu lúc 09:00 chỉ để khớp một dòng viện phí. Hãy nêu kết quả kiểm soát cho từng việc và chỉ ra loại bằng chứng cần có nếu thực sự tồn tại một sửa sai nghiệp vụ hợp lệ.

**Đầu ra:** Hai dòng xử lý “truyền lại/sửa giờ”, danh sách bằng chứng cần lưu và một kiểm tra xung đột phải chạy trước khi phát hành phiên bản báo cáo mới.

### Bài tập 4: Thiết kế gói nghiệm thu cho một bộ sổ mới

Bộ độc lập `UNIT-B`, ngày 16/06/2026 UTC+07:00, cửa sổ `[13:00, 15:00)` có hai tài sản `BED-B01`, `BED-B02` và hai suất công bố `CAP-B01`, `CAP-B02`. Mỗi suất ánh xạ cố định tới tài sản cùng số; `CAP-B02` tạm không tính trong toàn cửa sổ theo quyết định đã được chấp thuận. `USE-B1` dùng `CAP-B01` trong `[13:00, 14:00)`, `USE-B2` dùng cùng suất trong `[14:00, 15:00)`; không có giữ chỗ. Các bản ghi và quyết định đều hợp lệ. Sự kiện của `USE-B1` được truyền lại cùng mã, cùng nội dung. Tài khoản `REPORT-B` chỉ được đọc số tổng của `UNIT-B`, không được xem định danh hay sửa dữ liệu. Một lần chạy thử công thức riêng có mẫu số công suất bằng 0, không thay đổi dữ kiện của bộ `UNIT-B`.

**Đầu ra:** Thiết kế một mẫu báo cáo có phạm vi, mốc dữ liệu đã biết và phiên bản nguồn; tính `K/O/H/B` đúng 14:00, tổng suất-giờ và tỷ lệ. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ mốc nối tiếp, truyền lại, lần thử mẫu số 0 và yêu cầu xuất định danh vượt quyền. Không tạo quy tắc thu tiền hoặc quyết định sử dụng tài nguyên tiếp theo.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** Lần lượt là tài sản; suất/công suất; vị trí và ánh xạ tài sản; lần sử dụng; giữ chỗ; khoản phải hoàn ở tài chính. Bằng chứng tương ứng là bản kiểm kê; quyết định `DEC-C03` và hiệu lực; sự kiện ánh xạ; sự kiện sử dụng và `DEC-U02`; bản giữ chỗ `DEC-H01`; yêu cầu hoàn cùng trạng thái chứng từ. Không suy ra lần lượt: tăng công suất; thay đổi tài sản; đổi mã vị trí; số ngày tính phí; đã sử dụng; đã chi hoàn. Các kết luận này cần nguồn riêng vì thuộc các vòng đời khác nhau; yêu cầu hoàn chưa phải giao dịch hoàn tất.
2. **Bài 2:** Đoạn báo cáo sửa có thể là: “Cửa sổ 08:00–12:00 ngày 15/06/2026 UTC+07:00 có 4 tài sản kiểm kê, 3 suất công bố và 4 lần sử dụng phát sinh. Tổng sử dụng là 6,5 suất-giờ trên 11 suất-giờ vận hành, tỷ lệ riêng của ca khoảng 59,09%; không phải số ngày thu tiền”. Mốc 09:15 có `K=2`, `O=1`, `H=1`, `B=0`. Bốn tài sản không phải bốn suất vận hành, bốn lần phát sinh không phải bốn suất bị chiếm cùng lúc; giờ sử dụng không mặc nhiên là ngày tính phí. Tử số và mẫu số phải cùng cửa sổ và đơn vị suất-giờ nên kết luận 100% là sai; chỉ tiêu thời điểm phải ghi rõ mốc như bảng 7.2.
3. **Bài 3:** Lần truyền lại giữ nguyên `usage_id`, không nhân đôi bản ghi; yêu cầu sửa chỉ để khớp viện phí không được áp dụng. Nếu thực sự có quyết định sửa sai hợp lệ thì kiểm tra quyền xử lý, lưu người đề nghị/người duyệt, lý do, phiên bản gốc, bản trước/sau và nguồn; kiểm tra khoảng dự kiến `[09:00, 11:00)` sẽ giao với `HOLD-01` ở `[09:00, 09:30)`. Mọi xung đột với giữ chỗ hoặc cấu hình phải đưa ra đối chiếu, không tự xóa bản liên quan để hợp thức hóa sửa giờ.
4. **Bài 4:** Mẫu có `report_id`, phạm vi `UNIT-B`, cửa sổ/ngày/múi giờ như đề, mốc dữ liệu đã biết, phiên bản nguồn và phiên bản công thức. Lúc 14:00: `K=1`, `O=1` từ `USE-B2`, `H=0`, `B=0`; `USE-B1` đã hết khoảng nên không đếm hai lần. Tổng sử dụng là 2 suất-giờ; công suất vận hành là 2 suất-giờ từ `CAP-B01`, tỷ lệ 100% theo mô hình này, không hàm ý kết luận bố trí hay thu phí. Bốn tiêu chí mẫu:
   - Given hai đoạn kế tiếp đã xác nhận, When đối chiếu 14:00, Then chỉ `USE-B2` được tính, vì khoảng kết thúc không chứa mốc cuối.
   - Given sự kiện `USE-B1` được truyền lại nguyên vẹn, When tiếp nhận, Then vẫn hai lần sử dụng với tổng 2 suất-giờ, vì truyền lại không phải sự kiện mới.
   - Given lần thử công thức độc lập có mẫu số 0, When tính tỷ lệ, Then trả “không xác định” và dữ kiện kèm theo, không sửa báo cáo `UNIT-B` thành 0%.
   - Given `REPORT-B` chỉ có quyền tổng hợp, When yêu cầu xuất định danh hoặc sửa giờ, Then từ chối phần đó và ghi nhật ký; báo cáo tổng hợp được phép vẫn chỉ chứa phạm vi đã cấp.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao đổi tài sản ở một vị trí không được đổi ngược mọi lần sử dụng trong quá khứ?
2. Hai đoạn có chung mốc kết thúc/bắt đầu có luôn là xung đột sổ không? Điều đó có chứng minh được phép sử dụng kế tiếp không?
3. Số lần sử dụng bằng số đợt lưu trú trong một ca có chứng minh hai chỉ tiêu luôn bằng nhau không?
4. Khi hệ thống nhận bản kết thúc muộn, báo cáo theo thời điểm nghiệp vụ và báo cáo theo dữ liệu đã biết khác nhau vì đâu?
5. Cùng `source_event_id` nhưng nội dung khác có được coi là lần truyền lại an toàn hoặc tự ghi đè không?
6. Sau khi hủy `CHG-09`, vì sao “người bệnh không còn chịu phí” khác với “đã hoàn 240.000 đồng”, và điều này có làm mất `USE-002` không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không được gán cấu hình hiện tại cho quá khứ.** Ánh xạ tài sản–vị trí có hiệu lực theo thời gian; lần sử dụng phải giữ nguồn và tham chiếu đúng thời đoạn để truy vết được tài sản đã ghi nhận khi đó.
2. **Không nhất thiết xung đột sổ:** `[08:00, 09:00)` và `[09:00, 10:00)` không giao nhau trong quy ước này. Đây chỉ là kết quả đối chiếu dữ liệu, không phải chứng cứ về điều kiện chuyên môn hoặc quyền sử dụng kế tiếp.
3. **Không.** Một đợt có thể có nhiều đoạn sử dụng kế tiếp, nên tăng số lần sử dụng mà không tăng số đợt; sự bằng nhau trong bộ cơ sở chỉ là đặc điểm của bốn bản ghi.
4. **Do hai trục thời gian khác nhau.** Sự kiện có thể hiệu lực lúc 09:00 nhưng chỉ được biết lúc 09:08; báo cáo cần nêu rõ mốc dữ liệu đã biết và phiên bản nguồn, thay vì tự đổi mốc hiệu lực.
5. **Không.** Cùng mã nhưng khác nội dung là mâu thuẫn nguồn cần đối chiếu. Ghi đè sẽ làm mất bằng chứng; sửa sai hợp lệ cần quy trình phiên bản và phê duyệt riêng.
6. **Điều chỉnh nghĩa vụ và chi hoàn là hai sự kiện riêng.** Sau điều chỉnh, nghĩa vụ có thể đã về 0 nhưng vẫn còn khoản phải hoàn 240.000 đồng cho đến khi có xác nhận chi hoàn. `USE-002` hợp lệ vẫn được giữ vì lịch sử sử dụng không bị xóa theo hóa đơn.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được khóa tài sản, vị trí, suất, đợt lưu trú, giữ chỗ và lần sử dụng; không dùng tên hiển thị làm khóa chung.
- [ ] Mỗi ánh xạ/cấu hình có phạm vi, khoảng hiệu lực, nguồn quyết định đã chấp thuận và phiên bản.
- [ ] Cửa sổ, múi giờ, mốc dữ liệu đã biết và phiên bản công thức được ghi rõ trên báo cáo.
- [ ] Kiểm tra giao khoảng trên cùng suất, tài sản và vị trí; không đếm bản đã bị thay thế như bản hiện hành.
- [ ] Kiểm thử đúng mốc 09:30, 10:00 và mốc kết thúc cửa sổ theo quy ước nửa mở.
- [ ] Phân biệt số đếm thời điểm, số lần phát sinh và suất-giờ; không quy đổi thành ngày thu tiền.
- [ ] Giữ chỗ chỉ vào `H(t)` theo định nghĩa; tài sản dự phòng không tự tăng `K(t)` hoặc mẫu số thời lượng.
- [ ] Sự kiện truyền lại cùng mã/nội dung không tạo thêm lần sử dụng; cùng mã/khác nội dung được đánh dấu cần đối chiếu.
- [ ] Sửa sai giữ bản trước/sau, lý do, người thực hiện/người duyệt và nguồn; phát hiện phiên bản cũ khi sửa đồng thời.
- [ ] Báo rõ mẫu số 0, số dư âm hoặc sử dụng ngoài công suất; không ép số về 0 hoặc phát hành như báo cáo sạch.
- [ ] Kiểm tra riêng quyền đọc, sửa và xuất trong đúng đơn vị; bản tổng hợp không mặc định chứa định danh người bệnh.
- [ ] Điều chỉnh phí/hoàn tiền, gộp định danh và đính chính kết quả không tự sửa lịch sử sử dụng; không có quy tắc bố trí, chẩn đoán hay điều trị.

## Kết luận

Giường vật lý thuộc lớp tài sản; suất giường thuộc lớp công suất có hiệu lực; lần sử dụng là bản ghi thời đoạn gắn với một đợt lưu trú. Ba lớp phải liên kết để truy vết nhưng không thay thế nhau. Một mô hình tốt giải thích được vì sao số kiểm kê, số suất và số lần sử dụng khác nhau, đồng thời giữ độc lập lịch hẹn, định danh người bệnh, dịch vụ, kết quả và trách nhiệm thanh toán.

Các tài liệu FHIR được dẫn để tham khảo ranh giới dữ liệu trao đổi ở phiên bản R4. Các mã `CAP-*`, công thức số dư, trạng thái nội bộ và số liệu trong bài là thiết kế học tập, không phải quy định lâm sàng, chuẩn công suất bắt buộc hoặc chính sách thanh toán thực tế.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Location](https://hl7.org/fhir/R4/location.html): Tra mô hình địa điểm, cấu trúc vị trí và thông tin vận hành; dùng để phân biệt địa điểm giường với danh mục tài sản và suất công suất nội bộ.
2. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): Tra `Encounter.location`, tham chiếu địa điểm, trạng thái và `period`; tham khảo biểu diễn lịch sử địa điểm của một lượt tương tác, không coi đó là định nghĩa sẵn của `CAP-*`.
3. [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): Tra phạm vi khoảng thời gian trên lịch phục vụ đặt hẹn; kiểm chứng vì sao không ánh xạ suất công suất nội trú chỉ dựa trên từ “suất”.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra nguồn gốc, tác nhân và hoạt động tạo/sửa một phiên bản tài nguyên để tham khảo thiết kế liên kết sửa sai và truy vết nguồn.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra nhật ký sự kiện phục vụ kiểm toán và bảo mật; tham khảo bằng chứng về thao tác, chủ thể và kiểm soát quyền truy cập, không thay thế chính sách phân quyền của cơ sở.
