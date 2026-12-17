# Vị trí chờ khi sinh viên có nhiều nguyện vọng lớp

> **Trọng tâm bài học:** Phân biệt vị trí trong hàng chờ của từng lớp với thứ tự nguyện vọng của sinh viên, rồi phối hợp các lựa chọn để không giữ thừa suất. **Nguyên tắc cốt lõi:** Nguyện vọng chỉ chọn giữa những lớp mà sinh viên thực sự đến lượt và đủ điều kiện; mọi quyết định giữ, nhả hoặc xác nhận suất phải theo đúng cơ sở đào tạo, chương trình theo khóa và phiên bản chính sách.

## Mục tiêu học tập

- Tính riêng vị trí hàng chờ và vị trí trong các hồ sơ hiện đủ điều kiện từ trạng thái từng mục.
- Áp dụng thứ tự nguyện vọng mà không làm sinh viên vượt người đến trước trong hàng của lớp.
- Xác định kết quả phân bổ một lượt khi nhiều lớp thay thế cùng có suất và chỉ được giữ một lời mời.
- Kiểm chứng việc khóa, mở lại và đóng nguyện vọng khi xác nhận, từ chối, hết hạn hoặc hủy lớp.
- Thiết kế tiêu chí nghiệm thu cho tranh suất cuối, điều kiện học vụ thay đổi và xác nhận lặp.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một sinh viên muốn học một học phần nhưng có thể chấp nhận nhiều lớp học phần có lịch khác nhau. Sinh viên chọn lớp A là nguyện vọng 1, lớp B là nguyện vọng 2 để tăng khả năng được học. Khi cả hai lớp đều hết chỗ, hệ thống phải trả lời được:

- Sinh viên đứng ở đâu trong từng hàng chờ?
- Thứ tự nguyện vọng có làm thay đổi thứ tự phục vụ của lớp không?
- Nếu hai lớp cùng có chỗ, sinh viên nhận một hay hai lời mời?
- Nếu chỉ lớp nguyện vọng 2 có chỗ, sinh viên có được giữ vị trí ở lớp nguyện vọng 1 không?
- Khi từ chối, hết hạn hoặc xác nhận một lời mời, các nguyện vọng còn lại thay đổi thế nào?

Không thể dùng một con số “vị trí chờ của sinh viên” cho tất cả các lớp. Mỗi lớp có hàng chờ riêng; các nguyện vọng của cùng sinh viên lại cần một cơ chế phối hợp để tránh giữ thừa suất.

Phạm vi bài này là phân tích nghiệp vụ danh sách chờ trong quản lý đào tạo. Các quy tắc về điều kiện học, giữ suất và xác nhận được minh họa bằng chính sách giả định có phiên bản, không phải quy định chung cho mọi cơ sở đào tạo.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Học phần | Đơn vị nội dung đào tạo, ví dụ CSDL201, Cơ sở dữ liệu, 3 tín chỉ | Một lớp có lịch và sĩ số cụ thể |
| Lớp học phần | Một lần tổ chức học phần trong một kỳ, ví dụ CSDL201-A hoặc CSDL201-B | Bản thân học phần trong chương trình |
| Kỳ học | Phạm vi tổ chức lớp, đăng ký, lịch học và hạn xử lý | Khóa tuyển sinh của sinh viên |
| Chương trình áp dụng | Phiên bản chương trình gắn với khóa và lộ trình được phê duyệt cho sinh viên | Chương trình mới nhất đang công bố |
| Nhóm nguyện vọng thay thế | Các lựa chọn lớp mà sinh viên muốn nhận tối đa một lớp trong lần xử lý này | Một hàng chờ dùng chung cho mọi lớp |
| Mục chờ | Một nguyện vọng tham gia hàng chờ của một lớp cụ thể | Một lần đăng ký học phần đã thành công |
| Lời mời giữ suất | Quyền xác nhận một suất trong thời hạn được chính sách quy định | Kết quả đăng ký chính thức |
| Lần đăng ký học phần | Bản ghi sinh viên thực sự đăng ký học phần vào lớp trong kỳ, có trạng thái và lịch sử riêng | Mục chờ hoặc lần thi |
| Lần thi | Một lượt dự thi, thi lại hoặc hình thức đánh giá theo quy định áp dụng | Một nguyện vọng lớp hoặc một lần học lại |

Ví dụ, sinh viên từng đăng ký CSDL201 ở kỳ trước nhưng chưa đạt có thể xin học lại trong kỳ này. Lần đăng ký cũ vẫn được giữ trong lịch sử. Hai mục chờ A và B của kỳ mới không tạo thành hai lần học lại; chỉ khi xác nhận một suất mới hình thành lần đăng ký mới theo chính sách.

Nếu học phần có tổ hợp lý thuyết và thực hành, cần xác định lựa chọn là một lớp độc lập hay một tổ hợp lớp hợp lệ. Không áp dụng máy móc quy tắc “chỉ một lớp” để xóa thành phần thực hành bắt buộc. Các ví dụ dưới đây giả định mỗi lựa chọn đã là một tổ hợp hoàn chỉnh.

## 3. Chốt chính sách trước khi nói về vị trí

### 3.1. Bộ chính sách minh họa

Toàn bộ tình huống trong bài sử dụng cơ sở đào tạo giả định **Trường Đại học Minh Hải**, với:

- Kỳ học: HK1-2027-2028.
- Chương trình áp dụng cho khóa K2025: `CT-CNTT-K2025-v1.2`.
- Chính sách danh sách chờ: `MH-WL-v2.1`, áp dụng cho đợt đăng ký chính của kỳ này.
- Học phần: CSDL201, 3 tín chỉ; hai lớp thay thế A và B.
- Mỗi sinh viên có tối đa một nhóm nguyện vọng còn hiệu lực cho CSDL201 trong đợt này; nhóm có tối đa một lời mời đang giữ suất.
- Tối đa một lần đăng ký CSDL201 có hiệu lực trong kỳ này theo phạm vi chính sách minh họa.
- Ví dụ dùng suất chung, không có suất dành riêng theo ngành hoặc diện ưu tiên.

Đây là các giả định phục vụ học tập. Khi áp dụng cho một trường thật, phải thay bằng đúng văn bản, phạm vi, ngày hiệu lực và phiên bản mà trường ban hành.

### 3.2. Các quyết định của MH-WL-v2.1

| Câu hỏi | Quy tắc minh họa |
|---|---|
| Thứ tự phục vụ từng lớp | Theo số thứ tự vào hàng chờ của chính lớp đó; không dùng thứ tự nguyện vọng để chen hàng |
| Khi đổi ưu tiên A/B | Giữ thứ tự vào hàng của các mục chờ đã tồn tại |
| Khi thêm lớp mới | Mục chờ mới nhận thứ tự mới tại thời điểm vào hàng của lớp mới |
| Khi xóa rồi thêm lại một lớp | Tạo mục chờ mới ở cuối hàng hiện hành; không khôi phục số thứ tự cũ |
| Khi đang chưa đủ điều kiện | Giữ mục chờ nhưng tạm bỏ qua khi cấp suất, ghi rõ lý do; không giữ một suất trống vô thời hạn để đợi sinh viên này |
| Khi cùng đủ điều kiện được cấp ở nhiều lớp trong một lượt phân bổ | Chọn lớp có nguyện vọng cao nhất trong các lớp mà sinh viên thực sự đến lượt |
| Khi chỉ nguyện vọng thấp hơn đến lượt | Vẫn phát lời mời cho lớp đó; không đợi vô thời hạn nguyện vọng cao hơn |
| Khi có một lời mời | Giữ một suất ở lớp được mời và tạm khóa các mục chờ cùng nhóm ở lớp khác |
| Thời hạn lời mời | 12 giờ kể từ thời điểm tạo lời mời theo đồng hồ hệ thống |
| Khi xác nhận thành công | Tạo lần đăng ký mới và đóng toàn bộ mục chờ cùng nhóm |
| Khi từ chối hoặc hết hạn | Đóng mục được mời, nhả suất; các mục bị khóa cùng nhóm trở lại hàng theo thứ tự vào hàng ban đầu |
| Khi lớp nguyện vọng cao hơn có chỗ sau khi đã đăng ký lớp khác | Không tự nâng nguyện vọng; chuyển lớp là một nghiệp vụ riêng |

