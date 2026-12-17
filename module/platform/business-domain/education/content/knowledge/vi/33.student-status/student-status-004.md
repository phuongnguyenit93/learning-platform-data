# Tiếp nhận trở lại sau thời gian nghỉ

> **Trọng tâm bài học:** Phân tích việc tiếp nhận trở lại như một quyết định học vụ có căn cứ, ngày hiệu lực và lộ trình học tiếp, không chỉ là đổi nhãn trạng thái người học. **Nguyên tắc cốt lõi:** Giữ nguyên lịch sử học tập và chương trình áp dụng cho từng khóa; kiểm tra riêng quyền đăng ký, điều kiện tiên quyết, lịch và sức chứa theo đúng cơ sở đào tạo, phiên bản chính sách.

## Mục tiêu học tập

- Phân biệt trạng thái học tập, trạng thái hồ sơ trở lại, hiệu lực quyết định và quyền đăng ký từng lớp học phần.
- Xác định chương trình áp dụng cho cá nhân, căn cứ tiếp nhận và ngày có thể cấp quyền theo phiên bản chính sách của cơ sở.
- Lập kết quả thẩm định và bộ tiêu chí chấp nhận cho một hồ sơ trở lại từ lúc nộp đến bàn giao có hiệu lực.
- Kiểm chứng điều kiện tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ mà không coi quyết định trở lại là cam kết giữ chỗ.
- Xử lý tác động của học lại, phúc khảo và công nhận tín chỉ mà không xóa lần đăng ký, lần thi cũ hoặc đếm đôi tín chỉ.

## 1. Mục tiêu và phạm vi nghiệp vụ

Tiếp nhận trở lại là quá trình cơ sở đào tạo xác định một người học đã được cho nghỉ tạm thời có đủ điều kiện tiếp tục học hay chưa, tiếp tục từ khi nào và theo lộ trình nào. Kết quả cần dùng được cho việc lập kế hoạch học, đăng ký học phần, xếp lớp, tính học phí và theo dõi tiến độ tốt nghiệp.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài học tập trung vào quyết định học vụ và tác động của quyết định đó. Không lặp lại các kỹ thuật BA cơ bản đã có trong module BUSINESS_ANALYSIS.

Sau bài học, người học cần giải thích được:

- Vì sao “đã nộp đơn trở lại”, “đã được chấp thuận” và “được đăng ký một lớp học phần” là ba kết quả khác nhau.
- Cách xác định chương trình áp dụng cho khóa của người học sau thời gian nghỉ.
- Cách giữ nguyên lịch sử đăng ký, thi, điểm và các quyết định công nhận tín chỉ.
- Cách xử lý trường hợp trở lại giữa kỳ, còn công nợ, chờ phúc khảo hoặc không còn lớp phù hợp.
- Cách kiểm chứng việc chuyển trạng thái mà không làm phát sinh sai lệch ở đăng ký học phần, học phí và hồ sơ tốt nghiệp.

> Mọi tên cơ sở, mã chính sách, ngày tháng và ngưỡng trong các ví dụ dưới đây đều là giả định để học phân tích nghiệp vụ. Khi triển khai thực tế, phải thay bằng quy định và quyết định có thẩm quyền của đúng cơ sở đào tạo, đúng chương trình, đối tượng và phiên bản áp dụng. Bài học không đặt ra một quy chế học vụ chung cho tất cả các trường.

## 2. Xác định đúng đối tượng “trở lại”

Không nên gom tất cả người học đang vắng mặt vào một quy trình duy nhất.

| Tình huống ban đầu | Câu hỏi cần giải quyết | Hướng xử lý cần phân biệt |
|---|---|---|
| Đang nghỉ tạm thời theo quyết định còn hiệu lực | Đã đến hạn hoặc có được trở lại sớm không? | Hồ sơ tiếp nhận trở lại sau nghỉ |
| Đã quá hạn trở lại theo quyết định nghỉ | Có được gia hạn, tiếp nhận muộn hay phải xử lý học vụ khác? | Chuyển người có thẩm quyền xem xét theo chính sách |
| Đang bị đình chỉ học tập | Quyết định đình chỉ đã hết hiệu lực và điều kiện bổ sung đã được đáp ứng chưa? | Quy trình riêng hoặc nhánh riêng nếu quy chế cho phép |
| Đã thôi học hoặc bị buộc thôi học | Cơ sở có quy trình tái tiếp nhận, tuyển sinh lại hay khôi phục riêng không? | Không tự chuyển thành hồ sơ trở lại sau nghỉ |
| Chỉ không đăng ký học phần ở kỳ trước, không có quyết định nghỉ | Trạng thái hồ sơ hiện tại hợp lệ không? | Xác minh và xử lý thiếu thủ tục, không tạo lùi một quyết định nghỉ |
| Đang nghỉ nhưng chỉ hỏi kế hoạch học | Có cần một quyết định ngay không? | Tư vấn, chưa thay đổi trạng thái chính thức |

Điểm kiểm soát đầu tiên là **căn cứ cho lần nghỉ**. Hệ thống phải liên kết hồ sơ trở lại với quyết định nghỉ cụ thể, thời gian được nghỉ và điều kiện trở lại đã ghi trong quyết định.

Một đơn đang chờ bổ sung giấy tờ không được coi là người học đã trở lại. Ngược lại, người học đã được chấp thuận từ một ngày xác định không nên bị gán “chưa trở lại” chỉ vì chưa chọn được lớp.

## 3. Các đối tượng phải giữ tách biệt

### 3.1. Trạng thái và hồ sơ quyết định

Nên mô tả ít nhất ba lớp thông tin:

1. **Trạng thái học tập của người học**: đang học, nghỉ tạm thời, đã thôi học hoặc trạng thái chính thức khác của cơ sở.
2. **Trạng thái xử lý hồ sơ trở lại**: nháp, đã gửi, cần bổ sung, đang thẩm định, chấp thuận, từ chối, rút hồ sơ.
3. **Quyền thực hiện nghiệp vụ ở thời điểm cụ thể**: được đăng ký học phần, được tham dự lớp, được dự thi, được xét tốt nghiệp.

Các lớp này liên quan nhưng không đồng nhất. Một người có thể đã được chấp thuận trở lại, ngày hiệu lực chưa đến, và chưa có quyền tham dự lớp. Một người đang học có thể bị chặn đăng ký do một điều kiện khác, nhưng điều đó không tự hủy quyết định tiếp nhận trở lại.

Trạng thái xử lý hồ sơ cũng không thay thế cho **quyết định chính thức**. Phải biết ai phê duyệt, ngày ban hành, ngày hiệu lực và văn bản nào là căn cứ.

### 3.2. Khóa, chương trình và kỳ học

- **Khóa tuyển sinh** là nhóm tiếp nhận ban đầu của người học. Nghỉ học không tự làm người học chuyển thành khóa tuyển sinh mới.
- **Chương trình áp dụng** xác định học phần, số tín chỉ và các điều kiện cần hoàn thành. Cần có mã và phiên bản, không chỉ tên ngành.
- **Kế hoạch tổ chức giảng dạy hiện tại** cho biết học phần nào đang mở, vào kỳ nào. Đây không nhất thiết là chương trình người học phải hoàn thành.
- **Kỳ học** là khoảng thời gian quản lý đào tạo. Trở lại ở một kỳ mới không làm thay đổi kỳ gốc của các kết quả đã có.

Cần phân biệt “học ghép với khóa sau” và “chuyển sang chương trình của khóa sau”. Học ghép là bố trí tổ chức học; chuyển chương trình là quyết định có thể làm thay đổi nghĩa vụ học tập và cần căn cứ riêng.

### 3.3. Học phần, lớp học phần, lần đăng ký và lần thi

