# Đối soát dữ liệu gửi lặp, đến muộn hoặc sai thứ tự

> **Trọng tâm bài học:** Đối soát từng đối tượng học vụ và từng tác động để phân biệt giao lặp, dữ liệu cũ, xung đột và thay đổi hợp lệ đến muộn. **Nguyên tắc cốt lõi:** Thứ tự nhận không thay thẩm quyền quyết định, còn nhận thành công không chứng minh suất học, quyền lớp, điểm hay nghĩa vụ tài chính đã được cập nhật đúng một lần.

## Mục tiêu học tập

- Phân biệt khóa giao nhận, khóa đối tượng và khóa tác động để không xóa nhầm lần học hoặc quyết định hợp lệ.
- Đối chiếu phiên bản theo đúng đối tượng và loại thông điệp, xử lý riêng trạng thái đầy đủ với thay đổi từng bước.
- Tính lại tập người giữ suất và nhận diện tác động tài chính phải thực hiện một lần khi bản hủy đến trước bản xác nhận.
- Lập phiếu chênh lệch có nguồn, mốc, chính sách, chủ xử lý và bằng chứng đóng thay vì chỉ so số bản tin.
- Thiết kế ca nghiệm thu cho bản tin lặp, xung đột, phúc khảo đến muộn và phát lại sau khi một tác động đã hoàn tất.

## 1. Đối soát phải bảo vệ kết quả học vụ, không chỉ làm khớp số bản tin

Trong một cơ sở đào tạo, hệ thống quản lý đào tạo có thể gửi kết quả đăng ký sang LMS, gửi nghĩa vụ học phí sang hệ thống tài chính và gửi điểm đã công bố sang kho bảng điểm. Cùng một thay đổi có thể được gửi lại nhiều lần, tới sau một thay đổi mới hơn hoặc tới sau khi kỳ học đã khóa.

Ba hiện tượng này không đồng nghĩa với dữ liệu nguồn sai:

- **Gửi lặp:** một thay đổi nghiệp vụ được giao nhiều lần. Nếu xử lý mỗi lần như một việc mới, sinh viên có thể bị ghi học phí hai lần hoặc được hoàn phí hai lần.
- **Đến muộn:** thay đổi hợp lệ được nhận sau thời điểm vận hành mong đợi. Điểm phúc khảo đã được duyệt ở nguồn có thể chưa xuất hiện ở bảng điểm đích.
- **Sai thứ tự:** bản tin về trạng thái mới tới trước bản tin về trạng thái cũ của cùng đối tượng. Bản tin xác nhận đăng ký cũ không được làm sống lại một lần đăng ký đã hủy.

Mục tiêu đối soát là chứng minh được:

> Với đúng đối tượng, đúng nguồn có thẩm quyền và đúng phiên bản chính sách, trạng thái đích phản ánh kết quả nghiệp vụ hợp lệ; mỗi tác động nghiệp vụ chỉ phát sinh một lần, còn mọi chênh lệch đều có cách xử lý và dấu vết.

Số lượng bản tin gửi và nhận bằng nhau chưa chứng minh được điều này. Một lần gửi lặp có thể che khuất một lần gửi thiếu; tổng học phí khớp vẫn có thể gồm một khoản thu thừa và một khoản thu thiếu ở hai sinh viên khác nhau.

Các mã, lịch và chính sách dưới đây thuộc **Cơ sở đào tạo A giả định**. Chúng dùng để thiết kế yêu cầu, không phải quy định học vụ áp dụng chung.

## 2. Chốt đúng đơn vị đối soát

### 2.1. Không dùng mã sinh viên và mã môn làm khóa cho mọi thứ

| Đối tượng | Ý nghĩa trong đối soát | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục, chẳng hạn CSDL | Không đồng nhất với một lớp mở trong kỳ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có kỳ học, lịch, sức chứa | Hai lớp của cùng học phần có thể có lịch và danh sách khác nhau |
| Kỳ học | Phạm vi thời gian quản lý đăng ký, học tập và chốt kết quả | Không gộp lần học ở hai kỳ thành một |
| Lần đăng ký | Một hồ sơ đăng ký cụ thể của sinh viên vào lớp học phần | Hủy rồi đăng ký lại có thể tạo lần đăng ký mới theo chính sách của cơ sở |
| Lần thi | Một lần dự thi hoặc đánh giá theo cấu trúc của cơ sở | Thi lại không tự động đồng nghĩa với học lại hoặc lần đăng ký mới |
| Hồ sơ phúc khảo | Một yêu cầu và quyết định xem xét lại kết quả | Không ghi quyết định phúc khảo như một lần thi mới nếu nghiệp vụ không quy định vậy |
| Quyết định công nhận tín chỉ | Quyết định công nhận kết quả cho chương trình áp dụng | Không tự biến thành một lần học tại cơ sở tiếp nhận |

Khóa đối soát phải có phạm vi cơ sở đào tạo. Nếu hai đơn vị cùng dùng mã sinh viên `SV001`, không thể coi đó là cùng một người chỉ vì chuỗi mã giống nhau. Khi mỗi hệ thống dùng mã riêng, cần bảng ánh xạ có nguồn xác nhận và thời điểm áp dụng; không ghép tự động bằng họ tên.

Ví dụ:

- `A / HK2027-1 / CSDL-01 / DK-A1`: lần đăng ký thứ nhất của sinh viên An.
- `A / HK2027-1 / CSDL-01 / DK-A2`: hồ sơ mới sau khi hồ sơ trước đã hủy, nếu chính sách cho phép.
- `A / DK-C1 / LT-C1` và `A / DK-C1 / LT-C2`: hai lần thi gắn với cùng lần đăng ký.
- `A / CN-015`: quyết định công nhận tín chỉ; không phải bản sao của `LT-C1`.

Đây có thể là những bản ghi hợp lệ khác nhau, không phải dữ liệu lặp.

### 2.2. Phân biệt ba loại khóa

1. **Khóa giao nhận:** nhận diện một sự kiện nguồn, ví dụ `source_system + event_id`. Một lần gửi lại cần giữ được nhận diện sự kiện gốc.
2. **Khóa đối tượng:** nhận diện lần đăng ký, lần thi hoặc quyết định đang thay đổi.
3. **Khóa tác động nghiệp vụ:** nhận diện việc phải chỉ xảy ra một lần, chẳng hạn khoản phải thu cho một lần đăng ký hoặc khoản điều chỉnh theo một quyết định hủy.

Chỉ loại trùng bằng `event_id` là chưa đủ. Nguồn có thể gửi lại cùng quyết định dưới một mã sự kiện mới. Ngược lại, chỉ loại trùng bằng mã sinh viên và học phần lại có thể xóa mất một lần học lại hợp lệ.

## 3. Xác định nguồn có thẩm quyền và phiên bản chính sách

Trước khi xử lý bản tin sai thứ tự, cần thống nhất hệ thống nào quyết định từng trường dữ liệu.