Quy tắc tạm khóa các lựa chọn khác là một đánh đổi: hạn chế giữ thừa suất và lời mời chồng chéo, nhưng sinh viên có thể bỏ lỡ một đợt phân bổ ở lớp khác khi đang giữ lời mời. Giao diện phải nói rõ điều này trước khi sinh viên tham gia.

Nếu trường chọn tự đăng ký thay vì gửi lời mời, hoặc cho phép giữ nhiều lời mời cùng lúc, cần một mô hình khác. Không trộn các hành vi của những phiên bản chính sách đó trong cùng một luồng.

## 4. Ba loại thứ tự cần hiển thị riêng

### 4.1. Thứ tự nguyện vọng

Thứ tự nguyện vọng do sinh viên chọn trong nhóm của mình:

```text
Nhóm G-LAN, học phần CSDL201, kỳ HK1-2027-2028
Nguyện vọng 1: lớp B
Nguyện vọng 2: lớp A
```

Con số 1 ở đây có nghĩa “Lan thích B hơn A”. Nó không có nghĩa Lan đứng đầu hàng B hoặc được ưu tiên hơn người chọn B làm nguyện vọng 2.

### 4.2. Vị trí trong hàng chờ của từng lớp

Trong MH-WL-v2.1, vị trí hiển thị tại một thời điểm được tính trên các mục đang ở trạng thái `WAITING` của chính lớp đó:

```text
vị_trí_chờ(e, t)
  = 1 + số mục WAITING đứng trước e trong hàng của cùng lớp tại thời điểm t
```

Điều kiện sử dụng công thức:

- Mục e cũng phải đang là `WAITING`.
- Thứ tự vào hàng là số thứ tự tăng được hệ thống cấp, không phải thời gian trên thiết bị sinh viên.
- Các mục đã đóng, đã nhận lời mời hoặc đang bị khóa do lời mời ở lớp khác không được tính.
- Các mục `WAITING` đang vướng điều kiện vẫn được tính trong vị trí hàng chờ, dù chúng có thể bị bỏ qua khi cấp suất.

Số thứ tự vào hàng là dữ liệu lịch sử ổn định; vị trí chờ là giá trị tính lại. Xóa một mục ở trước làm vị trí giảm. Một mục tạm khóa trở lại hàng có thể làm vị trí tăng. Việc tăng này chưa chắc là có người được chen hàng trái quy định.

Không gán vị trí 0 cho mục đang bị khóa. Nên hiển thị “Tạm khóa vì đang giữ suất ở lớp B” thay vì một thứ hạng có vẻ đang được phục vụ.

### 4.3. Thứ tự trong các mục hiện đủ điều kiện

Có thể cung cấp thêm “thứ tự trong các hồ sơ hiện đủ điều kiện”, nhưng cần tách khỏi vị trí hàng chờ:

```text
vị_trí_đủ_điều_kiện(e, t)
  = 1 + số mục WAITING trước e có kết quả kiểm tra READY tại t
```

Giá trị này chỉ có nghĩa khi e cũng được đánh giá `READY`, trong cùng phạm vi suất và cùng ảnh chụp dữ liệu. Nếu e bị chặn hoặc chưa kiểm tra được thì để trống, kèm lý do. Không hiển thị “đứng đầu đủ điều kiện” từ dữ liệu đánh giá đã cũ.

Ví dụ, sinh viên đứng vị trí hàng chờ 4 có thể đứng thứ 2 trong các hồ sơ hiện đủ điều kiện. Hai người phía trước đang trùng lịch vẫn có quyền giữ mục chờ và có thể đủ điều kiện trở lại trước đợt cấp suất tiếp theo.

Vì vậy, cả hai vị trí đều không phải xác suất trúng lớp, thời gian chắc chắn được nhận hoặc cam kết sẽ có suất. Nguyện vọng là lựa chọn cá nhân; vị trí là quan hệ với hàng chờ; khả năng được cấp suất còn phụ thuộc điều kiện và nguồn suất.

## 5. Điều kiện được cấp suất phải dựa trên hồ sơ học tập đúng phiên bản

Một mục chờ đứng đầu chưa đủ để tạo lời mời. MH-WL-v2.1 yêu cầu kiểm tra tối thiểu:

| Nhóm kiểm tra | Dữ liệu cần dùng | Ví dụ lý do chưa thể cấp suất |
|---|---|---|
| Quyền tham gia đợt | Cơ sở đào tạo, kỳ học, đối tượng, hạn đăng ký, trạng thái sinh viên | Sinh viên đang bảo lưu hoặc đợt đã đóng |
| Quan hệ với chương trình | Chương trình CT-CNTT-K2025-v1.2 và các điều chỉnh cá nhân đã phê duyệt | Học phần không thuộc phạm vi được đăng ký trong đợt |
| Tiên quyết, song hành | Học phần yêu cầu, kết quả đã chốt, quy tắc tương đương | Chưa đạt học phần tiên quyết |
| Học lại hoặc học cải thiện | Lần đăng ký trước, kết quả trước, chính sách học lại tương ứng | Không thuộc đối tượng học lại ở đợt hiện tại |
| Công nhận tín chỉ | Quyết định công nhận đã có hiệu lực và cách ánh xạ vào chương trình | Hồ sơ chuyển tín chỉ còn chờ duyệt |
| Xung đột lịch | Toàn bộ buổi học bắt buộc của lớp, lớp đã đăng ký và lịch giữ suất có hiệu lực theo chính sách | Trùng một số tuần học, không chỉ trùng nhãn thứ/tiết |
| Giới hạn đăng ký | Tổng tín chỉ đã đăng ký và đang được giữ theo MH-WL-v2.1 | Giữ thêm 3 tín chỉ sẽ vượt giới hạn |
| Hạn chế học vụ, tài chính | Các cờ chặn được trường quy định cho chính đợt này | Đang có hạn chế đăng ký vì nghĩa vụ học phí |
| Trùng kết quả đăng ký | Lần đăng ký CSDL201 đang hiệu lực trong kỳ và lời mời khác của nhóm | Đã đăng ký học phần ở lớp khác |

Không kết luận “đã đủ tiên quyết” chỉ vì sinh viên đang phúc khảo và dự kiến sẽ đạt. Với chính sách minh họa, chỉ kết quả đã chốt và quyết định công nhận đã có hiệu lực mới được dùng. Nếu kết quả phúc khảo hoặc công nhận tín chỉ có hiệu lực sau đó, đánh giá lại các mục bị chặn.