| Đối tượng | Ý nghĩa trong hồ sơ trở lại | Điều không được làm |
|---|---|---|
| Học phần | Đơn vị học thuật, có mã, phiên bản và tín chỉ | Coi hai mã gần giống nhau là tự tương đương |
| Lớp học phần | Một đợt tổ chức học của học phần, có lịch, sức chứa và kỳ học | Khôi phục lớp cũ đã kết thúc thành lớp của kỳ mới |
| Lần đăng ký | Một lần người học đăng ký một lớp học phần, có kết quả xử lý riêng | Dùng lại lần đăng ký cũ cho đợt học lại |
| Lần thi | Một lần đánh giá theo cấu trúc thi của cơ sở, gắn với căn cứ dự thi | Đặt lại toàn bộ số lần thi về 1 khi người học trở lại |
| Kết quả/công nhận tín chỉ | Căn cứ ghi nhận việc đáp ứng yêu cầu chương trình | Nhân đôi tín chỉ khi vừa giữ điểm cũ vừa chuyển đổi tương đương |

Ví dụ, người học đăng ký HP230 ở kỳ trước, thi lần 1 chưa đạt, rồi nghỉ. Khi trở lại, việc phải học lại cả học phần, chỉ thi lại hay được xử lý theo nhánh khác phụ thuộc chính sách của cơ sở và hiệu lực của kết quả cũ. Không thể quyết định chỉ từ trạng thái “đang học”.

## 4. Bộ căn cứ cần chốt trước khi thiết kế luồng

Một quy tắc có thể đúng với khóa này nhưng không đúng với khóa khác. Mỗi quyết định phải truy được bộ căn cứ đã dùng.

| Nhóm căn cứ | Thông tin cần xác định | Ví dụ câu hỏi nghiệp vụ |
|---|---|---|
| Đơn vị và đối tượng áp dụng | Cơ sở/cơ sở thành viên, hệ đào tạo, ngành, khóa, chương trình | Quy định này có áp dụng cho người học vừa học vừa làm không? |
| Quyết định nghỉ | Mã quyết định, khoảng nghỉ, lý do ở mức cần thiết, điều kiện trở lại | Có cho phép trở lại trước hạn không? |
| Chính sách trở lại | Mã, phiên bản, hiệu lực, điều khoản chuyển tiếp | Dùng quy định tại ngày nộp hay ngày xét? |
| Chương trình | Phiên bản đang áp dụng cho cá nhân và căn cứ đổi phiên bản nếu có | Giữ chương trình gốc hay phải lập phương án chuyển đổi? |
| Thời gian học | Cách tính thời gian đã học, thời gian nghỉ và giới hạn được phép | Loại nghỉ này có được loại trừ khi tính thời gian tối đa không? |
| Lịch học vụ | Hạn nộp, ngày xét, thời điểm đăng ký, ngày bắt đầu kỳ | Quyết định ra sau hạn đăng ký thì xử lý ra sao? |
| Học phí và nghĩa vụ khác | Khoản còn phải đối soát, miễn giảm, tài trợ, điều kiện hạn chế | Công nợ chặn tiếp nhận hay chỉ chặn một thao tác cụ thể? |

Không mặc định mọi thời gian nghỉ đều được cộng thêm vào thời gian học tối đa. Phải mô tả rõ loại thời gian nào được tính, được loại trừ hoặc cần quyết định riêng theo phiên bản quy chế.

Nếu chưa xác định được chính sách áp dụng, kết quả thẩm định phải thể hiện “chưa đủ căn cứ”, không tự chọn bản mới nhất vì dễ tra cứu hơn.

## 5. Luồng tiếp nhận từ yêu cầu đến hiệu lực

### 5.1. Chuẩn bị và nộp hồ sơ

Người học chọn lần nghỉ cần kết thúc, kỳ dự kiến trở lại và ngày mong muốn nếu chính sách cho phép. Hệ thống nên hiển thị:

- Thời hạn được nghỉ theo quyết định hiện có.
- Mốc nộp hồ sơ và mốc đăng ký liên quan.
- Những tài liệu cần cho đúng loại hồ sơ.
- Những nghĩa vụ chưa được giải quyết và tác động cụ thể của từng nghĩa vụ.
- Thông báo rõ rằng gửi đơn chưa tạo quyền học hoặc giữ chỗ trong lớp.

Giấy tờ sức khỏe hoặc hoàn cảnh cá nhân chỉ được thu thập khi có căn cứ và cần thiết cho việc xét. Chỉ bộ phận được phân quyền mới xem tài liệu nhạy cảm; cố vấn hoặc bộ phận đăng ký thường chỉ cần biết điều kiện đã được xác nhận hay chưa.

### 5.2. Kiểm tra tính hợp lệ

Bộ phận tiếp nhận xác minh:

1. Đúng người học, đúng hồ sơ và đúng quyết định nghỉ.
2. Không có hồ sơ trở lại đang xử lý trùng phạm vi.
3. Đề nghị thuộc quy trình trở lại, không thuộc tái tuyển sinh hoặc nhánh khác.
4. Mốc thời gian phù hợp hoặc được đưa vào nhánh xét ngoại lệ.
5. Tài liệu bắt buộc đủ, còn giá trị theo quy định áp dụng.

“Cần bổ sung” phải có yêu cầu cụ thể, người chịu trách nhiệm và thời hạn. Nếu cơ sở có giới hạn thời gian chờ bổ sung, cần biết hồ sơ bị đóng, bị từ chối hay được chuyển xử lý khác khi hết hạn.

### 5.3. Thẩm định học vụ và lập phương án tiếp tục

Bộ phận đào tạo phối hợp với đơn vị chuyên môn để xác định:

- Chương trình còn áp dụng được và có đủ kế hoạch tổ chức hoàn thành hay không.
- Học phần đã đạt, chưa đạt, đang tranh chấp điểm hoặc đang chờ công nhận.
- Học phần ngừng mở, đổi mã, thay đổi số tín chỉ hoặc thay đổi điều kiện tiên quyết.
- Số thời gian còn được học và khả năng hoàn thành lộ trình.
- Các lớp có thể đăng ký trong kỳ dự kiến, không biến phương án dự kiến thành chỗ đã được giữ.
- Những điều kiện cần hoàn tất trước khi được đăng ký, được dự thi hoặc được xét tốt nghiệp.

Nếu học phần cũ không còn mở, đầu ra cần có phương án rõ: học lớp tương đương đã được phê duyệt, mở lớp bổ sung nếu được cho phép, học ở kỳ khác, hoặc trình thẩm quyền giải quyết. Không sửa lịch sử điểm để làm cho chương trình mới “khớp” với hồ sơ cũ.

### 5.4. Ra quyết định

Kết quả có thể là chấp thuận, từ chối, chấp thuận kèm điều kiện hoặc yêu cầu bổ sung theo tập trạng thái của cơ sở. Đối với chấp thuận kèm điều kiện, phải làm rõ:

- Điều kiện là điều kiện để quyết định có hiệu lực hay điều kiện cho một nghiệp vụ sau đó.
- Hạn hoàn tất và người xác nhận.
- Nếu không hoàn tất thì quyền nào bị dừng, có cần quyết định mới hay không.
- Cơ sở nào và ai có thẩm quyền cho ngoại lệ.

Ví dụ, “đã tiếp nhận trở lại, chưa được đăng ký vì chưa xác nhận điều kiện tài chính” khác với “chưa tiếp nhận cho đến khi hoàn thành điều kiện”. Không gộp hai kết quả vào một nhãn “có điều kiện” mà không giải thích.

### 5.5. Có hiệu lực và bàn giao

Ngày ban hành có thể khác ngày hiệu lực. Cần lưu cả hai và cách xử lý trong khoảng chờ:

- Quyết định ngày 10/08 có hiệu lực từ 16/08 không cho phép tự ghi người học đã trở lại ngày 10/08.
- Nếu cần cho đăng ký trước ngày bắt đầu học, chính sách phải quy định ngày được đăng ký hoặc cơ chế cấp quyền sớm.
- Khi đến ngày hiệu lực, cập nhật trạng thái học tập đúng khoảng thời gian; không xóa đoạn nghỉ đã được ghi nhận.
- Chuyển thông tin cần thiết đến đăng ký học phần, quản lý lớp, học phí và các bộ phận liên quan.
- Theo dõi các tác động chưa hoàn tất, không chỉ đánh dấu hồ sơ “xong” sau khi tạo văn bản.