| Dữ liệu/kết quả | Nguồn có thẩm quyền trong ví dụ | Đích được phép làm gì |
|---|---|---|
| Trạng thái lần đăng ký, xếp hàng chờ, suất học | Hệ thống quản lý đào tạo | Đồng bộ quyền học và phát hiện chênh lệch, không tự cấp suất |
| Số tiền đã thu/hoàn thực tế | Hệ thống tài chính | Nhận nghĩa vụ hoặc quyết định điều chỉnh, trả lại kết quả thực hiện |
| Điểm chính thức sau phê duyệt | Phân hệ khảo thí được cơ sở giao thẩm quyền | LMS cung cấp dữ liệu học tập, không tự ghi đè điểm chính thức |
| Công nhận tín chỉ | Phân hệ quản lý quyết định công nhận | Cập nhật kết quả được công nhận theo phạm vi quyết định |
| Chương trình áp dụng cho từng khóa | Danh mục chương trình được phê duyệt | Dùng đúng phiên bản cho kiểm tra điều kiện và xét kết quả |

Phân công này là thiết kế của ví dụ, không phải một mô hình bắt buộc cho mọi cơ sở.

Một quyết định đăng ký cần truy được về:

- Cơ sở, chương trình áp dụng và khóa tuyển sinh.
- Phiên bản chính sách học vụ, thời gian hiệu lực và phạm vi đối tượng.
- Dữ liệu làm căn cứ, như kết quả tiên quyết hoặc quyết định công nhận tín chỉ.
- Kỳ học, lịch học và dữ liệu sức chứa tại thời điểm quyết định.
- Người hoặc phân hệ có thẩm quyền đưa ra quyết định.

**Không kiểm tra lại quyết định cũ bằng chính sách mới chỉ vì bản tin đến muộn.** Nếu nguồn đã xác nhận đăng ký theo chương trình áp dụng cho khóa K26, đích không được âm thầm hủy đăng ký vì chương trình khóa K27 bổ sung học phần tiên quyết.

Nếu quyết định nguồn thiếu căn cứ bắt buộc hoặc mâu thuẫn với thẩm quyền đã thỏa thuận, đưa vào xử lý ngoại lệ. Không hợp thức hóa chỉ vì nó mang nhãn “thành công”.

## 4. Hợp đồng dữ liệu cần đủ để nhận biết cái gì đang đến

Không nhất thiết mọi cơ sở dùng cùng một định dạng, nhưng hợp đồng phải trả lời được các câu hỏi sau.

| Thông tin | Câu hỏi nghiệp vụ cần trả lời |
|---|---|
| Cơ sở, hệ thống nguồn, mã sự kiện | Ai gửi, sự kiện nào, có phải gửi lại không? |
| Loại và mã đối tượng | Đang đổi lần đăng ký, lần thi hay quyết định nào? |
| Phiên bản đối tượng | Trạng thái này cũ hay mới hơn trạng thái đã biết? |
| Loại thông điệp | Đây là trạng thái đầy đủ hay chỉ là một thay đổi cần trạng thái trước? |
| Mã giao dịch/quyết định nghiệp vụ | Các bản tin khác nhau có thuộc cùng một quyết định không? |
| Thời điểm quyết định, thời điểm hiệu lực, thời điểm nhận | Khi nào quyết định được lập, khi nào có hiệu lực, đích biết lúc nào? |
| Phiên bản chương trình và chính sách liên quan | Kết quả được xét theo bộ quy tắc nào? |
| Tham chiếu căn cứ và quyết định bị sửa | Đây là kết quả mới, điều chỉnh hay hủy quyết định trước? |
| Dấu vết xử lý | Đã nhận, đã áp dụng, đã tạo tác động hay đang chờ xử lý? |

### Ba trục thời gian không thay thế cho nhau

- **Thời điểm quyết định:** lúc cơ quan/phân hệ có thẩm quyền lập hoặc phê duyệt kết quả.
- **Thời điểm hiệu lực:** lúc kết quả bắt đầu có hiệu lực nghiệp vụ.
- **Thời điểm nhận:** lúc hệ thống đích tiếp nhận dữ liệu.

Đến muộn được xác định theo thời hạn giao nhận đã thỏa thuận, không phải chỉ do thời điểm quyết định khác thời điểm nhận. Một quyết định có hiệu lực hồi tố có thể hợp lệ nếu chính sách của cơ sở cho phép và có phê duyệt tương ứng.

Không chọn bản tin thắng chỉ bằng thời điểm nhận hoặc đồng hồ máy nguồn. Hai máy có thể lệch giờ; một sự kiện được gửi lại hôm nay vẫn có thể mô tả trạng thái cũ.

### Phiên bản chỉ có ý nghĩa trong phạm vi đã định

Phiên bản 3 của `DK-A1` mới hơn phiên bản 2 của `DK-A1`. Nó không “mới hơn” phiên bản 2 của `DK-B1` theo nghĩa quyết định thứ tự giữa hai sinh viên.

Nếu dùng số thứ tự liên tục để phát hiện thiếu bản tin, hợp đồng phải nói rõ:

- Số thứ tự chạy theo đối tượng nào và có liên tục không.
- Đích có được nhận toàn bộ thay đổi hay chỉ một tập con.
- Có được nhảy phiên bản bằng bản trạng thái đầy đủ hay không.
- Sau khi khôi phục hoặc chuyển hệ thống, số phiên bản có tiếp tục, đổi mốc hay đặt lại.

Một khoảng số không tự động chứng minh mất dữ liệu nếu luồng chỉ gửi một số loại sự kiện.

## 5. Quy tắc xử lý ba nhóm bất thường

### 5.1. Gửi lặp: nhận nhiều lần, tác động một lần

Đối chiếu cả nhận diện sự kiện và ý nghĩa nghiệp vụ:

| Trường hợp | Cách xử lý |
|---|---|
| Cùng mã sự kiện, cùng nội dung nghiệp vụ | Ghi nhận lần giao lại, không áp dụng tác động lần nữa |
| Cùng mã sự kiện nhưng nội dung nghiệp vụ khác | Cách ly do xung đột định danh; không âm thầm chọn bản sau |
| Mã sự kiện khác nhưng cùng quyết định và cùng kết quả | Ghi quan hệ trùng nghiệp vụ, không phát sinh nghĩa vụ mới |
| Cùng đối tượng và phiên bản nhưng hai kết quả khác nhau | Chờ nguồn có thẩm quyền xác minh hoặc phát hành bản sửa hợp lệ |
| Cùng sinh viên, học phần nhưng khác lần đăng ký/lần thi hợp lệ | Xử lý như các đối tượng riêng, không loại trùng |

So sánh nội dung nghiệp vụ không có nghĩa là so sánh từng ký tự của thông điệp. Trường “lần gửi” hoặc “thời điểm giao lại” có thể thay đổi mà quyết định không đổi. Ngược lại, thay đổi số tiền, trạng thái hoặc căn cứ quyết định là khác biệt có ý nghĩa.