Lần thi mới không mặc nhiên là lần đăng ký học phần mới; thay đổi điểm sau phúc khảo cũng không tạo một mục chờ mới. Mỗi sự kiện chỉ cập nhật căn cứ đánh giá khi đã đủ thẩm quyền và hiệu lực theo chính sách.

Đánh giá phải gắn với thời điểm và phiên bản dữ liệu. Việc đủ điều kiện lúc vào hàng không bảo đảm vẫn đủ điều kiện khi nhận suất: sinh viên có thể vừa đăng ký lớp khác, lịch có thể vừa đổi hoặc một hạn chế mới có hiệu lực.

Trong ví dụ này, kiểm tra cả khi tạo lời mời và khi xác nhận. Nếu xác nhận bị chặn bởi điều kiện hiện tại, hệ thống không tạo lần đăng ký; lời mời vẫn giữ đến hạn để sinh viên xử lý, trừ khi có sự kiện buộc thu hồi như lớp bị hủy. Không tự gia hạn 12 giờ vì một lần xác nhận thất bại.

## 6. Phân bổ khi nhiều hàng chờ cùng có suất

### 6.1. Nguyên tắc một lượt phân bổ

Không để hai tiến trình xử lý A và B độc lập phát hai lời mời cho cùng một nhóm. MH-WL-v2.1 quy định một lượt phân bổ theo học phần trong kỳ:

1. Chụp dữ liệu các suất khả dụng, hàng chờ và điều kiện liên quan.
2. Với mỗi lớp còn suất, lấy mục `WAITING` đến lượt sớm nhất và hiện đủ điều kiện. Mục bị chặn được ghi nhận là tạm bỏ qua, không bị xóa khỏi hàng.
3. Nếu một nhóm là ứng viên đầu ở nhiều lớp, chỉ chọn lớp có nguyện vọng cao nhất trong số đó.
4. Tạo tối đa một lời mời cho nhóm, giữ đúng một suất và khóa các mục chờ cùng nhóm ở lớp còn lại.
5. Ở lớp không được nhóm đó chọn, tìm ứng viên tiếp theo. Tiếp tục đến khi hết suất hoặc không còn ứng viên đủ điều kiện.
6. Nếu dữ liệu đã đổi trước khi ghi nhận, kiểm tra lại và tính lại phần bị ảnh hưởng; không ghi kết quả từ ảnh chụp đã mất hiệu lực.

“Cùng có suất” trong bài là cùng được xử lý trong một lượt phân bổ, không phải hai thông báo được gửi tới điện thoại gần cùng lúc. Trường cần xác định ranh giới lượt và cách xử lý sự kiện phát sinh giữa các lượt.

```mermaid
flowchart TD
    A["Chụp suất và hàng chờ của lượt phân bổ"] --> B["Chọn mục WAITING sớm nhất đủ điều kiện ở mỗi lớp còn suất"]
    B --> C{"Còn ứng viên hợp lệ?"}
    C -->|Không| Z["Kết thúc lượt và lưu căn cứ quyết định"]
    C -->|Có| D["Mỗi nhóm chọn nguyện vọng cao nhất trong các lớp đã đến lượt"]
    D --> E{"Dữ liệu vẫn hợp lệ khi ghi nhận?"}
    E -->|Không| A
    E -->|Có| F["Ghi một lời mời và một suất giữ cho mỗi nhóm được chọn"]
    F --> G["Khóa các mục cùng nhóm ở lớp khác"]
    G --> H["Cập nhật suất còn lại và xét ứng viên tiếp theo"]
    H --> B
```

Nhánh quay lại ảnh chụp là yêu cầu đánh giá lại khi tranh chấp, không cho phép ghi hai lời mời rồi sửa sau. Ghi lời mời, giữ suất và khóa mục cùng nhóm là một quyết định nhất quán; các hộp mô tả thành phần kết quả, không cho phép công bố trạng thái dở dang giữa chúng. Sơ đồ chỉ bao quát cấp lời mời; xác nhận và hết hạn tuân theo mục 8–9.

### 6.2. Không dùng nguyện vọng để vượt người khác

Lan chọn B là nguyện vọng 1 nhưng đứng sau Huy ở hàng B. Nếu Huy đủ điều kiện và B chỉ còn một suất, suất B thuộc lượt của Huy. Lan không được lấy suất đó chỉ vì B là lựa chọn ưa thích nhất của mình.

Nếu Lan đến lượt ở A trong cùng lượt phân bổ, Lan có thể được mời A. “Nguyện vọng cao nhất” luôn bị giới hạn bởi những lớp mà Lan thực sự đến lượt, không phải tất cả lớp Lan đã chọn.

### 6.3. Giữ suất và xác nhận không làm tăng sĩ số hai lần

Với một lớp thuộc ví dụ:

```text
suất_có_thể_cấp
  = chỉ_tiêu_lớp - đăng_ký_đang_hiệu_lực - lời_mời_giữ_suất_đang_hiệu_lực
```

Khi xác nhận, lời mời được chuyển thành đăng ký trong cùng quyết định nghiệp vụ: giảm một suất giữ và tăng một đăng ký. Không để cả hai cùng tiếp tục chiếm suất, cũng không nhả suất ở giữa để người khác giành được.

Trường hợp giảm chỉ tiêu khiến số đã đăng ký cộng số đang giữ vượt chỉ tiêu phải đi vào xử lý ngoại lệ được trường phê duyệt. Không giải quyết bằng cách coi số suất âm là chỗ trống hoặc tự xóa đăng ký.

## 7. Ví dụ hoàn chỉnh: một người, hai vị trí chờ

### 7.1. Ảnh chụp ban đầu

Áp dụng đúng bộ chính sách ở mục 3. A và B mỗi lớp vừa có một suất. Mọi mục trong bảng đều đang `WAITING`; mỗi người có nhóm nguyện vọng riêng. Các số thứ tự vào hàng chỉ được so sánh trong cùng lớp.

| Lớp | Thứ tự vào hàng | Sinh viên | Nguyện vọng trong nhóm | Vị trí hàng chờ | Đánh giá hiện tại |
|---|---:|---|---:|---:|---|
| A | A-010 | Lan | 2 | 1 | READY |
| A | A-011 | Minh | 1 | 2 | READY |
| A | A-012 | Vy | 1 | 3 | BLOCKED: chưa đủ tiên quyết |
| B | B-020 | Huy | 1 | 1 | READY |
| B | B-021 | Lan | 1 | 2 | READY |
| B | B-022 | An | 1 | 3 | READY |

Vy thuộc CT-CNTT-K2025-v1.2; học phần tiên quyết trong hồ sơ chưa có kết quả đạt đã chốt. Các sinh viên khác đều đủ điều kiện, không trùng lịch và không vượt giới hạn tín chỉ.

**Kết quả lượt phân bổ:**

- A đề xuất Lan vì Lan đứng trước Minh và hiện đủ điều kiện.
- B đề xuất Huy, không phải Lan.
- Lan nhận lời mời A dù A là nguyện vọng 2. Mục B của Lan chuyển sang `LOCKED_BY_OFFER`.
- Huy nhận lời mời B. Minh, Vy và An vẫn chờ.

Sau khi hai lời mời đã ghi nhận, vị trí hàng chờ A là Minh 1, Vy 2; vị trí hàng chờ B là An 1. Lan không còn vị trí đang hoạt động ở B trong thời gian giữ A. Mỗi lớp có một suất đang giữ và không còn suất khả dụng trong lượt này.