Nếu một bộ phận cập nhật chậm, phải nhận biết được người học đã có quyết định hợp lệ nhưng chưa được cấp quyền tương ứng. Việc gửi lại cùng một quyết định không được tạo thêm lần tiếp nhận hoặc thu thêm một khoản học phí.

### 5.6. Sơ đồ kiểm soát quyết định và quyền đăng ký

```mermaid
flowchart TD
    A["Nộp hồ sơ gắn với quyết định nghỉ"] --> B{"Đúng phạm vi và đủ tài liệu?"}
    B -->|Thiếu tài liệu| C["Yêu cầu bổ sung có thời hạn"]
    C --> B
    B -->|Không thuộc quy trình| D["Chuyển nhánh xử lý phù hợp"]
    B -->|Đủ và đúng| E["Thẩm định chính sách, chương trình và lộ trình"]
    E --> F{"Đủ căn cứ để chấp thuận?"}
    F -->|Không| G["Ghi kết quả chưa đủ căn cứ hoặc từ chối có lý do"]
    F -->|Có| H["Ban hành quyết định và ngày hiệu lực"]
    H --> I{"Đã có hiệu lực và đủ điều kiện hiệu lực?"}
    I -->|Chưa| J["Chờ hiệu lực, không tự cấp quyền sớm"]
    J --> I
    I -->|Rồi| K["Ghi đoạn trạng thái và bàn giao quyền tương ứng"]
    K --> L["Kiểm tra từng yêu cầu đăng ký lớp học phần"]
    L --> M{"Tiên quyết, lịch, sức chứa và hạn mức đạt?"}
    M -->|Đạt| N["Tạo lần đăng ký mới hợp lệ"]
    M -->|Không đạt| O["Từ chối đúng lý do hoặc vào danh sách chờ hợp lệ"]
```

Nhánh thiếu tài liệu quay lại kiểm tra hồ sơ; nhánh chưa có hiệu lực chỉ quay lại khi tới mốc hoặc điều kiện được xác nhận. Việc chấp thuận hồ sơ không đi thẳng tới cấp chỗ: lớp học phần là một lần kiểm tra độc lập, còn danh sách chờ không phải đăng ký thành công.

## 6. Chuyển tiếp chương trình và kết quả học tập

### 6.1. Giữ chương trình gốc khi có căn cứ

Nếu người học thuộc CT-K25-v1 và quy chế cho phép tiếp tục theo chương trình đó, việc trở lại trong năm có CT-K27-v1 không tự chuyển chương trình. Cần kiểm tra khả năng tổ chức những học phần còn thiếu của CT-K25-v1.

Một bảng đối chiếu hữu ích gồm:

| Yêu cầu của chương trình áp dụng | Bằng chứng hiện có | Phương án sau trở lại |
|---|---|---|
| Học phần đã đạt, kết quả còn được sử dụng | Điểm chính thức và phiên bản học phần | Giữ kết quả, không yêu cầu học lại chỉ vì đổi kỳ |
| Học phần chưa đạt | Lần đăng ký và kết quả liên quan | Học lại/thi lại đúng nhánh quy định |
| Học phần chưa học, không còn mở | Quyết định thay thế/tương đương nếu có | Xác định lớp thay thế hoặc chờ phương án được duyệt |
| Tín chỉ học ngoài cơ sở | Hồ sơ và quyết định công nhận | Chỉ tính vào yêu cầu đã được công nhận |
| Kết quả đang phúc khảo | Hồ sơ phúc khảo và trạng thái điểm | Dùng trạng thái điểm theo quy định trong lúc chờ |

### 6.2. Nếu phải chuyển chương trình

Không nên chỉ thay mã chương trình ở hồ sơ cá nhân. Phương án chuyển cần chỉ ra:

- Căn cứ và ngày hiệu lực của việc chuyển.
- Từng yêu cầu cũ được đáp ứng bằng yêu cầu nào ở chương trình mới.
- Kết quả nào giữ nguyên, quy đổi, cần học bổ sung hoặc không được tính.
- Cách xử lý chênh lệch tín chỉ, thang điểm và học phần tự chọn.
- Ảnh hưởng đến điều kiện tiên quyết, thời gian còn lại và xét tốt nghiệp.
- Việc thông báo cho người học và xác nhận theo quy trình cơ sở yêu cầu.

Một kết quả có thể đáp ứng một nhóm yêu cầu thay vì tương đương một-một với học phần mới. Vì vậy, tổng tín chỉ đạt trong bảng điểm không tự chứng minh đã đáp ứng đủ cấu trúc tốt nghiệp.

### 6.3. Phúc khảo và công nhận tín chỉ đang chờ

Hồ sơ trở lại không tự giải quyết thay hồ sơ phúc khảo hay công nhận tín chỉ. Phải tách:

- Quyết định cho phép tiếp tục học.
- Kết quả xác nhận tín chỉ đã tích lũy.
- Kết quả kiểm tra điều kiện của từng lần đăng ký.

Nếu một điểm sau phúc khảo thay đổi từ chưa đạt thành đạt, cần đánh giá lại các quyết định bị ảnh hưởng, chẳng hạn kế hoạch học lại hoặc điều kiện tiên quyết. Không tự xóa một lần đăng ký học lại đã phát sinh; phải đi theo quy trình điều chỉnh/hủy tương ứng, kể cả tác động học phí.

Nếu công nhận tín chỉ bị thu hồi hoặc điều chỉnh, cũng cần rà lại các quyền đã cấp dựa trên kết quả đó theo chính sách, thay vì âm thầm sửa dữ liệu nguồn.

## 7. Đăng ký sau trở lại: kiểm tra lại từng lớp

Được tiếp nhận trở lại chỉ mở đường để người học tham gia quy trình đăng ký. Với mỗi lớp học phần, vẫn cần kiểm tra tại thời điểm đăng ký:

1. Người học có quyền đăng ký ở kỳ đó và trong đợt đó.
2. Học phần đáp ứng chương trình áp dụng hoặc được phép học ngoài chương trình.
3. Điều kiện tiên quyết/song hành được thỏa mãn bằng kết quả hợp lệ.
4. Lớp còn chỗ, đúng đối tượng và chưa khóa đăng ký.
5. Lịch không trùng theo quy tắc của cơ sở, bao gồm phạm vi tuần học nếu cần.
6. Số tín chỉ đăng ký nằm trong hạn mức hoặc đã có ngoại lệ.
7. Tình trạng học lại/cải thiện không vi phạm điều kiện của cơ sở.
8. Các hạn chế tài chính hoặc học vụ liên quan đã được xử lý đúng phạm vi.

### Suất cuối và danh sách chờ

Hai người học cùng được tiếp nhận trở lại không tạo ra hai suất cho một chỗ cuối. Kiểm tra còn chỗ phải đi cùng việc ghi nhận giữ/nhận chỗ theo một thao tác nhất quán. Kết quả hợp lệ chỉ có một người nhận suất cuối nếu lớp không được tăng sức chứa.

Người còn lại có thể vào danh sách chờ nếu cơ sở hỗ trợ. Cần xác định thứ tự, thời điểm hết hiệu lực đề nghị nhận chỗ và cách kiểm tra lại điều kiện khi đến lượt. Được vào danh sách chờ không có nghĩa là đã có lần đăng ký thành công hay đã được tính học phí như người có chỗ.

Trở lại sau nghỉ có được ưu tiên nhận chỗ hay không là một quy tắc riêng, không được ngầm suy ra từ nhu cầu bắt kịp tiến độ.

### Trùng lịch và lớp học ghép

Nếu người học học cùng nhiều khóa để bù chương trình, khả năng trùng lịch cao hơn. Không chỉ so tên thứ hoặc tiết học: cần xét thời gian thực tế, tuần bắt đầu/kết thúc và các thành phần bắt buộc như thực hành.

Một quyết định tiếp nhận trở lại không thay thế phê duyệt ngoại lệ trùng lịch. Nếu được cho phép ngoại lệ, cần lưu người duyệt, căn cứ và phạm vi; không bỏ kiểm tra lịch cho toàn bộ hồ sơ.