Ví dụ: quyết định hủy `QH-071` làm phát sinh một yêu cầu điều chỉnh học phí. Hai lần nhận `QH-071` không tạo hai khoản hoàn. Một quyết định điều chỉnh bổ sung `QH-072` phải được xem xét riêng và có quan hệ với quyết định trước, không bị loại chỉ vì cùng sinh viên.

### 5.2. Sai thứ tự: bảo vệ trạng thái mới, nhưng không bỏ mọi dữ liệu cũ

Cần phân biệt hai dạng thông điệp:

- **Trạng thái đầy đủ:** mô tả đủ trạng thái hiện tại tại phiên bản được chỉ rõ. Có thể cho phép áp dụng phiên bản 3 trước phiên bản 2 nếu hợp đồng bảo đảm tính đầy đủ và nguồn có thẩm quyền.
- **Thay đổi từng bước:** chỉ mô tả chuyển đổi, chẳng hạn “giảm một suất” hoặc “điều chỉnh thêm 0,5 điểm”. Không được áp dụng khi thiếu căn cứ trước đó; cần chờ, lấy bổ sung hoặc xử lý ngoại lệ.

Với bản tin cũ:

- Không cho ghi đè trạng thái mới của cùng đối tượng.
- Vẫn lưu dấu vết để chứng minh lịch sử, bổ sung căn cứ còn thiếu hoặc đối soát tác động chưa được xử lý.
- Không mặc định bỏ hết mọi trường. Nếu thông điệp chứa nhiều đối tượng có phiên bản độc lập, phải đối chiếu theo từng đối tượng đã được định nghĩa trong hợp đồng.
- Không tái kích hoạt quyền học từ bản xác nhận cũ sau khi lần đăng ký đã hủy.

Một thông điệp cũ không đổi trạng thái hiện tại nhưng có thể giải thích vì sao đã phát sinh khoản thu trước đó. Lịch sử quyết định và trạng thái hiện tại là hai nhu cầu khác nhau.

### 5.3. Đến muộn: xét hiệu lực và mốc chốt, không sửa ngầm

Khi nhận bản tin sau mốc chốt, cần trả lời:

1. Nó chỉ đến muộn trong vận chuyển hay quyết định cũng được ban hành sau hạn?
2. Quyết định có hiệu lực cho kỳ học và đối tượng nào?
3. Chính sách phiên bản nào cho phép ghi nhận hoặc điều chỉnh?
4. Dữ liệu nào đã công bố, đã thu tiền hoặc đã dùng để xét tốt nghiệp?
5. Cần cập nhật bình thường, mở quy trình điều chỉnh hay từ chối có lý do?

Ví dụ, điểm sau phúc khảo của một lần thi có thể đã được phê duyệt hợp lệ nhưng tới kho bảng điểm sau khi đã phát hành bảng điểm. Đích không nên tự tạo lần thi mới, cũng không nên im lặng sửa bản bảng điểm đã phát hành. Nó cần ghi nhận phiên bản kết quả mới và thực hiện quy trình điều chỉnh/phát hành lại theo chính sách của cơ sở.

Thời hạn chờ, thẩm quyền mở kỳ đã khóa và cơ chế thông báo cho sinh viên phải được nêu cụ thể theo cơ sở và phiên bản chính sách, không dùng một con số mặc định cho mọi trường.

## 6. Đối soát trạng thái và đối soát tác động phải tách biệt

Một lần đăng ký “đã hủy” chưa đủ để kết luận công việc liên thông đã hoàn tất. Có thể LMS còn quyền học, tài chính chưa ghi điều chỉnh và báo cáo còn đếm sinh viên đó.

Nên có ít nhất hai lớp kết quả:

| Lớp | Ví dụ |
|---|---|
| Trạng thái học vụ đã áp dụng | `DK-A1 = CANCELLED, revision = 3` |
| Tác động theo quyết định | Thu hồi quyền lớp, điều chỉnh nghĩa vụ học phí, cập nhật danh sách lớp |

Mỗi tác động cần một nhận diện ổn định và trạng thái riêng, chẳng hạn “chưa yêu cầu”, “đã yêu cầu”, “đã xác nhận”, “lỗi cần xử lý”. Khi tác động thất bại, chỉ tiếp tục phần còn thiếu. Không phát lại toàn bộ quyết định như một quyết định mới.

Một phản hồi “đã nhận bản tin” cũng không đồng nghĩa với:

- Đã cập nhật trạng thái học vụ.
- Đã hoàn tiền.
- Đã cấp hoặc thu hồi quyền LMS.
- Đã cập nhật bảng điểm chính thức.

Vì vậy, báo cáo đối soát cần cho thấy **đã nhận**, **đã chấp nhận nghiệp vụ** và **đã hoàn tất tác động** là các mốc riêng.

### Tranh suất cuối và danh sách chờ

Chỉ nguồn được phân quyền quản lý đăng ký mới quyết định ai giữ suất cuối và ai được lên từ danh sách chờ. Đích không suy ra điều đó bằng thứ tự bản tin tới.

Nếu một giao dịch nguồn vừa hủy đăng ký của An vừa xác nhận người đứng đầu danh sách chờ là Bình:

- Liên kết các thay đổi bằng mã giao dịch/quyết định chung.
- Không tự gọi “cấp lại suất” mỗi lần nhận bản tin xác nhận.
- Phân biệt chênh lệch tạm thời do chỉ nhận một phần giao dịch với lỗi vượt sức chứa đã được nguồn xác nhận.
- Nếu cần công bố một ảnh chụp danh sách hoàn chỉnh, chờ đủ nhóm thay đổi hoặc lấy danh sách nguồn tại một mốc đối soát xác định.
- Không kết luận đủ/chưa đủ suất từ tổng số dòng lịch sử đăng ký; chỉ đếm các trạng thái giữ suất theo chính sách.

### Tiên quyết, trùng lịch và công nhận tín chỉ

Một quyết định công nhận tín chỉ tới muộn có thể làm rõ căn cứ tiên quyết của một lần đăng ký. Điều đó không cho phép đích tự xét lại hàng loạt lần đăng ký bằng chương trình mới nhất.

Hồ sơ ngoại lệ phải giữ được chương trình áp dụng cho khóa, phiên bản điều kiện, lịch học được dùng khi ra quyết định và quan hệ với quyết định công nhận. Nếu phải đánh giá lại, đó là một quy trình nghiệp vụ được giao thẩm quyền, có quyết định kết quả mới. Nó không phải tác dụng phụ của việc phát lại bản tin.

## 7. Sản phẩm mẫu: bản hủy đến trước bản xác nhận

### 7.1. Dữ kiện và chính sách giả định

Tại Cơ sở A:

- Khóa K26 dùng chương trình `CT-K26-v2`.
- Kỳ `HK2027-1`, học phần `CSDL`, lớp học phần `CSDL-01`, sức chứa 30.
- Quy định đăng ký `A-DK-v3` có hiệu lực cho kỳ này: trạng thái xác nhận giữ suất; yêu cầu và chờ không giữ suất; hủy giải phóng suất; danh sách chờ được nguồn xét theo thứ tự đã duyệt.
- Trong khoảng thời gian của tình huống, có 29 lần đăng ký khác đang được xác nhận. Chúng không đổi trong bài.
- Trước lượt nhận lúc 09:03, đích đang biết `DK-A1` phiên bản 1 ở trạng thái yêu cầu và `DK-B1` phiên bản 1 ở trạng thái chờ, đứng đầu danh sách chờ. Đây là ảnh cục bộ chưa cập nhật đủ: tại nguồn, Bình được đưa vào hàng chờ lúc 09:01, sau khi An đã được xác nhận; bản xác nhận của An chưa tới đích.
- Nguồn xác nhận đã kiểm tra tiên quyết theo `CT-K26-v2`, kết quả được công nhận và lịch học áp dụng; không có ngoại lệ chưa duyệt.
- Các bản tin dưới đây là **trạng thái đầy đủ**, được phép cập nhật nhảy phiên bản. Phiên bản cũ vẫn được lưu vào lịch sử.
- Thời gian giao nhận thông thường được hai hệ thống thỏa thuận không quá 5 phút. Đây chỉ là giả định của bài.

Trình tự quyết định ở nguồn:

| Thời điểm quyết định | Kết quả tại nguồn | Số suất đã giữ |
|---|---|---:|
| 09:00 | `DK-A1` phiên bản 2 được xác nhận, nhận suất cuối | 30 |
| 09:01 | `DK-B1` phiên bản 1 được đưa vào danh sách chờ; bản tin này đã tới đích trước 09:03 | 30 |
| 09:02 | An hủy, `DK-A1` phiên bản 3; Bình được chuyển sang xác nhận, `DK-B1` phiên bản 2 | 30 |

Hai thay đổi lúc 09:02 thuộc giao dịch `T-90`. Trong bài này, thời điểm hiệu lực bằng thời điểm quyết định. Mã quyết định hủy của An là `QH-071`.

Thứ tự đích nhận:

| Lượt | Thời điểm nhận | Bản tin |
|---:|---|---|
| 1 | 09:03 | `E-A3`: `DK-A1`, phiên bản 3, đã hủy, giao dịch `T-90` |
| 2 | 09:04 | `E-B2`: `DK-B1`, phiên bản 2, xác nhận, giao dịch `T-90` |
| 3 | 09:08 | `E-A2`: `DK-A1`, phiên bản 2, xác nhận |
| 4 | 09:09 | Gửi lại đúng `E-A3`, nội dung nghiệp vụ không đổi |
| 5 | 09:10 | `E-A3-R`: mã sự kiện mới nhưng vẫn là `QH-071`, `DK-A1` phiên bản 3, cùng kết quả |

Lượt 3 đến muộn vì vượt 5 phút so với 09:00 và cũng đến sai thứ tự. Lượt 1 và 2 không đến muộn theo giả định, dù lượt 1 tới trước bản xác nhận phiên bản 2.

### 7.2. Cách xử lý và kết quả đối soát

| Lượt | Xử lý đúng |
|---:|---|
| 1 | Áp dụng trạng thái đầy đủ phiên bản 3 cho `DK-A1`; ghi lịch sử hủy và các tác động theo `QH-071`; đánh dấu nhóm `T-90` chưa đủ để kết luận danh sách cuối cùng |
| 2 | Áp dụng phiên bản 2 của `DK-B1`; đối chiếu đủ hai thành phần của `T-90`; Bình giữ suất, không còn ở hàng chờ của lớp này |
| 3 | Lưu bản xác nhận cũ vào lịch sử; không đổi An thành xác nhận, không cấp lại quyền lớp và không tạo nghĩa vụ mới |
| 4 | Nhận diện giao lại cùng sự kiện; không chạy tác động hủy lần nữa |
| 5 | Nhận diện trùng quyết định nghiệp vụ; liên kết với `QH-071`; không tạo yêu cầu điều chỉnh học phí thứ hai |

Kết quả cuối:

- `DK-A1`: đã hủy, phiên bản 3.
- `DK-B1`: xác nhận, phiên bản 2.
- Số suất giữ: **29 + 1 = 30**, không phải 31.
- Việc hủy của An không được biến thành phép “trừ một suất” lần nữa khi nhận bản lặp.
- Khoản điều chỉnh theo `QH-071` có tối đa một tác động cho từng loại nghĩa vụ đã định danh. Việc đã thực sự hoàn tiền hay chưa phải kiểm tra phản hồi tài chính, không suy từ trạng thái hủy.
- Lượt 3 được ghi nhận là giao muộn và sai thứ tự, nhưng không làm sai danh sách cuối.

Đích ban đầu chưa từng đếm An là người giữ suất. Vì vậy, khi nhận phiên bản hủy, không được lấy tổng cục bộ 29 rồi trừ một thành 28. Cần cập nhật tập thành viên giữ suất theo trạng thái của từng lần đăng ký, thay vì cộng trừ mù theo thông điệp nhận được.

Nếu `E-A3` chỉ chứa “giảm một suất” mà không có trạng thái đầy đủ, cách xử lý lượt 1 phải đổi: chờ căn cứ còn thiếu hoặc lấy lại dữ liệu nguồn. Không được áp dụng quy tắc nhảy phiên bản của tình huống này cho mọi loại thông điệp.

### 7.3. Phiếu đầu ra hoàn chỉnh của lần đối soát DC-A-01

Chuyên viên lập DC-A-01 cho Cơ sở A, HK2027-1, CSDL-01, CT-K26-v2 và A-DK-v3, chỉ bao phủ năm lượt nhận đã liệt kê. Lấy kết quả nguồn của giao dịch T-90 và lịch sử liên quan làm căn cứ, đồng thời kiểm tra giả định 29 lần đăng ký khác không thay đổi. Bản DK-B1 v1 đã được tiếp nhận từ trước không tính thêm vào số lượt của cửa sổ này.

| Thành phần DC-A-01 | Đầu ra có thể kiểm chứng |
|---|---|
| Phạm vi dữ liệu | Cơ sở A; HK2027-1; CSDL-01; CT-K26-v2; A-DK-v3; T-90; QH-071 |
| Dấu vết tiếp nhận | 5 lượt trong bảng, 4 mã sự kiện phân biệt; E-A3 giao lại một lượt, E-A3-R là mã khác cho cùng kết quả hủy |
| Trạng thái nguồn cần đối chiếu | DK-A1 v3 đã hủy; DK-B1 v2 xác nhận; 29 lần đăng ký xác nhận còn lại không đổi |
| Trạng thái hiện tại ở đích sau lượt 5 | DK-A1 v3 đã hủy; DK-B1 v2 xác nhận; không làm An sống lại từ E-A2 |
| Tập giữ suất và sức chứa | 29 người khác + Bình = 30; An và bản ghi lịch sử không thêm vào tập hiện tại; sức chứa vẫn 30 |
| Nhóm giao dịch | T-90 đủ hai thành phần A3 và B2 sau lượt 2; trước đó chưa được công bố là danh sách cuối của nhóm |
| Giao muộn / sai thứ tự | E-A2 quyết định 09:00, nhận 09:08: muộn theo ngưỡng 5 phút và cũ hơn A3; giữ lịch sử, không tạo lại quyền lớp |
| Tác động cần theo dõi | QH-071 nhận diện một điều chỉnh cho từng loại nghĩa vụ được hợp đồng xác định; giao lại không tạo yêu cầu thứ hai |
| Điều chưa thể kết luận | Chưa có phản hồi tài chính hoặc LMS trong dữ kiện; không ghi “đã hoàn tiền” hoặc “đã thu hồi quyền” chỉ từ bảng nhận |
| Bàn giao / điều kiện đóng | Nguồn đào tạo xác nhận trạng thái và nhóm T-90; chủ LMS/tài chính xác nhận tác động hoặc quyết định xử lý tương ứng; phiếu giữ liên kết lịch sử và kết quả từng đầu việc |