Sinh viên đứng vị trí 1 sau lượt phân bổ không đồng nghĩa đang có suất: Minh và An chỉ đang đứng đầu phần hàng chờ còn lại.

### 7.2. Nhánh độc lập: Huy rút trước lượt phân bổ

Nhánh này bắt đầu lại từ bảng ban đầu, không cộng dồn với kết quả mục 7.1. Huy rút mục B trước khi lượt phân bổ diễn ra; A và B vẫn mỗi lớp có một suất.

1. Lan trở thành người đầu hàng đủ điều kiện ở cả A và B.
2. Lan chọn B theo thứ tự nguyện vọng đã lưu. Hệ thống tạo một lời mời B và khóa mục A của Lan.
3. A tiếp tục xét, chọn Minh. Minh nhận một lời mời A.
4. Vy còn ở hàng A với vị trí 1 nhưng đang bị chặn; An còn ở hàng B với vị trí 1 và đủ điều kiện.

Không có lời mời A thứ hai cho Lan và không có hai suất cùng bị giữ cho nhóm G-LAN.

Giả sử sau đó Minh xác nhận A, còn Lan từ chối B:

- Minh có một lần đăng ký CSDL201-A có hiệu lực; suất giữ của Minh đã chuyển thành suất đăng ký.
- Mục B của Lan đóng với lý do từ chối; suất B được nhả.
- Mục A của Lan được mở lại với số A-010. Lan đứng trước Vy A-012 dù vị trí hiển thị của Vy trước đó là 1.
- A không còn suất vì Minh đã đăng ký. Lan không được lấy lại suất của Minh do quay về hàng trước.
- B có thể mời An trong lượt tiếp theo sau khi kiểm tra lại điều kiện.

Việc Lan trở lại trước Vy là hệ quả đã công bố của chính sách giữ thứ tự mục bị khóa. Cần lưu dấu vết để giải thích, thay vì ghi chung là “hệ thống tự thay đổi vị trí”.

### 7.3. Nhánh độc lập: người đứng đầu bị chặn

Giả sử một ảnh chụp khác của A có Vy đứng trước Minh, Vy bị chặn còn Minh đủ điều kiện. A có một suất và không có nhóm nào đang giữ lời mời ở nơi khác.

Theo MH-WL-v2.1, hệ thống có thể mời Minh và giữ mục chờ của Vy. Không báo “Vy đã mất quyền chờ”; cũng không báo “Minh được ưu tiên hơn Vy”. Lý do chính xác là Vy chưa đủ điều kiện tại lượt xét đó.

Nếu điểm phúc khảo của Vy được chốt thành đạt trước một lượt cấp suất sau, Vy được đánh giá lại ở số thứ tự cũ. Điều đó không thu hồi lời mời hợp lệ đã cấp cho Minh ở lượt trước.

### 7.4. Sản phẩm bàn giao và phân tích thiết kế

Đầu ra của nhánh 7.2 là bộ kết quả có thể đối soát sau khi Minh xác nhận A và Lan từ chối B, trước lượt phân bổ kế tiếp:

| Đối tượng | Kết quả hoàn chỉnh |
|---|---|
| Lớp A | Một đăng ký hiệu lực của Minh từ lời mời; không còn suất giữ, không có suất khả dụng |
| Lớp B | Không còn lời mời của Lan hiệu lực; có một suất khả dụng để xét tiếp |
| Nhóm Lan | B-021 đóng với lý do DECLINED; A-010 trở lại WAITING, vị trí hàng A là 1, chưa có đăng ký mới |
| Vy | A-012 vẫn WAITING và BLOCKED, vị trí hàng A là 2; vị trí đủ điều kiện để trống |
| An | B-022 vẫn WAITING, vị trí hàng B và vị trí đủ điều kiện đều là 1; chưa nhận lời mời mới |
| Nhật ký | Liên kết lượt phân bổ, lời mời, quyết định xác nhận/từ chối và căn cứ MH-WL-v2.1 với đúng nhóm, mục và lần đăng ký nguồn |

Bộ tiêu chí chấp nhận đi kèm dùng để kiểm tra cả quy tắc lẫn đầu ra trên:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | Lan đầu đủ điều kiện ở A và B trong nhánh 7.2 | Chạy một lượt phân bổ | Chỉ cấp B cho Lan, khóa A-010; A được xét tiếp cho Minh |
| AC-02 | Minh giữ A và điều kiện vẫn hợp lệ | Quyết định xác nhận được ghi trước hạn lời mời | Có đúng một lần đăng ký A; lời mời không còn chiếm thêm suất |
| AC-03 | Lan giữ B, A-010 bị khóa | Lan từ chối B | B-021 đóng, nhả một suất B; mở A-010 theo số cũ, không lấy lại suất A của Minh |
| AC-04 | Vy có mục chờ cũ bị chặn tiên quyết | Kết quả phúc khảo có hiệu lực | Đánh giá lại căn cứ và thời điểm, giữ số vào hàng; không thu hồi đăng ký hợp lệ của người khác |
| AC-05 | Một lệnh xác nhận A của Minh đã thành công | Gửi lại cùng lệnh do mất mạng | Trả kết quả đăng ký cũ, không tạo thêm đăng ký hoặc tăng sĩ số |

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Tách hạng nguyện vọng khỏi thứ tự vào hàng:** Lan chọn B nhưng không được vượt Huy ở nhánh 7.1. Cách tách này giữ được ý nghĩa công bằng của từng hàng lớp.
2. **Khóa thay vì xóa lựa chọn thay thế:** A-010 được giữ lịch sử để khôi phục đúng thứ tự khi Lan từ chối B. Đổi lại, Vy có thể thấy vị trí tăng; giao diện và nhật ký phải giải thích được điều đó.
3. **Tách lời mời khỏi lần đăng ký:** Chỉ xác nhận thành công mới tạo đăng ký; từ chối chỉ nhả suất đang giữ. Nhờ vậy không tính hai lần sĩ số và không lẫn chờ học lại với lần thi.

Nhánh biên AC-04 không phải một sự kiện cộng dồn bắt buộc vào nhánh 7.2. Khi triển khai kiểm chứng, mỗi nhánh khởi tạo đúng dữ kiện riêng; không tự suy ra kết quả phúc khảo đã đạt từ trạng thái đang chờ phúc khảo.

## 8. Vòng đời và các thao tác của sinh viên

### 8.1. Trạng thái mục chờ

```text
WAITING
  -> OFFERED                 khi được mời ở chính lớp này
  -> LOCKED_BY_OFFER         khi cùng nhóm được mời ở lớp khác
  -> CLOSED                 khi sinh viên rút hoặc có lý do đóng hợp lệ

OFFERED
  -> CLOSED / CONFIRMED      khi xác nhận và tạo đăng ký thành công
  -> CLOSED / DECLINED       khi sinh viên từ chối
  -> CLOSED / EXPIRED        khi hết hạn
  -> CLOSED / REVOKED        khi lời mời bị thu hồi có căn cứ

LOCKED_BY_OFFER
  -> CLOSED / GROUP_CONFIRMED khi một nguyện vọng trong nhóm được xác nhận
  -> WAITING                 khi lời mời bị từ chối hoặc hết hạn
```