## 8. Học phí và các nghĩa vụ khi trở lại

Việc đổi trạng thái học tập không tự chứng minh phải thu lại toàn bộ học phí hoặc đã hết công nợ. Phải phân biệt:

- Khoản của kỳ/lần đăng ký trước khi nghỉ.
- Khoản đã thanh toán, được bảo lưu, hoàn lại hoặc còn tranh chấp.
- Khoản phát sinh từ các lần đăng ký mới sau trở lại.
- Chính sách học phí áp dụng theo khóa, chương trình, kỳ hoặc quyết định cụ thể.
- Điều kiện phục hồi học bổng, tài trợ, miễn giảm nếu có.

Ví dụ, học phần đã hủy hợp lệ trước khi nghỉ có thể được xử lý tài chính khác với học phần người học đã hoàn thành một phần. Không phục hồi một khoản đã được hoàn chỉ vì khôi phục trạng thái “đang học”.

Cần trả lời rõ ai xác nhận công nợ và tác động của kết quả xác nhận:

| Kết quả đối soát | Tác động cần mô tả |
|---|---|
| Không còn nghĩa vụ cản trở | Cho phép tiếp tục theo các điều kiện khác |
| Có khoản phải trả, chính sách cho nợ có hạn | Lưu hạn hoàn tất và phạm vi quyền được cấp |
| Có khoản đang khiếu nại | Xử lý theo quy trình tranh chấp, không tự coi đã trả hoặc đã vi phạm |
| Có hạn chế đăng ký theo chính sách | Chặn đúng thao tác và ghi lý do, không tự chuyển sang thôi học |

## 9. Sản phẩm mẫu: trở lại nhưng chưa thể đăng ký mọi lớp

### 9.1. Dữ kiện giả định

Cơ sở đào tạo Tân Minh có chính sách **HT-2027.1**, được giả định áp dụng cho trường hợp dưới đây. Đây là quy tắc minh họa, không đại diện quy định của một trường có thật.

- Người học **SV02516**, khóa tuyển sinh **K25**, chương trình cá nhân **CT-K25-v1**.
- Quyết định **NG-041** cho nghỉ hai kỳ của năm học 2026–2027 và dự kiến trở lại học kỳ 1 năm học 2027–2028.
- Người học nộp hồ sơ **TL-018** ngày 02/08/2027; hạn nộp thông thường là 05/08/2027.
- Kỳ mới bắt đầu ngày 30/08/2027; đăng ký thông thường từ 16/08 đến 22/08/2027.
- Quyết định **TN-018** ban hành ngày 10/08/2027, cho trở lại có hiệu lực từ 16/08/2027. Các điều kiện để quyết định có hiệu lực đã được xác nhận.
- HT-2027.1 cho phép SV02516 tiếp tục CT-K25-v1; việc học ghép với K27 không làm đổi khóa tuyển sinh hay chương trình cá nhân.
- Hồ sơ đã được xác nhận còn đủ thời gian học theo cách tính của HT-2027.1; không có hạn chế tài chính đối với đợt đăng ký này.
- HP101 đã đạt và là điều kiện tiên quyết của HP210.
- HP220 cần HP120. Người học có hồ sơ **CN-017** xin công nhận kết quả học ngoài cơ sở cho HP120, chưa có quyết định tại ngày 16/08.
- HT-2027.1 không cho đăng ký có điều kiện khi hồ sơ công nhận còn chờ.
- Hai lớp HP210-A và HP220-A cùng học thứ Hai, 08:00–10:00, cùng các tuần 1–15 của kỳ; cơ sở không cho ngoại lệ trùng lịch trong tình huống này.
- Lớp HP210-A còn đúng một chỗ lúc 09:00 ngày 16/08; một người học khác cũng gửi yêu cầu nhận chỗ.
- Lớp HP210-B còn chỗ, học thứ Ba, 08:00–10:00, cùng các tuần 1–15.
- Lớp có danh sách chờ; thứ tự theo thời điểm yêu cầu hợp lệ, không ưu tiên riêng cho người trở lại sau nghỉ.
- Trước khi nghỉ, SV02516 có lần đăng ký **DK-230-01** của HP230 và một lần thi **TH-230-01** có điểm chính thức 3,0; đang có hồ sơ phúc khảo **PK-009**.
- Theo HT-2027.1, điểm dưới 5,0 chưa đạt; kết quả phúc khảo được duyệt sẽ thay thế điểm chính thức của lần thi đó và phải lưu dấu vết. Trong lúc chờ, dùng điểm chính thức hiện có.
- Học lại HP230 tạo lần đăng ký mới. Trong tình huống này, nếu phúc khảo làm kết quả cũ thành đạt thì người học được rút lần học lại trước hạn điều chỉnh, với xử lý học phí theo quy tắc đã được cơ sở quy định.

### 9.2. Phân tích từng thời điểm

| Thời điểm | Kết luận đúng từ dữ kiện | Điều chưa được phép suy ra |
|---|---|---|
| Ngày 02/08 | Hồ sơ TL-018 đã được gửi đúng hạn | Người học đã có quyền đăng ký |
| Ngày 10/08 | Đã có quyết định TN-018, chờ ngày hiệu lực | Trạng thái đã trở lại từ ngày ban hành |
| Ngày 16/08 | Quyết định có hiệu lực, có thể kiểm tra đăng ký từng lớp | Được tự động nhận chỗ ở HP210-A hoặc đăng ký HP220 |
| Khi xin HP220 trước công nhận | Chưa đủ điều kiện HP120 theo quy tắc giả định | Giấy tờ đang chờ tương đương với tín chỉ đã được công nhận |
| Khi tranh suất cuối HP210-A | Chỉ một yêu cầu hợp lệ nhận chỗ; yêu cầu còn lại xử lý theo quy tắc chờ | Cả hai cùng nhận thành công vì cùng thấy “còn 1 chỗ” |

Giả sử SV02516 không nhận được suất HP210-A, người học có thể giữ lựa chọn danh sách chờ theo quy định hoặc chọn HP210-B nếu được phép. Nếu chọn B thành công, cần xử lý vị trí chờ A đúng quy tắc của cơ sở để tránh nhận trùng hai lớp của cùng học phần.

Ngày 18/08/2027, nếu quyết định CN-017 được duyệt và xác nhận đáp ứng HP120 trong CT-K25-v1, SV02516 có thể được kiểm tra lại điều kiện HP220. Kết quả công nhận không tự tạo một lần đăng ký HP220-A.

Nếu SV02516 đã đăng ký HP210-A, lớp HP220-A sẽ bị từ chối vì trùng lịch dù điều kiện tiên quyết đã đạt. Nếu đã đăng ký HP210-B và không có ràng buộc khác, xung đột nêu trong dữ kiện không còn; vẫn phải kiểm tra sức chứa HP220-A tại thời điểm đăng ký.

Ngày 19/08/2027, giả sử PK-009 được duyệt, điểm TH-230-01 thành 5,2. Kết quả mới vẫn thuộc lần thi cũ, lần đăng ký DK-230-01 và kỳ cũ. Nếu SV02516 đã tạo lần đăng ký học lại DK-230-02, hệ thống phải đưa lần đăng ký mới vào quy trình rút/điều chỉnh được quy định, không xóa DK-230-01 hoặc đổi kỳ của điểm 5,2.

### 9.3. Những kết quả phải giữ nhất quán

- SV02516 vẫn thuộc K25 và CT-K25-v1, trừ khi có một quyết định khác hợp lệ.
- Đoạn nghỉ theo NG-041 vẫn tồn tại trong lịch sử.
- TN-018 không cam kết một lịch học đầy đủ hay một chỗ cụ thể.
- CN-017 chỉ được dùng từ thời điểm và phạm vi được công nhận theo quyết định.
- PK-009 cập nhật kết quả đánh giá, không tạo thêm 5,2 điểm ở kỳ mới.
- Tổng tín chỉ dùng cho tiến độ/tốt nghiệp không được đếm đôi do công nhận hoặc do học lại.
- Học phí của DK-230-02 được điều chỉnh theo trạng thái rút thực tế và chính sách, không phụ thuộc vào việc người học “vừa trở lại” một cách chung chung.