Kết quả đầu-cuối của **đối soát trạng thái** là tập hiện tại khớp nguồn tại phạm vi đã xác nhận. Phần **đối soát tác động** còn mở tới khi có phản hồi có thẩm quyền. Phiếu cho phép bàn giao đúng các đầu việc còn thiếu mà không giả định những thao tác chưa có chứng cứ đã xảy ra. Mỗi lần kiểm tra tiếp theo phải ghi mốc nguồn mới và quan hệ với DC-A-01, không sửa mất lịch sử năm lượt này.

**Ba lựa chọn thiết kế và lý do:**

1. **Cập nhật tập thành viên thay cho cộng/trừ theo số lần nhận.** Đích lúc đầu chưa đếm An, nên hủy không thể giảm 29 thành 28. Tính từ trạng thái từng lần đăng ký giữ được kết quả 30 khi Bình được xác nhận.
2. **Dùng cả khóa sự kiện và khóa tác động.** E-A3 gửi lại cùng mã được nhận diện ở lớp giao nhận; E-A3-R khác mã nhưng cùng QH-071 được đối chiếu ở lớp nghiệp vụ. Chỉ một trong hai lớp không ngăn được mọi tác động lặp của ca này.
3. **Tách hoàn tất nhóm, trạng thái và tác động.** T-90 đầy đủ giúp chứng minh người giữ suất; nó không phải biên nhận hoàn tiền. Ba trục riêng làm rõ cơ quan nào cần trả chứng cứ trước khi đóng từng phần.

**Nhánh ngoại lệ.** Nếu A3 chỉ là thay đổi “giảm một suất”, DC-A-01 chuyển đầu việc tương ứng sang thiếu căn cứ thay vì áp dụng nhảy phiên bản; lấy bổ sung hoặc ảnh trạng thái được nguồn chấp nhận rồi mới tính lại. Nếu xuất hiện bản cùng mã E-A3 nhưng xác nhận thay vì hủy, giữ trạng thái đã xác minh và cách ly bản xung đột, không chọn bản tới sau. Nếu tài chính đã xác nhận điều chỉnh còn LMS lỗi thu hồi, tiếp tục đúng đầu việc LMS; không phát sinh thêm điều chỉnh tài chính để thử lại quyền lớp.

## 8. Quy trình đối soát từ phát hiện tới đóng chênh lệch

Sơ đồ dưới đây mô tả việc ra quyết định của lần đối soát, không thay hợp đồng dữ liệu và thẩm quyền của từng hệ thống.

```mermaid
flowchart TD
    A["Chọn phạm vi, mốc nguồn và chính sách"] --> B["Đối chiếu nguồn, danh tính và khóa sự kiện"]
    B --> C{"Định danh hoặc nội dung xung đột?"}
    C -->|Có| D["Cách ly, giao chủ nguồn xác minh"]
    D -->|Có căn cứ hợp lệ| B
    C -->|Không| E{"Giao lại hoặc trùng tác động đã biết?"}
    E -->|Có| F["Liên kết lịch sử, không thực hiện thêm tác động"]
    E -->|Không| G["Kiểm tra phiên bản và loại thông điệp"]
    G --> H{"Đủ căn cứ và được phép áp dụng?"}
    H -->|Chưa đủ| I["Bổ sung dữ liệu hoặc xin xử lý theo thẩm quyền"]
    I -->|Đã đủ| G
    H -->|Đã đủ| J["Cập nhật đúng đối tượng, bảo toàn lịch sử"]
    F --> K["Đối chiếu nhóm thay đổi và tập giữ suất"]
    J --> K
    K --> L["Đối chiếu quyền học, tài chính và bảng điểm riêng"]
    L --> M{"Tác động đã có bằng chứng hoàn tất?"}
    M -->|Chưa| N["Giữ phần thiếu, tiếp tục đúng đầu việc"]
    N --> L
    M -->|Đủ| O["Đóng phần chênh lệch, lưu căn cứ và người xác nhận"]
```

### Bước 1: Chọn phạm vi và mốc so sánh

Chốt cơ sở, kỳ học, loại đối tượng và mốc dữ liệu của nguồn. Hai báo cáo lấy ở hai thời điểm khác nhau không thể mặc định được kỳ vọng giống hệt nhau.

Mốc đối soát có thể là phiên bản xuất dữ liệu, mã đợt hoặc mốc xác nhận do nguồn cấp. Nếu một phía vẫn tiếp tục thay đổi, phải tách phần thay đổi sau mốc thay vì gán tất cả là lỗi.

### Bước 2: Đối chiếu danh tính và lịch sử nhận

Tìm bản ghi thiếu, mã không ánh xạ được, sự kiện lặp, xung đột cùng phiên bản và nhóm giao dịch chưa đủ. Không chỉ so tổng số dòng.

Đối với bản ghi hủy, vẫn cần giữ dấu vết nhận diện theo chính sách lưu trữ. Nếu xóa mất dấu vết quá sớm, bản tin xác nhận cũ có thể làm đối tượng xuất hiện lại.

### Bước 3: Đối chiếu trạng thái và căn cứ nghiệp vụ

So từng đối tượng theo nguồn có thẩm quyền:

- Lần đăng ký đang giữ suất nào và theo quyết định nào?
- Bản điểm thuộc lần thi nào, đã qua phúc khảo hay chưa?
- Công nhận tín chỉ áp dụng cho chương trình/khóa nào?
- Phiên bản chính sách đã được dùng đúng chưa?
- Có trạng thái mới ở đích nhưng chưa có ở nguồn có thẩm quyền hay không?

### Bước 4: Đối chiếu tác động

Đối soát riêng quyền học, nghĩa vụ học phí, tiền thực thu/hoàn và kết quả bảng điểm. Kiểm tra cả tác động thiếu lẫn tác động trùng.

Một tác động được thử lại nhiều lần vẫn có thể chỉ là một nghĩa vụ. Báo cáo phải phân biệt số lần thử, số nghĩa vụ và số lần thực hiện được xác nhận.

### Bước 5: Phân loại và giao người xử lý