`READY`, `BLOCKED` và `UNKNOWN` là kết quả đánh giá điều kiện, không phải trạng thái vòng đời. Một mục `WAITING` có thể đang `BLOCKED`; một mục `OFFERED` có thể phát sinh điều kiện chặn trước lúc xác nhận.

Trường hợp thu hồi không được tự động áp dụng như từ chối: nếu lớp B bị hủy nhưng A vẫn hợp lệ, mở lại A theo thứ tự cũ; nếu cả đợt hoặc cả học phần bị hủy, đóng các mục liên quan và nêu rõ phạm vi. Mọi chuyển trạng thái phải ghi căn cứ của đúng sự kiện.

### 8.2. Đổi thứ tự, thêm lớp và rút nguyện vọng

- Khi nhóm chưa có lời mời, sinh viên có thể đổi thứ tự ưu tiên các mục còn hiệu lực. Hệ thống không đổi số vào hàng của chúng.
- Thêm C là nguyện vọng 1 không chuyển vị trí của A hoặc B sang C. C là một hàng mới, với số vào hàng mới và kiểm tra điều kiện riêng.
- Không cho hai nguyện vọng cùng hạng trong một nhóm; sau khi xóa một nguyện vọng, chuẩn hóa lại thứ tự để giao diện không gây hiểu nhầm.
- Khi đang giữ lời mời, MH-WL-v2.1 không cho sửa danh sách hoặc thứ tự nguyện vọng. Sinh viên phải xác nhận, từ chối hoặc đợi lời mời hết hạn trước khi chỉnh nhóm còn lại.
- Lệnh “rút toàn bộ nhóm” phải phân biệt với “từ chối lời mời hiện tại”. Rút nhóm đóng mọi mục và nhả suất đang giữ; từ chối chỉ đóng mục được mời, mở lại các lựa chọn khác.

Một yêu cầu gửi lại do mất mạng không được tạo thêm mục chờ hoặc lời mời trùng. Thao tác sửa danh sách phải kiểm tra phiên bản nhóm: nếu nhóm vừa nhận lời mời trong lúc sinh viên đang chỉnh, từ chối bản sửa cũ và trả trạng thái mới, không âm thầm ghi đè.

## 9. Tranh suất cuối và các thay đổi đồng thời

### 9.1. Hai lựa chọn của cùng sinh viên cùng đến lượt

Việc kiểm tra “chưa có lời mời” rồi ghi từng lớp riêng rẽ là chưa đủ. Hai lượt xử lý có thể cùng đọc một trạng thái cũ. Kết quả nghiệp vụ cần bảo đảm đồng thời:

- Nhóm không có quá một lời mời có hiệu lực.
- Lớp không vượt số suất được cấp.
- Các mục còn lại của nhóm bị khóa ngay khi lời mời được tạo.
- Nguyện vọng được chọn là nguyện vọng cao nhất trong các ứng viên hợp lệ của cùng lượt, không phụ thuộc tiến trình nào chạy nhanh hơn.

Nếu tranh chấp làm dữ liệu thay đổi, bên không ghi được phải tính lại. Không “chữa” bằng cách gửi cả hai lời mời rồi yêu cầu sinh viên tự chọn sau, vì những người chờ khác đã bị giữ mất suất.

### 9.2. Xác nhận đúng lúc lời mời hết hạn

MH-WL-v2.1 coi lời mời hợp lệ khi thời điểm quyết định xác nhận của hệ thống **nhỏ hơn** thời điểm hết hạn. Bằng hoặc sau thời điểm hết hạn thì không còn hợp lệ. Đồng hồ điện thoại hoặc thời điểm sinh viên mở màn hình không phải căn cứ.

Chỉ một kết quả được ghi nhận giữa xác nhận và hết hạn:

- Xác nhận hợp lệ thắng: tạo đăng ký, kết thúc giữ suất, đóng nhóm; tác vụ hết hạn không được nhả suất đã thành đăng ký.
- Hết hạn thắng: đóng mục, nhả suất, mở lại các mục bị khóa; xác nhận muộn trả kết quả hết hạn và không tạo đăng ký.

Gửi lại cùng yêu cầu xác nhận sau khi đã thành công phải trả kết quả đăng ký đã tạo, không tạo lần đăng ký thứ hai.

### 9.3. Trùng lịch và giới hạn tín chỉ giữa hai học phần

Một nhóm nguyện vọng chỉ ngăn giữ nhiều lớp thay thế của cùng học phần. Nó không tự giải quyết việc Lan đồng thời chờ CSDL201 và MANG202.

Trong ví dụ, suất giữ được tính vào kiểm tra trùng lịch và giới hạn tín chỉ. Nếu Lan đã giữ CSDL201-B, một lời mời MANG202 trùng lịch không được cấp từ ảnh chụp hồ sơ cũ. Hai quyết định liên quan cùng sinh viên phải dùng dữ liệu nhất quán; sau quyết định đầu, quyết định sau cần đánh giá lại.

Nếu trường thật không tính lịch giữ suất là lịch bị chặn, vẫn phải kiểm tra lại khi xác nhận và công bố rõ khả năng một lời mời không thể xác nhận. Không lẫn hai lựa chọn chính sách này.

## 10. Dữ liệu cần để giải thích vị trí và quyết định

Đây là mô hình thông tin nghiệp vụ, không bắt buộc một cách triển khai cơ sở dữ liệu cụ thể.

| Bản ghi | Dữ liệu quan trọng |
|---|---|
| Nhóm nguyện vọng | Sinh viên, học phần, kỳ, đợt, cơ sở đào tạo, chương trình áp dụng, phiên bản chính sách, phiên bản nhóm, trạng thái |
| Mục chờ | Mã mục, nhóm, lớp hoặc tổ hợp lớp, hạng nguyện vọng, số vào hàng, thời điểm vào hàng, trạng thái, lý do đóng/khóa |
| Đánh giá điều kiện | Mã mục, READY/BLOCKED/UNKNOWN, lý do, thời điểm đánh giá, phiên bản chương trình và các căn cứ đã dùng |
| Lời mời | Nhóm, mục được chọn, lớp, thời điểm tạo/hết hạn, trạng thái, căn cứ cấp suất và mã lượt phân bổ |
| Lần đăng ký | Sinh viên, học phần, lớp, kỳ, loại học lần đầu/học lại/cải thiện theo chính sách, mã lời mời nguồn, trạng thái |
| Nhật ký quyết định | Trước/sau, tác nhân, thời điểm, lý do, phiên bản chính sách, mã yêu cầu và kết quả xử lý |

Vị trí hiển thị nên tính từ dữ liệu hiện hành và kèm thời điểm cập nhật, không coi một cột vị trí lưu lâu ngày là sự thật độc lập. Khi cần đối soát một lượt cũ, phải có dữ liệu đủ để tái hiện tập ứng viên và thứ tự lúc đó.

Nếu thay MH-WL-v2.1 bằng phiên bản mới giữa đợt, trường phải quyết định rõ nhóm hiện hữu giữ chính sách cũ hay được chuyển theo một phương án đã phê duyệt. Không tự sắp xếp lại toàn bộ hàng theo chính sách mới mà thiếu dấu vết chuyển đổi.

Với suất dành riêng, vị trí phải nêu đúng phạm vi, ví dụ “thứ tự trong nhóm suất ngành CNTT”, và điều kiện chuyển suất sang nhóm chung. Một vị trí chung cho các nguồn suất không hoán đổi được có thể gây hiểu nhầm; các ví dụ FIFO trong bài không tự bao phủ trường hợp đó.