### 9.4. Đầu ra hoàn chỉnh: biên bản kết quả và tiêu chí chấp nhận

Biên bản dưới đây chọn **nhánh minh họa cụ thể**: SV02516 không nhận được suất cuối HP210-A và đăng ký HP210-B thành công ngày 16/08; hồ sơ CN-017 và PK-009 lần lượt được duyệt ngày 18/08 và 19/08 như các giả định ở mục 9.2. Không suy ra HP220-A còn chỗ hoặc người học đã đăng ký HP230 khi chưa có giao dịch chứng minh.

| Thành phần kết quả | Nội dung bàn giao cho các bộ phận |
|---|---|
| Tiếp nhận | TL-018 được giải quyết bằng TN-018; ban hành 10/08/2027, có hiệu lực 16/08/2027; liên kết NG-041, cơ sở Tân Minh và HT-2027.1 |
| Trạng thái và chương trình | Ghi đoạn trở lại từ 16/08; giữ đoạn nghỉ trước đó, khóa K25 và CT-K25-v1; không đổi sang CT-K27-v1 chỉ vì học ghép |
| HP210 | Không nhận suất A; đăng ký B thành công với một lần đăng ký mới. Nếu trước đó đã vào chờ A, xử lý vị trí chờ theo quy tắc của cơ sở, không tự xác nhận thêm chỗ A |
| HP220 trước 18/08 | Từ chối yêu cầu do chưa có công nhận đáp ứng HP120; giữ kết quả từ chối và lý do, không đổi TN-018 thành từ chối tiếp nhận |
| HP220 từ 18/08 | CN-017 đã công nhận đáp ứng HP120 trong CT-K25-v1; B không trùng lịch A của HP220 theo dữ kiện. Yêu cầu đăng ký mới vẫn phải kiểm tra chỗ, thời hạn và các điều kiện khác; chưa có căn cứ ghi thành công |
| HP230 từ 19/08 | Ghi điểm chính thức 5,2 vào TH-230-01, thuộc DK-230-01 và kỳ cũ; lưu điểm trước phúc khảo và căn cứ PK-009. Nếu DK-230-02 tồn tại thì mở xử lý rút/điều chỉnh trước hạn, không xóa lịch sử |
| Tài chính và tiến độ | Không phát sinh thu chỉ vì đổi trạng thái. Đối soát phí của đăng ký mới và khoản điều chỉnh nếu có; chỉ tính tín chỉ đáp ứng chương trình một lần theo quy tắc áp dụng |
| Việc còn chờ | Bộ phận đăng ký xác nhận kết quả yêu cầu HP220 nếu phát sinh; bộ phận đào tạo theo dõi điều chỉnh HP230 nếu có học lại; bộ phận tài chính đối soát kết quả điều chỉnh thực tế |

Bộ tiêu chí chấp nhận đi kèm làm rõ cả kết quả thành công và ngoại lệ:

| Mã | Given — dữ kiện đã có | When — tác vụ | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC01 | TN-018 hợp lệ nhưng mới là 12/08, không có cơ chế cấp quyền sớm | SV02516 yêu cầu đăng ký | Không cấp quyền từ TN-018 trước 16/08; nêu mốc hiệu lực, không hứa giữ chỗ |
| AC02 | Đến 16/08, điều kiện hiệu lực đã xác nhận | Bàn giao TN-018 cho hệ thống đăng ký, kể cả gửi lại cùng quyết định | Ghi đúng đoạn trạng thái và quyền theo chính sách, không tạo thêm quyết định hay đăng ký |
| AC03 | CN-017 còn chờ và HT-2027.1 không cho đăng ký có điều kiện | Yêu cầu HP220-A | Từ chối do thiếu căn cứ tiên quyết HP120; không coi biên nhận là tín chỉ đã công nhận |
| AC04 | HP210-A chỉ còn một chỗ và có hai yêu cầu hợp lệ cạnh tranh | Xác nhận nhận chỗ | Tối đa một yêu cầu nhận chỗ; yêu cầu còn lại có kết quả hết chỗ hoặc chờ theo quy tắc, không tăng sức chứa ngầm |
| AC05 | Đã đăng ký HP210-A và CN-017 đã được duyệt | Yêu cầu HP220-A | Từ chối vì trùng lịch tuần 1–15, dù tiên quyết đã đạt; đây là nhánh ngoại lệ khác với nhánh chọn B |
| AC06 | PK-009 sửa TH-230-01 từ 3,0 thành 5,2 và DK-230-02 đã phát sinh | Đối chiếu lộ trình và học phí | Giữ kết quả ở lần thi cũ, xử lý lần học lại theo điều kiện rút đã nêu; không đếm đôi tín chỉ hay tự hoàn tiền khi chưa xác nhận quy tắc tài chính |

**Vì sao thiết kế như vậy?**

1. **Tách hiệu lực và giao dịch:** TN-018 quyết định khả năng trở lại, còn mỗi yêu cầu nhận chỗ có kết quả riêng. Nhờ đó xử lý chậm hoặc hết chỗ không làm sai trạng thái học vụ.
2. **Chốt chương trình cá nhân:** CT-K25-v1 là căn cứ kiểm tra HP120, HP210 và HP220; lấy lịch giảng dạy của K27 thay thế chương trình sẽ dẫn đến công nhận sai hoặc học bù sai.
3. **Giữ nguồn gốc kết quả:** Phúc khảo thay đổi kết quả lần thi TH-230-01; học lại là DK-230-02. Tách chúng giúp giải thích vì sao rút học lại, điều chỉnh phí và cập nhật tiến độ mà không mất lịch sử.
4. **Không chốt sớm kết quả chưa biết:** Công nhận được duyệt chỉ gỡ một rào cản, không chứng minh lớp còn chỗ; biên bản ghi rõ việc còn chờ để tránh biến kế hoạch thành đăng ký giả.

## 10. Ngoại lệ cần có nhánh xử lý rõ

### Trở lại sớm

Kiểm tra cơ sở có cho phép hay không, phần thời gian nghỉ còn lại được kết thúc thế nào và ngày nào có thể bắt đầu quyền học. Không sửa ngày kết thúc quyết định nghỉ cũ mà không giữ lịch sử quyết định điều chỉnh.

### Nộp sau hạn hoặc quyết định ra muộn

Phân biệt người học nộp muộn với hồ sơ nộp đúng hạn nhưng cơ sở xử lý chậm. Cần có thẩm quyền cho đăng ký bổ sung, giới hạn ảnh hưởng đến việc theo kịp lớp, và cách tính phí. Chấp thuận trở lại không tự vượt qua mọi mốc khóa lớp.

### Trở lại giữa kỳ

Cần xác định có được tham gia kỳ hiện tại không, có đủ thời lượng và điều kiện đánh giá không, lớp nào còn nhận được và ai chấp thuận. Nếu không thể vào lớp giữa kỳ, cơ sở có thể tiếp nhận theo ngày phù hợp và lập kế hoạch cho kỳ sau theo quy định. Không tự gán quyền dự thi cho học phần người học chưa đáp ứng điều kiện học.

### Chương trình cũ dừng tổ chức

Cần quyết định về lộ trình còn lại, học phần thay thế và trách nhiệm tư vấn trước khi người học phải đăng ký. Nếu chưa có phương án được duyệt, thể hiện rõ điểm chờ và người giải quyết, không mặc định đưa sang chương trình mới.

### Không trở lại sau khi đã được chấp thuận

Có thể tồn tại quyết định có hiệu lực nhưng người học không đăng ký hoặc không tham gia. Cần mốc theo dõi và quy trình xử lý theo chính sách. Không tự coi đơn xin trở lại là đơn xin nghỉ tiếp.

### Rút hoặc điều chỉnh quyết định