| Nhóm chênh lệch | Cách giải quyết phù hợp |
|---|---|
| Giao lặp đã nhận diện, không sai tác động | Đóng tự động kèm bằng chứng |
| Bản tin cũ, trạng thái hiện tại đúng | Lưu lịch sử, ghi chỉ tiêu giao nhận |
| Thiếu trạng thái/căn cứ bắt buộc | Lấy bổ sung hoặc gửi lại đúng dữ liệu qua cơ chế đã được phép |
| Cùng phiên bản nhưng khác kết quả | Chủ dữ liệu nguồn xác minh; không chọn theo thời gian nhận |
| Điểm/học phí tới sau mốc khóa | Chuyển quy trình điều chỉnh theo chính sách cơ sở |
| Tác động trùng hoặc thiếu | Chủ nghiệp vụ xác nhận biện pháp khắc phục và kiểm tra kết quả thực hiện |
| Thiếu một phần giao dịch đổi suất | Hoàn tất đối chiếu nhóm hoặc lấy ảnh chụp nguồn tại mốc thống nhất |

Bản ghi ngoại lệ nên có đối tượng, mốc đối soát, trạng thái nguồn/đích, phiên bản, chính sách, tác động liên quan, mức ảnh hưởng, người xử lý và bằng chứng đóng.

### Bước 6: Khắc phục và kiểm chứng lại

Phát lại dữ liệu phải giữ nhận diện nguồn và nhận diện tác động. Không đổi mã để “đi qua kiểm tra lặp”. Trước khi phát lại một đợt lớn, xác định rõ có chạy lại tác động ra hệ thống khác hay chỉ xây lại dữ liệu hiển thị.

Chỉ đóng ngoại lệ khi kiểm tra lại thấy trạng thái đúng và tác động liên quan đã được xác nhận hoặc có quyết định xử lý rõ ràng. “Đã gửi lại” chưa phải kết quả đóng.

## 9. Tiêu chí nghiệm thu cần đưa vào yêu cầu

1. Nhận cùng sự kiện xác nhận đăng ký nhiều lần không làm tăng số suất, số nghĩa vụ học phí hoặc số tài khoản được cấp quyền.
2. Nhận cùng mã sự kiện với nội dung nghiệp vụ khác phải tạo ngoại lệ, không ghi đè im lặng.
3. Hai mã sự kiện cho cùng một quyết định hủy không sinh hai khoản điều chỉnh.
4. Nhận bản hủy trạng thái đầy đủ phiên bản 3 trước bản xác nhận phiên bản 2 không làm sống lại đăng ký khi bản cũ tới.
5. Thiếu phiên bản trước của một thông điệp dạng thay đổi từng bước phải được phát hiện theo hợp đồng, không tự suy ra dữ liệu thiếu.
6. Tranh suất cuối được quyết định tại nguồn quản lý đăng ký; thứ tự tới LMS không quyết định người giữ suất.
7. Học lại có lần đăng ký mới và thi lại có lần thi mới theo chính sách không bị xóa như dữ liệu lặp.
8. Phúc khảo cập nhật đúng kết quả được quyết định, không tạo sai lần thi và không sửa ngầm tài liệu đã phát hành.
9. Công nhận tín chỉ tới muộn giữ đúng chương trình áp dụng cho khóa và căn cứ quyết định; không áp dụng chính sách mới nhất một cách mặc định.
10. Tác động thất bại có thể tiếp tục riêng mà không lặp lại tác động đã hoàn tất.
11. Báo cáo tại cùng mốc so sánh nêu được bản ghi thiếu, thừa, cũ, xung đột và tác động chưa hoàn tất, không chỉ đưa tổng số.
12. Mỗi ngoại lệ đã đóng có bằng chứng nguồn, căn cứ chính sách, kết quả khắc phục và người/quy trình chịu trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| So tổng bản tin gửi và nhận rồi kết luận dữ liệu đúng | Một bản lặp che một bản thiếu, hoặc số người bằng nhau nhưng khác thành viên | So từng khóa đối tượng tại cùng mốc; xuất tập thiếu, thừa, xung đột và kết quả tác động riêng |
| Dùng sinh viên + học phần để loại mọi bản lặp | Gộp mất lần học lại hoặc lần thi hợp lệ; lịch sử và điểm có thể bị xóa | Giữ cơ sở, lần đăng ký và lần thi; chỉ loại tác động lặp trên đúng quyết định đã xác định |
| Để bản tới sau ghi đè bản đang có | E-A2 có thể làm sống lại An sau A3, làm sai suất và quyền lớp | So phiên bản trong cùng đối tượng; ghi lịch sử bản cũ mà không thay trạng thái hiện tại |
| Nhảy phiên bản cho mọi dạng dữ liệu | Áp dụng thay đổi từng bước khi thiếu dữ kiện trước sẽ sai số suất hoặc điểm | Hợp đồng chỉ rõ snapshot đầy đủ hay delta; thiếu căn cứ thì chờ hoặc lấy bổ sung, không tự cộng trừ |
| Đổi mã sự kiện khi phát lại để tránh báo lặp | Cùng quyết định có thể tạo lần thu/hoàn mới; mất liên kết đối soát | Giữ nhận diện sự kiện gốc và khóa tác động; ghi từng lần thử dưới cùng đầu việc |
| Gán nhận thành công thành đã hoàn tiền hoặc đã thu hồi quyền | Nhầm giao nhận với kết quả nghiệp vụ ở hệ thống đích | Đòi phản hồi xác nhận từ chủ tác động; thử lại phần lỗi riêng, không chạy lại phần đã xong |
| Áp chính sách khóa mới khi điểm hoặc công nhận đến muộn | Từ chối hoặc thông qua sai hồ sơ theo chương trình không áp dụng | Giữ chương trình của khóa, mốc hiệu lực và thẩm quyền điều chỉnh; đánh giá lại chỉ theo quy trình được cho phép |

## Bài thực hành

Các bài là những nhánh độc lập; không cộng dồn tác động giữa các bài.

### Bài 1. Một đăng ký, hai lần giao

Ca độc lập tại Cơ sở A theo A-DK-v3: lớp CSDL-03 sức chứa 20, trước thay đổi có 18 lần đăng ký xác nhận, không có ai đang hủy. Nguồn xác nhận DK-C1 v2 cho Cúc và gửi bản trạng thái đầy đủ E-C2 hai lần, nội dung nghiệp vụ giống nhau. Mỗi lần đăng ký xác nhận có một nghĩa vụ học phí theo mã lần đăng ký; thông tin hạn thu và số tiền đã được nguồn có thẩm quyền cung cấp, không cần tính số tiền trong bài.

Yêu cầu: nêu số lượt nhận, số sự kiện phân biệt, tập giữ suất sau nhận và số nghĩa vụ tối đa được tạo mới cho DK-C1. Chỉ rõ vì sao hai biên nhận chưa chứng minh đã thu tiền.

### Bài 2. Phân loại ba bản tin sau T-90

Dùng dữ kiện ở mục 7. Sau lượt 5, phát sinh thêm ba bản tin độc lập:

- **X:** `E-A3` được gửi lại nhưng trạng thái đổi thành “xác nhận”, vẫn ghi phiên bản 3 và không có quyết định sửa mới.
- **Y:** An có lần đăng ký mới `DK-A2` vào lớp `CSDL-02`; nguồn gửi trạng thái chờ phiên bản 1, theo đúng chính sách `A-DK-v3`. Chưa có suất được cấp cho lần đăng ký mới.
- **Z:** Quyết định phúc khảo `PK-018` cho lần thi `LT-C1` của một sinh viên khác tới sau khi bảng điểm đã phát hành. Quyết định có phê duyệt hợp lệ; chưa biết quy trình điều chỉnh bảng điểm của cơ sở.

Hãy xác định:

1. Bản tin nào được áp dụng, cách ly hoặc chờ quy trình bổ sung?
2. Số suất giữ của `CSDL-01` có đổi không?
3. Có được tạo lần thi mới từ Z không?
4. Cần bổ sung thông tin gì trước khi kết luận Z đã hoàn tất liên thông?

### Bài 3. Bản sửa đầy đủ và bản tăng từng bước

Hai nhánh độc lập ở một kết quả cùng lần thi LT-D1: đích đang có v1, điểm 5,0. Hợp đồng D cho phép nhảy phiên bản bằng trạng thái đầy đủ từ nguồn khảo thí có thẩm quyền; bản thay đổi từng bước chỉ áp dụng sau đủ phiên bản liền trước, không có cơ chế gộp bước tự động. Chưa có bảng điểm được phát hành.

- Nhánh 3A nhận v3 đầy đủ, điểm 7,0, quyết định phúc khảo cuối đã được duyệt; sau đó v2 đầy đủ, điểm 6,0 mới tới.
- Nhánh 3B chỉ nhận delta v3 “tăng 1,0 so với v2”, chưa có v2 và chưa biết giá trị điểm ở v2.

Yêu cầu: lập trạng thái và hành động cho mỗi lượt của 3A; cho biết 3B có thể ghi 6,0 từ 5,0 + 1,0 không, cần lấy căn cứ gì và còn giữ trạng thái hiện tại thế nào. Không tự tạo lần thi mới.

### Bài 4. Thiết kế phiếu xử lý tác động còn thiếu

Ca độc lập tại Cơ sở A: DK-E1 v4 đã hủy theo QH-E1, nguồn đào tạo xác nhận hợp lệ theo A-DK-v3 và CT-K26-v2. Tài chính đã ghi đúng một điều chỉnh HP-E1, có xác nhận hoàn tất; LMS đã tiếp nhận nhưng thu hồi quyền lớp lỗi, quyền học vẫn đang bật. Một lần phát lại E-E4 giữ nguyên sự kiện và nội dung. Chưa có quyết định khác, không có thay đổi lịch hoặc chương trình cần đánh giá lại.

Yêu cầu: thiết kế ít nhất bốn bước từ phát hiện tới đóng phiếu, hai tiêu chí Given–When–Then cho phát lại và hoàn tất quyền, cùng danh sách bằng chứng tối thiểu. Nêu phần nào được tiếp tục, phần nào không được thực hiện lần hai và vì sao chưa thể đóng chỉ từ biên nhận LMS.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 2 lượt nhận nhưng chỉ 1 sự kiện phân biệt E-C2. Đích thêm Cúc đúng một lần vào tập giữ suất, nên có 18 + 1 = 19 suất, không phải 20. Tối đa một nghĩa vụ mới cho DK-C1 theo phạm vi đã cho; lần giao lại liên kết vào lịch sử, không tạo nghĩa vụ thứ hai. Số lượt nhận hoặc tạo nghĩa vụ không trả lời tiền đã được thu hay chưa; cần phản hồi giao dịch thực tế từ tài chính.

**Bài 2.** Đối chiếu bốn yêu cầu của đề:

- **X:** cách ly do cùng nhận diện sự kiện và phiên bản nhưng khác kết quả; không đổi `DK-A1` khỏi trạng thái hủy. Cần nguồn xác minh và, nếu thực sự sửa quyết định, phát hành dữ liệu sửa có thẩm quyền.
- **Y:** áp dụng cho `DK-A2` như đối tượng mới, không loại trùng với `DK-A1`. Trạng thái chờ không giữ suất theo chính sách giả định.
- **Z:** tiếp nhận quyết định và liên kết đúng `LT-C1`; chuyển xử lý điều chỉnh theo chính sách. Không tự tạo lần thi mới hoặc tự sửa bản bảng điểm đã phát hành.
- Số suất giữ của `CSDL-01` vẫn là **30**. Y thuộc lớp khác và chưa được xác nhận; X không phải quyết định hợp lệ để đổi danh sách.
- Với Z, cần chính sách điều chỉnh áp dụng, phiên bản kết quả hiện có, tài liệu đã phát hành chịu ảnh hưởng, thẩm quyền xử lý và bằng chứng cập nhật/phát hành lại hoặc quyết định xử lý tương ứng. Nhận bản tin thành công chưa đủ để đóng việc.

**Bài 3.** 3A: v3 đầy đủ có căn cứ được chấp nhận nên trạng thái hiện tại thành v3/7,0; v2 tới sau chỉ bổ sung lịch sử, không hạ điểm về 6,0 và không phát tác động sửa lần hai. 3B: không được ghi 6,0, vì delta phụ thuộc v2 chứ không nói tăng so với v1. Giữ kết quả hiện tại v1/5,0 kèm chênh lệch chờ căn cứ, không coi đó là kết quả cuối đã đối soát. Lấy v2 được nguồn xác nhận hoặc snapshot đầy đủ có thẩm quyền rồi áp dụng đúng hợp đồng; lưu quan hệ quyết định và giữ LT-D1 là cùng lần thi.