## 11. Hiển thị cho sinh viên và cán bộ đào tạo

Ví dụ màn hình của Lan trước lượt phân bổ:

| Nguyện vọng | Lớp | Trạng thái | Vị trí hàng chờ | Điều kiện |
|---:|---|---|---:|---|
| 1 | CSDL201-B | Đang chờ | 2 | Hiện đủ điều kiện |
| 2 | CSDL201-A | Đang chờ | 1 | Hiện đủ điều kiện |

Thông tin đi kèm cần ngắn nhưng không thiếu điều kiện:

> Vị trí được cập nhật tại thời điểm hiển thị, có thể thay đổi. Khi bạn đến lượt ở nhiều lớp trong cùng lượt phân bổ, hệ thống chọn nguyện vọng cao nhất trong các lớp đó. Bạn chỉ được giữ một suất; các lựa chọn khác sẽ tạm khóa trong thời gian giữ suất.

Sau khi nhận lời mời A, nên hiển thị như mẫu sau. Giả sử lời mời được tạo lúc 08:00 ngày 06/09/2027 theo giờ cơ sở Minh Hải, hạn 12 giờ là 20:00 cùng ngày:

```text
Bạn đang giữ 1 suất CSDL201-A, nguyện vọng 2.
Hạn xác nhận: 20:00 ngày 06/09/2027, theo giờ cơ sở Minh Hải.
CSDL201-B: tạm khóa do đang giữ suất ở A, không có vị trí chờ hoạt động.

Xác nhận A: đăng ký A và đóng toàn bộ nhóm nguyện vọng.
Từ chối A: mất lời mời A; trở lại hàng B theo thứ tự vào hàng cũ.
Bạn không được bảo đảm sẽ nhận được B sau khi từ chối A.
```

Cán bộ cần xem thêm vì sao một mục bị bỏ qua, phiên bản căn cứ và lịch sử thay đổi. Sinh viên chỉ cần xem lý do liên quan đến chính mình; không công khai điểm, nghĩa vụ học phí hoặc hồ sơ của người khác trong hàng.

Thông báo là kênh nhắc, không phải bản ghi giữ suất. Gửi thông báo thất bại phải được ghi nhận để xử lý theo chính sách, nhưng không tự kéo dài hạn hoặc tạo lời mời mới. Màn hình trạng thái phải đọc kết quả đã ghi nhận, tránh hiển thị lời mời chưa thực sự được cấp.

## 12. Tiêu chí kiểm chứng nghiệp vụ

| Tình huống | Kết quả phải kiểm chứng theo MH-WL-v2.1 |
|---|---|
| Sinh viên chờ A và B | Có hai vị trí theo lớp, một nhóm nguyện vọng; chưa có lần đăng ký mới |
| Đổi B từ nguyện vọng 2 lên 1 | Chỉ đổi hạng; không vượt người vào hàng B trước |
| Thêm lớp C | Nhận số vào hàng mới ở C; không sao chép vị trí của A |
| Xóa rồi thêm lại A | Mục cũ đóng; mục mới xếp theo lần vào hàng mới |
| Một nhóm đầu hàng ở A và B, cả hai có suất cùng lượt | Một lời mời ở lớp có hạng cao hơn, một suất giữ, mục còn lại bị khóa |
| Một nhóm đến lượt ở A nhưng chưa đến lượt ở B ưu tiên hơn | Có thể được mời A; không vượt đầu hàng B |
| Người đầu hàng bị chặn | Giữ mục chờ, ghi lý do bỏ qua; có thể cấp người đủ điều kiện phía sau |
| Căn cứ phúc khảo hoặc công nhận tín chỉ có hiệu lực | Đánh giá lại đúng chương trình và chính sách; không tạo lại mục chờ để mất thứ tự cũ |
| Hai lời mời cạnh tranh suất cuối | Chỉ một lời mời hợp lệ được ghi nhận cho suất đó |
| Hai học phần cùng xét một sinh viên | Không cấp hai suất giữ vi phạm lịch hoặc tín chỉ theo dữ liệu nhất quán |
| Gửi xác nhận lặp | Một lần đăng ký, cùng kết quả trả về, không tăng sĩ số lần hai |
| Xác nhận tại đúng thời điểm hết hạn | Không tạo đăng ký theo quy tắc thời gian của ví dụ |
| Từ chối một lời mời | Đóng mục được mời, nhả suất, mở lại mục bị khóa với số vào hàng ban đầu |
| Xác nhận thành công | Chuyển suất giữ thành đăng ký; đóng mọi mục cùng nhóm, không tự nâng nguyện vọng |
| Kết quả xác nhận bị chặn do lịch vừa đổi | Không tạo đăng ký; hiển thị lý do và hạn còn lại, không tự gia hạn |
| Lớp được mời bị hủy | Thu hồi lời mời có căn cứ, xử lý các lựa chọn còn hợp lệ theo phạm vi hủy |

Các kiểm chứng cần dùng cả kết quả hiển thị và dữ liệu suất, mục chờ, lời mời, lần đăng ký. Chỉ nhìn thông báo “thành công” không đủ chứng minh hệ thống không giữ thừa suất.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hiển thị một vị trí chung cho A và B | Gộp nguyện vọng cá nhân với hai hàng chờ khác nhau, khiến sinh viên tưởng thứ hạng áp dụng mọi lớp | Hiển thị từng lớp, hạng nguyện vọng và thời điểm cập nhật; không so trực tiếp A-010 với B-020 |
| Cho người chọn B là nguyện vọng 1 vượt người chọn B là nguyện vọng 2 | Dùng hạng nguyện vọng như quyền ưu tiên của lớp, phá thứ tự phục vụ đã công bố | Chọn người đến lượt theo hàng B trước; chỉ dùng hạng để chọn trong các lớp cùng đến lượt của chính người đó |
| Tính mục đang khóa là vị trí 0 hoặc vẫn đứng đầu hàng | Không tách vòng đời mục chờ khỏi thứ hạng, gây hiểu nhầm sinh viên còn được xét ở lớp khác | Mục LOCKED_BY_OFFER không có vị trí hoạt động; hiển thị lý do và quy tắc mở lại theo số cũ |
| Gửi lời mời A và B rồi để sinh viên chọn | Hai quyết định đọc cùng trạng thái cũ làm giữ thừa suất và chặn người khác | Ghi nhận nhất quán một lời mời cho nhóm, một suất của lớp và các mục khóa; bên tranh chấp phải đánh giá lại |
| Cho qua tiên quyết vì hồ sơ đang phúc khảo | Dùng kết quả dự kiến thay căn cứ có hiệu lực, dẫn đến lời mời không đủ điều kiện | Dùng kết quả đã chốt theo CT-CNTT-K2025-v1.2; chỉ đánh giá lại sau quyết định phúc khảo/công nhận tín chỉ hợp lệ |
| Xóa rồi tạo lại mục bị chặn khi đủ điều kiện trở lại | Nhầm thay đổi căn cứ với một lần tham gia hàng mới, làm mất quyền thứ tự cũ | Cập nhật đánh giá READY/BLOCKED cùng thời điểm và căn cứ trên mục cũ; chỉ tạo mục mới nếu thực sự rút rồi tham gia lại |
| Cộng đăng ký mới mà vẫn giữ lời mời chiếm chỗ | Không coi xác nhận là chuyển suất giữ sang đăng ký, làm sai sĩ số và suất khả dụng | Trong cùng quyết định, kết thúc giữ suất và tạo đúng một đăng ký; lệnh xác nhận lặp trả kết quả cũ |