Nếu chưa có nghiệp vụ phát sinh, vẫn phải lưu việc rút và căn cứ. Nếu đã có đăng ký, thanh toán hoặc đánh giá, cần xác định cách xử lý từng phát sinh trước khi kết luận đã hoàn tất. Không xóa quyết định để “quay lại như chưa có gì”.

## 11. Dữ liệu tối thiểu và khả năng giải thích quyết định

Hồ sơ nên đủ để trả lời vì sao một người được hoặc chưa được trở lại mà không phải mở toàn bộ dữ liệu nhạy cảm.

| Nhóm dữ liệu | Nội dung cốt lõi |
|---|---|
| Định danh | Người học, cơ sở, hệ đào tạo, ngành, khóa |
| Căn cứ nghỉ | Quyết định nghỉ và khoảng thời gian liên quan |
| Yêu cầu | Mã hồ sơ, ngày nộp, kỳ/ngày đề nghị, tài liệu cần thiết |
| Bộ quy tắc | Chính sách và phiên bản, phạm vi áp dụng, điều khoản ngoại lệ/chuyển tiếp |
| Phương án học | Chương trình áp dụng, kết quả đối chiếu, phần cần học bổ sung |
| Quyết định | Kết quả, người có thẩm quyền, ngày ban hành, ngày hiệu lực, điều kiện |
| Tác động | Quyền đăng ký, bàn giao trạng thái, các việc còn chờ và người phụ trách |
| Dấu vết | Ai thay đổi gì, khi nào, từ giá trị nào sang giá trị nào và vì căn cứ nào |

Cần giữ được cả **thời điểm hiệu lực nghiệp vụ** và **thời điểm ghi nhận vào hệ thống**. Một quyết định nhập ngày 18/08 nhưng có hiệu lực ngày 16/08 phải được giải thích theo cả hai mốc; nhập trễ không được làm mất dấu các giao dịch đã bị từ chối ngày 16/08.

Thông báo từ chối một lớp nên nêu đúng nguyên nhân đang kiểm tra: “chưa có công nhận đáp ứng HP120”, “hết chỗ” hoặc “trùng lịch với HP210-A”. Không trả lời chung “không đủ điều kiện trở lại” khi quyết định tiếp nhận đã hợp lệ.

Chỉ người có nhiệm vụ mới xem được lý do nghỉ chi tiết. Danh sách lớp và giảng viên không nhất thiết cần biết bệnh án, hoàn cảnh gia đình hoặc nội dung tài liệu thẩm định.

## 12. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các tiêu chí sau cần được hiệu chỉnh theo chính sách cơ sở, không phải bộ quy tắc mặc định.

| Ca kiểm chứng | Kết quả mong đợi |
|---|---|
| Hồ sơ đúng hạn, đủ căn cứ và được duyệt | Có quyết định và ngày hiệu lực rõ; giữ lịch sử nghỉ |
| Quyết định chưa đến ngày hiệu lực | Không cấp quyền sớm nếu chưa có căn cứ cấp quyền sớm |
| Có hai yêu cầu gửi trùng cho cùng lần nghỉ | Không có hai lần tiếp nhận có hiệu lực chồng nhau; yêu cầu trùng được xử lý rõ |
| Hồ sơ không thuộc loại nghỉ tạm thời | Không tự chạy luồng tiếp nhận thông thường; chuyển đúng quy trình |
| CT-K27-v1 đang tổ chức, cá nhân vẫn dùng CT-K25-v1 | Kiểm tra yêu cầu theo chương trình cá nhân; không tự đổi khóa |
| Công nhận tín chỉ đang chờ | Không dùng như kết quả đã được công nhận nếu chính sách không cho phép |
| Công nhận đã duyệt, lớp trùng lịch | Không bỏ qua kiểm tra trùng lịch |
| Hai yêu cầu tranh một suất cuối | Tối đa một lần đăng ký nhận chỗ; người còn lại có kết quả rõ |
| Danh sách chờ đến lượt nhưng điều kiện người học thay đổi | Kiểm tra lại trước khi xác nhận chỗ, theo quy tắc danh sách chờ |
| Học lại sau thời gian nghỉ | Tạo lần đăng ký mới; giữ lần đăng ký và lần thi cũ |
| Phúc khảo hoàn tất sau khi đã đăng ký học lại | Cập nhật đúng kết quả gốc; xử lý lần học lại theo quy trình điều chỉnh |
| Thông báo bàn giao được gửi lại | Không nhân đôi quyết định, quyền, đăng ký hoặc khoản thu |
| Điều chỉnh ngày hiệu lực sau khi đã có giao dịch | Có thẩm quyền, dấu vết và phương án xử lý các giao dịch bị ảnh hưởng |

Cần kiểm chứng cả trường hợp bị chặn đúng và trường hợp đủ điều kiện được thực hiện thành công. Một hệ thống chặn hết mọi yêu cầu cũng không đáp ứng nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi thẳng từ nghỉ sang đang học khi nhận đơn | Nhầm yêu cầu với quyết định; người học được đăng ký khi chưa đủ thẩm quyền | Sai: TL-018 gửi ngày 02/08 là đang học → Đúng: lưu đã gửi, chờ TN-018 có hiệu lực 16/08 |
| Dùng bản quy chế mới nhất hoặc quy định của trường khác cho mọi hồ sơ | Không chốt phạm vi áp dụng; thời gian học còn lại và điều kiện trở lại có thể bị tính sai | Lưu cơ sở, đối tượng, mã phiên bản, hiệu lực và điều khoản chuyển tiếp; nếu chưa xác định được thì ghi chưa đủ căn cứ |
| Đồng nhất học ghép với đổi khóa hoặc chương trình | Lấy kế hoạch tổ chức lớp thay yêu cầu tốt nghiệp; phát sinh học bù hoặc miễn sai | Giữ K25 và CT-K25-v1 khi học cùng K27; chỉ đổi chương trình bằng quyết định riêng có bảng đối chiếu |
| Tự khôi phục đăng ký cũ sang kỳ mới | Nhầm học phần với lớp và lần đăng ký; ghi lịch học hoặc thu phí cho lớp đã kết thúc | Tạo lần đăng ký mới vào lớp đang mở, liên kết lịch sử học lại khi cần; giữ nguyên kỳ của lần cũ |
| Xóa điểm chưa đạt hoặc đặt số lần thi về 1 | Muốn tạo khởi đầu mới; mất căn cứ giới hạn học vụ và xử lý phúc khảo | Giữ DK-230-01, TH-230-01; cập nhật 5,2 cùng dấu vết PK-009, không đổi kỳ hoặc tạo bản sao điểm |
| Coi tín chỉ chờ công nhận là đã đạt và bỏ kiểm tra tiên quyết | Nhầm trạng thái hồ sơ với kết quả công nhận; người học vào lớp chưa đủ điều kiện | Chỉ dùng quyết định công nhận có hiệu lực, đúng phạm vi chương trình; CN-017 còn chờ thì chặn HP220 theo HT-2027.1 |
| Coi tiếp nhận là giữ sẵn chỗ, cả hai yêu cầu đều nhận suất cuối | Tách kiểm tra chỗ khỏi xác nhận chỗ; vượt sức chứa, sai thứ tự chờ | Ràng buộc kiểm tra và ghi nhận nhận chỗ nhất quán; tối đa một người nhận, người còn lại có kết quả rõ và kiểm tra lại khi đến lượt |
| Thu lại khoản đã hoàn hoặc bỏ phí đăng ký mới | Gộp học phí vào trạng thái người học; thu trùng hoặc thiếu nghĩa vụ | Đối soát từng khoản cũ, lần đăng ký mới và quyết định điều chỉnh; không thu/hoàn chỉ từ nhãn đã trở lại |
| Chuyển trạng thái xong nhưng không bàn giao | Coi ban hành văn bản là hoàn tất; quyết định hợp lệ mà đăng ký vẫn bị chặn | Theo dõi kết quả bàn giao quyền, mốc hiệu lực và việc tồn đọng; gửi lại cùng TN-018 không nhân đôi tác động |
| Đưa lý do nghỉ chi tiết vào danh sách lớp | Không tách dữ liệu thẩm định khỏi thông tin giảng dạy; lộ tài liệu cá nhân không cần thiết | Danh sách lớp chỉ nêu quyền tham gia cần biết; giới hạn hồ sơ nhạy cảm cho bộ phận có nhiệm vụ và ghi dấu truy cập |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập tại **cơ sở giả định Hải Sơn**, dùng **chính sách HS-TL-2028.1** chỉ trong phạm vi đề. Không cộng dồn người học hoặc kết quả giữa các bài; mọi mốc đều thuộc năm 2028.