**Bài 4.** (1) Lập phiếu cho DK-E1/QH-E1 với mốc, CT-K26-v2, A-DK-v3, trạng thái nguồn/đích và hai đầu việc HP-E1, thu hồi quyền. (2) Đối chiếu HP-E1 đã hoàn tất, không tạo thêm điều chỉnh khi E-E4 tới lại. (3) Chuyển đúng đầu việc quyền LMS cho đơn vị vận hành được giao, giữ liên kết yêu cầu cũ và theo dõi lần thử; không tạo hủy mới. (4) Kiểm tra quyền thực sự đã thu hồi, lưu xác nhận của LMS rồi mới đóng phần lỗi; nếu chưa thực hiện được, giữ mở hoặc ghi kết luận xử lý có thẩm quyền. **Given** E-E4 được phát lại với cùng nội dung, **When** tiếp nhận, **Then** vẫn một HP-E1, DK-E1 vẫn v4 đã hủy và lỗi quyền còn được theo dõi. **Given** LMS xác nhận đúng quyền của DK-E1 đã thu hồi, **When** kiểm tra lại cùng phạm vi, **Then** đóng phần quyền và lưu bằng chứng, không thay lịch sử tài chính. Bằng chứng gồm nhận diện sự kiện/quyết định, khóa từng tác động, trạng thái nguồn có thẩm quyền, xác nhận HP-E1, lỗi và kết quả quyền, chính sách, mốc và người xử lý; chỉ chia sẻ dữ liệu cần cho trách nhiệm tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã sinh viên và học phần chưa đủ để kết luận hai bản ghi là lặp?
2. Khóa sự kiện và khóa tác động giải quyết hai loại nhầm lẫn nào?
3. Tại sao cùng giá trị phiên bản 3 của hai lần đăng ký không xác định được ai giữ suất cuối?
4. Khi nào có thể nhận v3 trước v2, và tại sao điều đó không tự áp dụng cho delta?
5. Điểm phúc khảo đến sau khi bảng điểm phát hành khác một bản xác nhận đăng ký cũ ở chỗ nào?
6. Vì sao xác nhận “đã gửi lại” chưa đủ để đóng phiếu chênh lệch?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Một học phần có thể được đăng ký học lại ở kỳ khác, hoặc cùng lần đăng ký có nhiều lần thi hợp lệ. Phải xác định cơ sở và đơn vị học vụ trước, nếu gộp theo sinh viên + học phần sẽ làm mất lịch sử hoặc kết quả hợp lệ.
2. Khóa sự kiện nhận ra cùng lần thay đổi được giao nhiều lần; khóa tác động nhận ra cùng nghĩa vụ hoặc quyết định có thể xuất hiện qua nhiều sự kiện khác nhau. Hai lớp kết hợp mới tránh được việc đổi mã sự kiện rồi tạo tác động trùng.
3. Phiên bản chỉ so trong cùng phạm vi đối tượng được hợp đồng xác định. Người giữ suất cuối do nguồn quản lý đăng ký quyết định theo sức chứa và thứ tự chờ đã duyệt, không do số phiên bản hoặc thứ tự bản tin đến LMS.
4. Có thể khi trạng thái đầy đủ, có thẩm quyền và hợp đồng cho phép nhảy phiên bản. Delta cần trạng thái trước để hiểu phép biến đổi; áp lên một nền không đúng sẽ cho kết quả khác dù số tăng/giảm nhìn hợp lý.
5. Phúc khảo là quyết định mới có hiệu lực cần được liên kết vào đúng kết quả và xử lý đầu ra đã phát hành theo chính sách. Bản xác nhận cũ không đảo trạng thái hiện tại, nhưng vẫn lưu để đối soát lịch sử; không loại tất cả dữ liệu nhận muộn như nhau.
6. Gửi là một bước giao nhận, còn trạng thái và tác động ở đích có thể vẫn sai hoặc chưa xong. Cần kiểm chứng lại trên cùng mốc/phạm vi, nhận bằng chứng hoàn tất hoặc kết luận xử lý có thẩm quyền cho phần còn mở.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi khóa đối soát có cơ sở, đối tượng học vụ, kỳ và ánh xạ định danh đủ căn cứ.
- [ ] Phân biệt học phần, lớp học phần, lần đăng ký, lần thi và quyết định công nhận; không loại trùng sai đơn vị.
- [ ] Mốc nguồn, thời điểm hiệu lực, thời điểm nhận và ngưỡng giao nhận được nêu riêng.
- [ ] Phiên bản chỉ được so trong cùng đối tượng/phạm vi; kiểm tra mốc đặt lại nếu nguồn chuyển hệ thống.
- [ ] Mỗi thông điệp được phân loại trạng thái đầy đủ hoặc thay đổi từng bước trước khi cho nhảy phiên bản.
- [ ] Cùng sự kiện khác nội dung tạo ngoại lệ, không ghi đè im lặng; mã khác cùng tác động vẫn được đối chiếu.
- [ ] Tập giữ suất đúng sau hủy và lên chờ; bản xác nhận cũ không làm sống lại lần đăng ký đã hủy.
- [ ] Nhóm giao dịch được đối chiếu đủ phần trước khi công bố ảnh danh sách hoàn chỉnh.
- [ ] Quyền LMS, nghĩa vụ tài chính, tiền thực thu/hoàn và bảng điểm có bằng chứng trạng thái riêng.
- [ ] Thử lại chỉ tiếp tục phần thiếu; không tạo thêm nghĩa vụ hoặc bỏ qua xác minh bằng cách đổi mã.
- [ ] Dữ liệu sau mốc khóa hoặc ảnh hưởng tài liệu đã phát hành đi đúng quy trình của cơ sở và chương trình áp dụng.
- [ ] Phiếu đóng giữ nguồn, chính sách, kết quả kiểm chứng, trách nhiệm và bằng chứng; dữ liệu cá nhân chỉ tới đúng người xử lý.

## Kết luận

Đối soát liên thông giáo dục bắt đầu từ đúng danh tính học vụ và đúng thẩm quyền quyết định. Gửi lặp được kiểm soát bằng nhận diện sự kiện lẫn nhận diện tác động; sai thứ tự được xử lý bằng phiên bản và dạng dữ liệu; đến muộn được xét theo hiệu lực cùng chính sách của cơ sở. Khi tách được trạng thái hiện tại, lịch sử quyết định và tác động liên hệ, hệ thống có thể sửa chênh lệch mà không làm sai suất học, điểm, học phí hoặc quyền lợi của người học.

## Tài liệu tham khảo

Các chính sách A-DK-v3, CT-K26-v2 và ngưỡng 5 phút là giả định học tập. Những tài liệu dưới đây hỗ trợ hợp đồng liên thông và dấu vết, không tự xác lập quyền công nhận điểm, phân suất, hoàn tiền hoặc mở kỳ đã khóa của cơ sở đào tạo.

1. **CloudEvents, Specification v1.0.2, Context Attributes.** Tra ý nghĩa nhận diện nguồn và sự kiện để phân biệt lần giao lại với sự kiện khác; đặc tả định dạng sự kiện không tự bảo đảm tác động học vụ hoặc tài chính chỉ chạy một lần và không định nghĩa thứ tự nghiệp vụ giữa hai sinh viên. [Bản đặc tả của dự án CloudEvents](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md).
2. **1EdTech, OneRoster Version 1.2.** Tra các mô hình và cơ chế trao đổi danh sách lớp, ghi danh, kết quả giữa SIS và LMS để chốt đúng đối tượng, nhận diện và phạm vi hợp đồng. Đặc tả hướng tới K-12; khi tham khảo cho giáo dục đại học Việt Nam phải thiết kế ánh xạ học phần, lớp học phần và quy tắc riêng, không suy rằng mọi yêu cầu trong bài đã được OneRoster chuẩn hóa. [Trang đặc tả chính thức](https://www.imsglobal.org/spec/oneroster/v1p2/).
3. **W3C, PROV-Overview, Working Group Note.** Tra mô hình nguồn gốc dữ liệu, hoạt động tạo/sửa dữ liệu, trách nhiệm và quan hệ phiên bản để thiết kế chứng cứ đóng phiếu chênh lệch. Đây là tài liệu tổng quan về họ PROV, không thay thẩm quyền học vụ hoặc bằng chứng thực hiện hoàn tiền. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).