## Bài thực hành

Các bài độc lập, cùng dùng cơ sở Minh Hải, kỳ HK1-2027-2028, CT-CNTT-K2025-v1.2 và MH-WL-v2.1. Không chuyển trạng thái cuối bài trước sang bài sau.

### Bài 1. Tính hai loại vị trí

Hàng A có A-301 của Duy đang WAITING/BLOCKED, A-302 của Mai đang LOCKED_BY_OFFER do giữ B, A-303 của Ngân đang WAITING/READY và A-304 của Tâm đang WAITING/READY. Không có mục khác; đánh giá còn hiện hành và cùng nguồn suất chung.

**Đầu ra:** Lập bảng trạng thái, vị trí hàng chờ và vị trí đủ điều kiện của cả bốn mục. Giải thích vì sao vị trí của Ngân không thể dùng như cam kết có suất.

### Bài 2. Thay đổi nguyện vọng

Nhóm Hạnh chưa có lời mời, gồm A-401 ở hạng 1 và B-410 ở hạng 2. Hàng C hiện có C-501 và C-502, đều WAITING; các số mới được cấp tăng dần sau chúng. Hạnh muốn đổi B thành hạng 1, A thành hạng 2, thêm C hạng 3. Sau khi thay đổi đó được chấp nhận, Hạnh rút B rồi tham gia lại B; lúc tham gia lại, B đã có B-411 và B-412 đang chờ. Mọi yêu cầu diễn ra tuần tự, các hàng đều còn mở và Hạnh đủ điều kiện tham gia.

**Đầu ra:** Nêu mục nào giữ số cũ, mục nào nhận số mới; xác định quan hệ thứ tự của mục mới ở C và B. Chỉ ra vì sao không thể lấy lại B-410 hoặc sao chép vị trí của A sang C.

### Bài 3. Xác nhận tại ranh giới hết hạn

Quân giữ suất A đến 20:00:00 theo giờ hệ thống; B của cùng nhóm đang khóa, A còn một người khác đang chờ. Hai nhánh bắt đầu độc lập từ trạng thái này, đều không có lỗi điều kiện học vụ:

- Nhánh X: quyết định xác nhận được hệ thống ghi nhận lúc 19:59:59; tác vụ hết hạn xử lý ngay sau đó và yêu cầu xác nhận được gửi lại.
- Nhánh Y: quyết định xác nhận chỉ được xét lúc 20:00:00; tác vụ hết hạn và lệnh xác nhận cùng cạnh tranh cập nhật.

**Đầu ra:** Với mỗi nhánh, xác định đăng ký, suất giữ, mục B và phản hồi của yêu cầu xác nhận. Viết hai tiêu chí kiểm chứng để không nhả suất đã thành đăng ký hoặc tạo đăng ký muộn.

### Bài 4. Phân bổ và khôi phục nhiều hàng chờ

Vẫn dùng CT-CNTT-K2025-v1.2, MH-WL-v2.1 và học phần CSDL201 của ví dụ. Đây là tình huống độc lập với mục 7. Mỗi lớp A, B có một suất khả dụng; không có lời mời trước đó. Mọi người đủ điều kiện, trừ Phúc chưa đủ tiên quyết. Các lớp không trùng lịch với hồ sơ đăng ký hiện có, không có giới hạn tín chỉ nào bị vượt.

| Lớp | Thứ tự vào hàng | Sinh viên | Nguyện vọng |
|---|---|---|---:|
| A | A-101 | Hoa | 2 |
| A | A-102 | Phúc | 1 |
| A | A-103 | Nam | 1 |
| B | B-201 | Hoa | 1 |
| B | B-202 | Bình | 1 |

Hoa có một nhóm gồm A và B. Phúc, Nam và Bình mỗi người có một nhóm một lựa chọn.

Yêu cầu:

1. Xác định vị trí ban đầu của Hoa ở từng lớp và người đầu hàng hiện đủ điều kiện của mỗi lớp.
2. Phân bổ hai suất trong một lượt. Ai nhận lời mời, ai còn chờ, mục nào bị khóa?
3. Tính vị trí hàng chờ và vị trí trong các hồ sơ hiện đủ điều kiện của Phúc, Bình sau lượt này.
4. Giả sử Nam xác nhận A, Hoa để lời mời B hết hạn. Xác định trạng thái A của Hoa và người có thể được mời tiếp ở B.
5. Sau mục 4, kết quả công nhận tín chỉ đáp ứng tiên quyết của Phúc được phê duyệt và có hiệu lực. Phúc có được lấy suất A của Nam không? Cần cập nhật gì?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mục | Trạng thái | Vị trí hàng chờ | Vị trí đủ điều kiện |
|---|---|---:|---:|
| A-301 Duy | WAITING/BLOCKED | 1 | Không có |
| A-302 Mai | LOCKED_BY_OFFER | Không có | Không có |
| A-303 Ngân | WAITING/READY | 2 | 1 |
| A-304 Tâm | WAITING/READY | 3 | 2 |

Duy vẫn tính trong hàng chờ nhưng chưa đủ điều kiện; Mai bị loại khỏi tập WAITING khi giữ B. Ngân đầu trong nhóm hiện đủ điều kiện nhưng chưa biết nguồn suất và các thay đổi trước lúc cấp, nên không được hứa sẽ nhận lớp.

**Bài 2.** A-401 và B-410 giữ số lúc đổi hạng vì thay đổi sở thích không phải tham gia hàng mới. C của Hạnh nhận số mới sau C-501/C-502; không cần suy đoán chính xác mã cấp tiếp theo. Khi rút B, B-410 đóng; lần tham gia lại nhận số mới sau B-411/B-412. Không khôi phục B-410 vì chính sách chỉ giữ thứ tự cho mục tạm khóa, không cho mục tự rút rồi thêm lại; mỗi lớp có hàng riêng nên vị trí A không chuyển sang C.

**Bài 3.**

- Nhánh X: tạo đúng một đăng ký A, kết thúc suất giữ; đóng B với lý do nhóm đã xác nhận. Tác vụ hết hạn không nhả suất của đăng ký đó. Yêu cầu lặp trả lại kết quả đã thành công vì cùng thao tác đã được xử lý.
- Nhánh Y: không tạo đăng ký vì thời điểm quyết định không nhỏ hơn hạn; mục A đóng EXPIRED, nhả suất giữ và B trở lại WAITING theo số cũ. Yêu cầu xác nhận nhận kết quả hết hạn dù bên nào xử lý trước; ứng viên A tiếp theo phải qua lượt xét mới chứ không mặc nhiên được đăng ký ngay.
- Tiêu chí 1: cho trước xác nhận X đã thành công, khi xử lý hết hạn, tổng đăng ký A không giảm và không có suất vừa được nhả từ lời mời cũ. Tiêu chí 2: cho trước hạn 20:00:00, khi quyết định xác nhận ở đúng thời điểm đó hoặc muộn hơn, không phát sinh đăng ký và chỉ nhả một suất giữ. Hai tiêu chí kiểm chứng quy tắc thời gian lẫn tính duy nhất của quyết định.

**Bài 4.**