### Bài 1 — Phân loại hồ sơ và hiệu lực

**Đầu vào:** HS-TL-2028.1 chỉ dùng cho nghỉ tạm thời theo quyết định và không cho cấp quyền sớm. A có quyết định nghỉ N-A, đã nộp đơn nhưng chưa được duyệt ngày 10/08. B có quyết định tiếp nhận R-B ban hành 10/08, có hiệu lực 15/08; đủ điều kiện hiệu lực. C đã có quyết định thôi học, không phải nghỉ tạm thời.

**Yêu cầu đầu ra:** Lập bảng ba dòng tại ngày 12/08, gồm phạm vi xử lý, trạng thái có thể kết luận, quyền đăng ký từ hồ sơ này và việc cần làm tiếp. Không tự đặt quy trình tái tuyển sinh cho C.

### Bài 2 — Công nhận tín chỉ và xung đột lịch

**Đầu vào:** D đã trở lại có hiệu lực, vẫn dùng CT-K26-v2. Chương trình này yêu cầu HP110 đạt trước HP310. Hồ sơ công nhận X-D đáp ứng HP110 còn chờ ngày 16/08, được duyệt và có hiệu lực 18/08. HS-TL-2028.1 không cho đăng ký có điều kiện hoặc ngoại lệ trùng lịch. D đã có lớp HP200-A thứ Hai 08:00–10:00 tuần 1–10. HP310-A học cùng giờ tuần 8–15; HP310-B học thứ Ba cùng giờ tuần 1–15. Hai lớp HP310 đều còn chỗ và còn hạn đăng ký; các điều kiện khác đã đạt.

**Yêu cầu đầu ra:** Lập bảng kết quả bốn yêu cầu: A/B vào 16/08 và A/B vào 18/08. Nêu các điều kiện không đạt và lớp có thể đăng ký; giải thích việc chỉ giao nhau ba tuần có tính trùng lịch không.

### Bài 3 — Tranh suất cuối và danh sách chờ

**Đầu vào:** E và F đã trở lại hợp lệ; mỗi người có một yêu cầu hợp lệ vào lớp HP420-A chỉ còn một chỗ. HS-TL-2028.1 ưu tiên thứ tự hệ thống xác nhận yêu cầu hợp lệ: E trước F; thao tác nhận chỗ phải kiểm tra và ghi nhận nhất quán. F đồng ý vào chờ nếu hết chỗ. Khi E rút hợp lệ, F đến lượt nhưng vừa đăng ký HP430-B trùng lịch với HP420-A. Chính sách không cho ngoại lệ trùng lịch; yêu cầu chờ không còn đủ điều kiện phải kết thúc với lý do và xét người kế tiếp, không tự hủy lớp khác của F.

**Yêu cầu đầu ra:** Viết bảng chuyển kết quả từ tranh chỗ đến xét chờ, chứng minh sức chứa không bị vượt và chỉ rõ đăng ký nào của F được giữ. Thêm một tiêu chí Given–When–Then cho trường hợp thông báo E rút bị gửi lặp.

### Bài 4 — Tổng hợp phúc khảo, học lại và học phí

**Đầu vào:** G trở lại ngày 15/08 theo CT-K25-v3. HP510 có 3 tín chỉ, ngưỡng đạt 5,0; lần đăng ký cũ DK-G1 có lần thi T-G1 có điểm 4,0, đang phúc khảo. G đăng ký học lại DK-G2 ngày 16/08 và đã nộp 1.200.000 đồng. Ngày 19/08, PK-G sửa điểm T-G1 thành 5,5, được dùng để đáp ứng HP510 trong chương trình. HS-TL-2028.1 cho rút học lại sau kết quả phúc khảo trước hạn 20/08; rút được duyệt trước hạn hoàn 100% khoản học phí học lại đã nộp, không có khoản khấu trừ trong ca này. G nộp yêu cầu rút và được duyệt ngày 19/08, tiền hoàn chưa chuyển.

**Yêu cầu đầu ra:** Lập bảng hồ sơ trước/sau phúc khảo và rút học lại, tính tín chỉ tính vào tiến độ và tiền được hoàn. Phân biệt khoản được duyệt hoàn với tiền đã hoàn; viết ba tiêu chí nghiệm thu về lịch sử thi, tín chỉ và gửi lặp kết quả điều chỉnh.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1**

| Người học | Phạm vi, trạng thái tại 12/08 | Quyền đăng ký từ hồ sơ và việc tiếp theo |
|---|---|---|
| A | Đúng phạm vi nghỉ tạm thời; đơn đang chờ, chưa có quyết định tiếp nhận | Chưa cấp quyền; thẩm định và trình quyết định, vì nộp đơn không thay phê duyệt |
| B | Đã được chấp thuận nhưng quyết định chưa có hiệu lực | Không cấp quyền từ R-B ngày 12/08; theo dõi mốc 15/08 rồi kiểm tra từng lớp, vì không có cấp quyền sớm |
| C | Ngoài phạm vi quy trình trở lại sau nghỉ tạm thời | Không khôi phục bằng luồng này; chuyển bộ phận có thẩm quyền xác định quy trình phù hợp, vì thôi học không phải nghỉ tạm thời |

**Bài 2**

| Thời điểm / lớp | Kết quả | Giải thích |
|---|---|---|
| 16/08 — HP310-A | Từ chối | Thiếu công nhận tiên quyết; đồng thời có xung đột lịch tuần 8–10 với HP200-A |
| 16/08 — HP310-B | Từ chối | Không trùng lịch nhưng X-D chưa có hiệu lực, nên chưa đáp ứng HP110 |
| 18/08 — HP310-A | Từ chối | Tiên quyết đã đáp ứng, nhưng tuần 8–10 vẫn trùng lịch; không cần trùng toàn bộ kỳ mới bị chặn |
| 18/08 — HP310-B | Cho phép đăng ký | Công nhận đã có hiệu lực, không trùng lịch, còn chỗ và các điều kiện khác đã đạt theo đề |

Phải giữ các kết quả từ chối ngày 16/08; công nhận ngày 18/08 không biến chúng thành giao dịch thành công trong quá khứ.

**Bài 3**

| Bước | E | F | Kiểm soát sức chứa và lịch |
|---|---|---|---|
| Xét yêu cầu theo thứ tự hợp lệ | Nhận suất A | Hết chỗ, vào chờ theo đồng ý | Chỉ E chiếm chỗ cuối; vị trí chờ không cộng số đăng ký thành công |
| E rút hợp lệ | Lần đăng ký A chuyển sang đã rút | Được đưa vào xét nhận chỗ | Suất được giải phóng một lần, không phải tự cấp ngay cho F |
| Xét lại điều kiện F | Không khôi phục E | Kết thúc yêu cầu chờ do trùng HP430-B | Giữ HP430-B, không tạo đăng ký HP420-A; xét người chờ kế tiếp theo chính sách |

Tiêu chí: **Given** lần đăng ký E đã rút và suất đã được ghi nhận giải phóng, **When** nhận lại thông báo rút cùng giao dịch, **Then** không giải phóng thêm suất hoặc cấp chỗ lần hai. Cần nhận diện cùng một lần rút và đối chiếu trạng thái thực tế vì thông báo lặp không phải nghiệp vụ mới.

**Bài 4**