1. Hoa đứng vị trí 1 ở A và 1 ở B. Nguyện vọng của Hoa là B trước A; người đầu đủ điều kiện ở cả hai lớp đều là Hoa.
2. Hoa nhận một lời mời B. Mục A-101 bị khóa. A tiếp tục xét: bỏ qua Phúc vì bị chặn, mời Nam. Bình vẫn chờ B; Phúc vẫn chờ A. Có đúng hai suất giữ, mỗi người nhận một suất.
3. Phúc có vị trí hàng chờ A là 1 nhưng không có vị trí đủ điều kiện. Bình có vị trí hàng chờ B là 1 và vị trí đủ điều kiện là 1. Cả hai lớp đều chưa có suất khả dụng vì đang giữ cho Nam và Hoa.
4. Nam có một lần đăng ký A có hiệu lực. Mục B của Hoa đóng do hết hạn, suất B được nhả; A-101 của Hoa trở lại `WAITING`, đứng trước Phúc. Hoa đứng vị trí 1 ở A, Phúc đứng vị trí 2. A không còn suất. Bình có thể nhận lời mời B ở lượt tiếp theo nếu vẫn đủ điều kiện.
5. Phúc không được lấy suất đã đăng ký hợp lệ của Nam. Cập nhật đánh giá tiên quyết theo quyết định có hiệu lực và chương trình áp dụng; giữ A-102, không tạo mục mới. Khi đó Phúc vẫn đứng sau Hoa ở hàng A và chỉ có thể được xét khi có suất mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao READY không thay thế trạng thái WAITING, OFFERED hoặc CLOSED?
2. Quy tắc một lời mời trong nhóm CSDL201 có đủ để ngăn xung đột với nhóm MANG202 không? Vì sao?
3. Khi một mục trở lại từ LOCKED_BY_OFFER làm vị trí người khác tăng, cần kiểm tra gì trước khi kết luận có chen hàng?
4. Vì sao không lấy chương trình mới nhất công bố để đánh giá mọi sinh viên đang chờ?
5. Nếu chưa truy xuất được căn cứ công nhận tín chỉ tại lúc cấp suất, có được coi sinh viên là READY không?
6. Email báo giữ suất gửi thất bại có đồng nghĩa lời mời chưa có hiệu lực hoặc tự được gia hạn không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. READY là kết quả đánh giá điều kiện tại một thời điểm; WAITING/OFFERED/CLOSED mô tả vòng đời mục. Tách hai chiều giúp nhận ra một mục đang chờ nhưng chưa đủ điều kiện hoặc một lời mời phát sinh trở ngại trước xác nhận.
2. Không. Hai học phần có hai nhóm riêng; cần đánh giá nhất quán lịch, tổng tín chỉ đăng ký và suất giữ theo MH-WL-v2.1 trên cùng sinh viên, nếu không mỗi nhóm đúng riêng vẫn tạo xung đột chung.
3. Kiểm tra số vào hàng cũ, căn cứ khóa/mở lại và phiên bản chính sách áp dụng. Khôi phục hợp lệ khác với cấp số mới chen trước người khác; vị trí hiển thị biến động không tự chứng minh sai thứ tự.
4. Chương trình và điều chỉnh cá nhân được phê duyệt gắn với khóa, cơ sở và phạm vi hiệu lực. Bản công bố mới có thể không áp dụng sinh viên đó; dùng sai bản sẽ kết luận sai tiên quyết hoặc quyền học lại.
5. Không. Ghi UNKNOWN cùng lý do chưa xác minh và không cấp như READY; khôi phục dữ liệu rồi đánh giá lại. Không suy đoán quyết định đã có hiệu lực từ một hồ sơ đang chờ xử lý.
6. Không. Bản ghi lời mời và thời hạn đã ghi nhận là căn cứ, email chỉ là kênh thông báo. Ghi nhận lỗi gửi và xử lý theo chính sách thông báo của trường, không tự đổi thời hạn hoặc tạo lời mời khác.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mục gắn đúng sinh viên, lớp hoặc tổ hợp lớp, học phần, kỳ và nhóm nguyện vọng; không tạo đăng ký chỉ từ việc vào hàng.
- [ ] Căn cứ điều kiện có cơ sở đào tạo, chương trình theo khóa, phiên bản chính sách và thời điểm hiệu lực để đối soát.
- [ ] Tính riêng hạng nguyện vọng, vị trí hàng chờ và vị trí đủ điều kiện; mục bị khóa không có vị trí hoạt động.
- [ ] Đổi hạng không đổi số vào hàng; rút rồi thêm lại tạo mục mới; mở lại mục bị khóa giữ số cũ theo MH-WL-v2.1.
- [ ] Cấp nhiều lớp trong cùng lượt vẫn chỉ có tối đa một lời mời cho nhóm và không vượt suất khả dụng của lớp.
- [ ] Phúc khảo/công nhận tín chỉ chỉ cập nhật điều kiện khi có căn cứ hiệu lực, không tạo lại mục chờ hoặc thu hồi suất hợp lệ của người khác.
- [ ] Kiểm tra lịch thực tế và giới hạn tín chỉ gồm suất giữ ở các học phần khác, không chỉ trong một nhóm.
- [ ] Xác nhận trước hạn chuyển một suất giữ thành một đăng ký; xác nhận bằng/sau hạn không tạo đăng ký; lệnh lặp không tăng sĩ số.
- [ ] Từ chối, hết hạn, rút nhóm và hủy lớp có lý do khác nhau; kiểm chứng đúng phạm vi nhả suất, mở lại hoặc đóng mục.
- [ ] Giao diện nêu thời điểm cập nhật, hạn và hậu quả từ chối; không tiết lộ hồ sơ học vụ của người chờ khác; lỗi thông báo không tự gia hạn.

## Kết luận

Muốn giải thích đúng vị trí chờ khi có nhiều nguyện vọng, cần quản lý hai tầng: hàng chờ riêng của từng lớp và nhóm lựa chọn thay thế của sinh viên. Thứ tự nguyện vọng chỉ chọn giữa các cơ hội mà sinh viên thực sự đến lượt; nó không thay thế thứ tự phục vụ của lớp.

Một mô hình nhất quán phải nói rõ thời điểm tính vị trí, căn cứ đủ điều kiện, cách giữ và nhả suất, việc khôi phục lựa chọn bị khóa và giới hạn đăng ký trùng. Những quyết định đó phải gắn với cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách cụ thể, để cả sinh viên lẫn cán bộ có thể hiểu và đối soát kết quả.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây phục vụ đối chiếu cách quản lý hàng chờ và những điểm cần chốt chính sách. Chúng không ban hành MH-WL-v2.1: không lấy thời hạn, cách từ chối hay thứ tự xử lý của các hệ thống/trường này áp vào ví dụ Minh Hải.

1. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
   Tra cứu phân biệt số thứ tự lịch sử với vị trí đang chờ, các lớp nhiều thành phần và ảnh hưởng của thứ tự xử lý đến đăng ký.
2. [UBC Okanagan — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
   Tra cứu thao tác xem lớp chờ, phản hồi lời mời và phân biệt từ chối suất với rời hàng; dùng để nhận diện lựa chọn chính sách khác MH-WL-v2.1.
3. [Fordham University, Academic Records — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
   Tra cứu hướng dẫn chờ đăng ký và cách diễn giải lớp có vẻ còn chỗ nhưng suất đang phục vụ người trong hàng chờ, tránh hiểu nhầm trạng thái hiển thị.