| Đối tượng | Trước kết quả PK-G | Sau PK-G và rút được duyệt |
|---|---|---|
| DK-G1 / T-G1 | Điểm chính thức 4,0, chưa đạt | T-G1 có điểm chính thức 5,5, giữ kỳ gốc, điểm trước đó và căn cứ PK-G; không tạo lần thi mới |
| DK-G2 | Đang đăng ký học lại, đã thu 1.200.000 đồng | Chuyển trạng thái đã rút có căn cứ; giữ lịch sử đăng ký và khoản đã thu |
| Tiến độ HP510 | Chưa đáp ứng từ T-G1 | Tính 3 tín chỉ cho yêu cầu HP510, không phải 6; rút học lại không xóa kết quả đã đạt |
| Tài chính DK-G2 | Đã thu 1.200.000 đồng | Được duyệt hoàn 1.200.000 × 100% = 1.200.000 đồng; đã chuyển hoàn 0 đồng, còn phải hoàn 1.200.000 đồng |

Ba tiêu chí nghiệm thu: (1) Khi PK-G được ghi nhận, kết quả 5,5 chỉ thuộc T-G1 và vẫn truy được 4,0 cùng căn cứ sửa. (2) Khi xét tiến độ CT-K25-v3, HP510 chỉ đóng góp 3 tín chỉ, không cộng thêm từ DK-G2 đã rút. (3) Khi gửi lặp kết quả rút/hoàn cùng giao dịch, không tạo thêm khoản phải hoàn hoặc lệnh chi; chỉ cập nhật đã hoàn khi có xác nhận thanh toán. Các tiêu chí này tách sự thật học vụ khỏi trạng thái tiền thực chuyển.

</details>

## Câu hỏi tự kiểm tra

Sử dụng đúng dữ kiện Tân Minh ở mục 9, chưa giả định thêm ngoại lệ.

1. Ngày 12/08/2027, SV02516 yêu cầu đăng ký HP210-A. Cần trả lời thế nào nếu không có cơ chế cấp quyền sớm?
2. Ngày 16/08, người học yêu cầu HP220-A và xuất trình biên nhận hồ sơ CN-017. Biên nhận có đủ thay quyết định công nhận không?
3. Người học nhận được HP210-A, sau đó CN-017 được duyệt ngày 18/08. Có thể đăng ký HP220-A không?
4. Người học đã đăng ký HP210-B; suất ở HP210-A được giải phóng. Trước khi nhận chỗ từ danh sách chờ, cần xử lý nguy cơ nào?
5. Điểm HP230 được sửa thành 5,2 sau phúc khảo khi DK-230-02 đã tồn tại. Những hồ sơ nào phải giữ và việc nào cần xử lý tiếp?
6. Cơ sở nhập TN-018 ngày 18/08, trong khi quyết định có hiệu lực từ 16/08. Có được xóa các lần từ chối đăng ký trong hai ngày trước để làm lịch sử “đẹp” hơn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. TN-018 chưa có hiệu lực; không cấp quyền sớm từ dữ kiện đã cho. Cần thông báo mốc 16/08, không hứa còn suất HP210-A khi đến mốc đó, vì hiệu lực tiếp nhận và sức chứa lớp là hai điều kiện độc lập.
2. Chưa đủ. HT-2027.1 không cho đăng ký có điều kiện khi hồ sơ công nhận đang chờ. Giữ TL-018/TN-018 và CN-017 là các hồ sơ độc lập; biên nhận chỉ chứng minh đã nộp, không xác lập tín chỉ được công nhận.
3. Không theo dữ kiện hiện tại vì hai lớp trùng lịch. Đạt điều kiện tiên quyết không loại bỏ điều kiện lịch, và tình huống không cho ngoại lệ trùng lịch.
4. Kiểm tra lại điều kiện và tránh hai đăng ký thành công cùng học phần không được phép. Việc chuyển lớp/hủy chỗ cũ cần theo luồng có kiểm soát, không mất chỗ cũ trước khi biết kết quả chuyển nếu quy trình yêu cầu bảo đảm chuyển đồng thời; vị trí chờ không tự cho quyền học lớp A.
5. Giữ DK-230-01, TH-230-01 và dấu vết PK-009; ghi điểm chính thức mới ở kết quả gốc. Xử lý rút/điều chỉnh DK-230-02, học phí và tiến độ theo điều kiện đã nêu, không đếm đôi tín chỉ, vì phúc khảo không tạo một lần thi hoặc kết quả mới ở kỳ trở lại.
6. Không. Cần giữ thời điểm có hiệu lực và thời điểm ghi nhận, giải quyết hậu quả của cập nhật chậm theo thẩm quyền. Dấu vết từ chối là bằng chứng cần để giải thích và khắc phục, không được xóa để che sự khác biệt hai mốc thời gian.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ trở lại liên kết đúng người học và quyết định nghỉ; thôi học hoặc đình chỉ được phân nhánh, không tự xử lý như nghỉ tạm thời.
- [ ] Mỗi quyết định lưu cơ sở, phạm vi đối tượng, phiên bản chính sách và căn cứ điều khoản chuyển tiếp; hồ sơ thiếu căn cứ không tự chọn bản mới nhất.
- [ ] Ngày nộp, ban hành, hiệu lực và ghi nhận được tách biệt; kiểm chứng không cấp quyền trước hiệu lực khi chưa có căn cứ cấp sớm.
- [ ] Khóa tuyển sinh, chương trình cá nhân và kế hoạch lớp học ghép được lưu riêng; đổi chương trình phải có quyết định và bảng đối chiếu.
- [ ] Các kết quả cũ giữ đúng học phần, kỳ học, lần đăng ký và lần thi; không nhân bản điểm sang kỳ trở lại.
- [ ] Công nhận tín chỉ đang chờ không vượt kiểm tra tiên quyết; công nhận đã duyệt chỉ được dùng đúng hiệu lực và yêu cầu chương trình.
- [ ] Mỗi đăng ký kiểm tra lịch kể cả tuần giao nhau, hạn mức và sức chứa; hai yêu cầu tranh một suất không cùng nhận thành công.
- [ ] Danh sách chờ kiểm tra lại điều kiện khi đến lượt, không tự giữ hai lớp của cùng học phần hoặc tự hủy lớp đang có.
- [ ] Phúc khảo sau đăng ký học lại cập nhật đúng kết quả gốc và mở xử lý lần học lại; tín chỉ và học phí được đối soát, không đếm hoặc thu/hoàn hai lần.
- [ ] Bàn giao được xác nhận, gửi lặp không nhân đôi tác động; thông báo cho lớp chỉ chứa thông tin cần biết, không lộ lý do nghỉ nhạy cảm.

## Kết luận

Tiếp nhận trở lại sau nghỉ cần khôi phục **khả năng tiếp tục lộ trình học hợp lệ**, đồng thời giữ nguyên sự thật của quá trình đã xảy ra. Một hồ sơ tốt phải nối được quyết định nghỉ, căn cứ tiếp nhận, chương trình áp dụng, ngày hiệu lực và phương án học tiếp.

Thước đo hoàn thành không chỉ là trạng thái “đang học”. Người học cần biết mình được làm gì, từ khi nào, còn điều kiện nào và phải xử lý ở đâu; cơ sở cần giải thích được mọi quyết định bằng đúng chính sách và dữ liệu của trường hợp đó.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu quy định về nghỉ học tạm thời, trở lại học, công nhận kết quả và tổ chức đào tạo; đối chiếu văn bản sửa đổi, hiệu lực và quy chế của cơ sở trước khi áp dụng cho từng đối tượng. Cổng văn bản chính thức: [Bộ GDĐT](https://moet.gov.vn/) hoặc [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission — ECTS Users’ Guide (2015).** Tra cứu việc tích lũy, chuyển giao, công nhận tín chỉ và ghi nhận kết quả học tập để lập phương án tiếp tục học; đây là tài liệu đối chiếu về tín chỉ, không tự thay quy định trở lại của một trường Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium — Edu-API Specification.** Tra cứu cách mô tả người học, tổ chức, chương trình/học phần, kỳ học và quan hệ đăng ký khi bàn giao giữa các hệ thống; dùng để kiểm tra việc tách đối tượng dữ liệu, không dùng tiêu chuẩn tích hợp làm căn cứ phê duyệt học vụ. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/).
