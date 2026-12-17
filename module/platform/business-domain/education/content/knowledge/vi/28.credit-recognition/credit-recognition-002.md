# Nguồn tín chỉ từ chuyển trường, trao đổi và liên thông

> **Trọng tâm bài học:** Phân biệt nguồn chuyển trường, trao đổi và liên thông qua chuỗi bằng chứng, phạm vi đối chiếu và kết quả công nhận vào chương trình đích. **Nguyên tắc cốt lõi:** Giữ nguyên kết quả nguồn, chỉ ghi đóng góp đích theo quyết định có hiệu lực gắn với cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách; không cộng tín chỉ theo số lần đăng ký hay lần thi.

## Mục tiêu học tập

- Phân loại nguồn theo trải nghiệm học tập thực tế, không chỉ theo tên hồ sơ tuyển sinh.
- Phân biệt kết quả tại nơi đào tạo nguồn với phần được chấp nhận trong chương trình đích.
- Chỉ ra bằng chứng và phiên bản chính sách cần dùng cho từng nguồn.
- Ngăn tính trùng tín chỉ, trộn điểm hoặc nhầm công nhận học vụ với chuyển trạng thái nhập học.
- Mô tả được điều gì xảy ra khi hồ sơ, kế hoạch trao đổi hoặc kết quả nguồn thay đổi.

## 1. Phạm vi bài học

Trong quản lý đào tạo, một người học có thể mang kết quả học tập từ nơi khác hoặc từ một giai đoạn đào tạo trước vào chương trình đang theo học. Nguồn gốc kết quả quyết định hồ sơ cần kiểm tra, cách xác định phạm vi công nhận và trách nhiệm của các bên. Nó **không tự quyết định số tín chỉ được tích lũy tại cơ sở tiếp nhận**.

Bài này phân tích ba nguồn: chuyển trường, trao đổi và liên thông, trong phạm vi nghiệp vụ của `BUSINESS_DOMAIN_EDUCATION`: quản lý đào tạo từ tuyển sinh đến tốt nghiệp. Trọng tâm là phân biệt bản chất từng nguồn, chuẩn bị dữ liệu đủ để xét công nhận và theo dõi kết quả sau quyết định; không trình bày lại quy trình BA cơ bản.

> Tất cả cơ sở, mã học phần, số tín chỉ và điều kiện trong các ví dụ dưới đây đều là giả định học tập. Chúng không đại diện cho quy định áp dụng chung. Mỗi quyết định thực tế phải gắn với cơ sở có thẩm quyền, chương trình đích và phiên bản chính sách học vụ phù hợp.

## 2. Ba lớp thông tin không được gộp làm một

Một hồ sơ công nhận cần giữ riêng ít nhất ba lớp:

1. **Kết quả nguồn:** người học đã học gì, tại đâu, trong kỳ nào, theo lần đăng ký nào, có các lần thi nào và kết quả chính thức cuối cùng ra sao.
2. **Căn cứ đánh giá:** hồ sơ xác minh, mô tả học phần, thỏa thuận học tập hoặc lộ trình liên thông, cùng phiên bản chính sách áp dụng.
3. **Kết quả công nhận đích:** nghĩa vụ nào của chương trình đích được đáp ứng, bao nhiêu tín chỉ đích được ghi nhận, cách thể hiện trên hồ sơ học tập và các giới hạn đi kèm.

Ví dụ, bảng điểm của trường nguồn ghi học phần 4 tín chỉ không có nghĩa cơ sở đích phải thêm 4 tín chỉ vào tổng tích lũy. Hội đồng có thể xét học phần đó đáp ứng một học phần đích 3 tín chỉ, chỉ đáp ứng một phần, cần đánh giá bổ sung hoặc không được công nhận, tùy chính sách và hồ sơ.

### 2.1. Các khái niệm phải được định danh riêng

| Khái niệm | Ý nghĩa trong bài toán nguồn tín chỉ | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị nội dung đào tạo trong danh mục của một cơ sở, có mã và phiên bản mô tả | Một lớp được mở để giảng dạy |
| Lớp học phần | Lần tổ chức giảng dạy của học phần trong một kỳ, có nhóm lớp, giảng viên, lịch học khi được cung cấp | Học phần hay một dòng công nhận |
| Kỳ học | Khoảng thời gian học vụ theo lịch của cơ sở nguồn hoặc cơ sở đích | Ngày nộp hồ sơ hay ngày ra quyết định |
| Lần đăng ký học | Một lần người học đăng ký học phần/lớp học phần; học lại thường tạo lần đăng ký khác | Một lần thi |
| Lần thi | Một sự kiện đánh giá thuộc lần đăng ký, như lần đầu hoặc thi lại nếu chính sách cho phép | Toàn bộ kết quả học phần |
| Kết quả học phần nguồn | Kết quả chính thức được cơ sở nguồn xác nhận theo quy tắc của họ | Điểm từng lần thi hoặc tín chỉ đã được cơ sở đích công nhận |
| Dòng công nhận đích | Phần kết quả được chấp nhận vào một yêu cầu của chương trình đích | Một lớp học phần do cơ sở đích tổ chức |

Một kết quả nguồn có thể được hỗ trợ bởi nhiều lần thi. Hai lần thi đạt không tạo thành hai học phần để cộng tín chỉ. Hai lần đăng ký cùng một học phần cũng không mặc nhiên là hai nguồn tích lũy độc lập.

Bảng điểm bên ngoài có thể không cung cấp mã lớp, lần đăng ký hoặc từng lần thi. Khi đó cần lưu đúng mức chi tiết được xác nhận và đánh dấu thông tin chưa có; không tự tạo một lớp học phần hoặc một lần thi giả để làm đầy dữ liệu. Nếu chính sách xét yêu cầu chi tiết này, hồ sơ phải chờ bổ sung hoặc có căn cứ thay thế được chấp thuận.

### 2.2. Bốn địa chỉ học vụ cần tách biệt

- **Cơ sở nguồn:** đơn vị tổ chức hoặc xác nhận kết quả học tập ban đầu.
- **Cơ sở đích:** đơn vị có thẩm quyền công nhận kết quả vào chương trình của mình.
- **Chương trình/phiên bản chương trình nguồn:** ngữ cảnh giải thích nội dung đã học.
- **Chương trình/phiên bản chương trình đích:** ngữ cảnh xác định yêu cầu cần đáp ứng.

Cơ sở nguồn và đích có thể là hai đơn vị pháp lý khác nhau hoặc cùng một cơ sở nhưng khác bậc, chương trình hay giai đoạn. Đổi tên trường không nên làm mất liên kết định danh cơ sở cũ. Cùng mã học phần cũng không đủ để kết luận cùng nội dung nếu phiên bản đề cương khác nhau.

## 3. Nguồn chuyển trường

### 3.1. Bản chất nghiệp vụ

Người học đã có quá trình học tại cơ sở A, sau đó tiếp tục học tại cơ sở B. Có hai việc liên quan nhưng độc lập:

- Giải quyết việc tiếp nhận/chuyển trường và tư cách người học tại B.
- Xét các kết quả tại A có thể thay thế yêu cầu nào trong chương trình tại B.

Được tiếp nhận không đồng nghĩa toàn bộ tín chỉ cũ được công nhận. Ngược lại, có thể chuẩn bị hoặc đánh giá sơ bộ hồ sơ trước khi hoàn tất tiếp nhận, nhưng việc ghi nhận chính thức vào hồ sơ đào tạo phải tuân theo điều kiện mà B đặt ra.

Không dùng một trạng thái “đã chuyển trường” để thay cho kết quả xét từng nhóm học phần.

### 3.2. Hồ sơ nguồn và câu hỏi cần giải đáp

Tùy quy định của B, bộ hồ sơ có thể gồm bảng điểm chính thức, mô tả/đề cương đúng giai đoạn học, thang điểm, quy mô tín chỉ hoặc khối lượng học tập, thông tin chương trình và chứng từ xác nhận việc học. Đây là danh mục cần xem xét theo chính sách, không phải danh sách bắt buộc cho mọi cơ sở.

Các câu hỏi đặc thù:

- Bảng điểm thuộc đúng người học nào? Họ tên đổi hoặc mã sinh viên khác đã được đối chiếu chưa?
- Dòng kết quả đang thể hiện điểm gốc, kết quả sau học lại hay kết quả sau điều chỉnh?
- Thời điểm hoàn thành học phần có thuộc phạm vi được xét theo chính sách của B không?
- Học phần nguồn có thực sự do A đào tạo hay A đã công nhận từ cơ sở thứ ba?
- Đề cương được gửi có đúng phiên bản đã học, hay là bản mới không phản ánh nội dung lúc đó?
- Kết quả đó đã được sử dụng trong một quyết định công nhận khác tại B chưa?

Nếu A từng công nhận tín chỉ từ C, cần bảo toàn chuỗi nguồn A–C khi có bằng chứng. Việc B có chấp nhận công nhận nối tiếp, yêu cầu hồ sơ gốc từ C hay phải đánh giá lại là lựa chọn chính sách của B, không phải suy luận tự động từ bảng điểm A.

### 3.3. Ví dụ chuyển trường

Người học An chuyển từ A sang chương trình Công nghệ thông tin phiên bản `CT-B-2026` tại B. Ba kết quả nguồn được nộp:

| Kết quả tại A | Dữ kiện nguồn | Yêu cầu đề nghị tại B |
|---|---|---|
| `A-MATH-v2` | 4 tín chỉ; đã đạt theo bảng điểm xác nhận | `B-MATH-v3`, 3 tín chỉ |
| `A-PROG1-v1` | 2 tín chỉ; đã đạt | Một phần `B-PROG-v2` |
| `A-PROG2-v1` | 2 tín chỉ; đã đạt | Phần còn lại `B-PROG-v2`, tổng học phần đích 3 tín chỉ |

Trong tình huống giả định, B phê duyệt cả hai đề nghị theo chính sách `B-CN-2026.1`:

- `A-MATH-v2` đáp ứng `B-MATH-v3`: ghi nhận 3 tín chỉ đích.
- Tổ hợp `A-PROG1-v1 + A-PROG2-v1` đáp ứng một `B-PROG-v2`: ghi nhận 3 tín chỉ đích.
- Tổng đóng góp đích của quyết định là 6 tín chỉ, không phải 8 tín chỉ nguồn.
- Hai học phần lập trình nguồn không tạo ra hai dòng tích lũy cho cùng `B-PROG-v2`.

Quan hệ nguồn–đích phải thể hiện được cả một–một và nhiều–một. Nếu chỉ lưu “được công nhận 6 tín chỉ”, người phụ trách sau này không thể giải thích yêu cầu nào đã được đáp ứng và kết quả nào đã được sử dụng.

## 4. Nguồn trao đổi

### 4.1. Bản chất nghiệp vụ

Trong trao đổi, người học vẫn có quan hệ đào tạo với cơ sở cử đi, nhưng học một phần chương trình tại cơ sở tiếp nhận. Cần phân biệt:

- **Trao đổi đi:** người học của cơ sở nhà học tại đối tác, sau đó xin ghi nhận vào chương trình tại cơ sở nhà.
- **Trao đổi đến:** người học từ đối tác đến học; cơ sở tiếp nhận tổ chức lớp và cấp kết quả, còn việc công nhận vào chương trình gốc thường thuộc thẩm quyền cơ sở nhà theo thỏa thuận.

Với cơ sở đang quản lý người học đến, kết quả có thể là kết quả học tập trực tiếp tại các lớp học phần của mình. Nó không tự trở thành một quyết định công nhận cho chương trình của đối tác.

Đặc điểm nổi bật của trao đổi là có thể có **kế hoạch hoặc thỏa thuận học tập trước khi học**, nhưng việc chấp thuận trước và công nhận sau học là hai mốc khác nhau.

### 4.2. Ba thời điểm cần quản lý

| Thời điểm | Cần biết gì | Điều chưa thể kết luận |
|---|---|---|
| Trước khi đi | Danh mục dự kiến, chương trình đích, phiên bản thỏa thuận, người phê duyệt | Người học chắc chắn đạt và được tích lũy |
| Trong thời gian trao đổi | Học phần có mở không, đổi lớp/đổi học phần, học phần bị rút, phiên bản điều chỉnh | Thay đổi bất kỳ đều nằm trong phê duyệt cũ |
| Sau khi học | Bảng điểm chính thức, kết quả hoàn thành, danh mục thực học, cách đối chiếu với thỏa thuận | Tất cả học phần trên bảng điểm đều được công nhận |

Một học phần không mở ở trường đối tác có thể được thay bằng học phần khác. Phê duyệt một thỏa thuận học tập phiên bản mới phải giữ dấu vết của bản cũ, các dòng thay đổi và thẩm quyền chấp thuận. Không sửa ngược bản cũ như thể người học luôn có kế hoạch mới ngay từ đầu.

### 4.3. Ví dụ trao đổi có thay đổi kế hoạch

B cử Bình đi trao đổi tại X trong kỳ `X-2026-FALL`. Kỳ này được liên kết với kỳ quản lý trao đổi của B, nhưng hai lịch kỳ không được xem là cùng một định danh.

- Thỏa thuận `LA-018/v1` dự kiến học `X-DATA` để đáp ứng `B-DATA`.
- X không mở học phần đó. B phê duyệt `LA-018/v2`, thay bằng tổ hợp `X-STAT + X-LAB` để đề nghị đáp ứng `B-DATA` 3 tín chỉ.
- Bảng điểm cuối kỳ xác nhận Bình đạt `X-STAT`, còn `X-LAB` chưa đạt.
- Trong chính sách giả định của B, tổ hợp phải đạt đầy đủ, không có công nhận một phần cho `B-DATA`.

Kết quả xử lý: không ghi 3 tín chỉ cho `B-DATA` ở thời điểm này. Hồ sơ cần thể hiện lý do “chưa đáp ứng tổ hợp đã phê duyệt”, thay vì chỉ ghi “trao đổi không hợp lệ”. Một phương án đánh giá bổ sung, học bù hoặc dùng `X-STAT` cho nhóm tự chọn chỉ được xét nếu chính sách và thẩm quyền của B cho phép; không tự đổi đích công nhận.

Nếu `X-LAB` có kết quả đạt sau một lần thi lại được X xác nhận, đây là cập nhật kết quả của học phần nguồn gắn với quá trình đã học, không phải một nguồn tín chỉ mới để cộng thêm lần nữa. B phải xét thời hạn, phạm vi thỏa thuận và thủ tục điều chỉnh quyết định theo phiên bản chính sách áp dụng.

## 5. Nguồn liên thông

### 5.1. Bản chất nghiệp vụ

Liên thông đặt việc học trước đó trong một lộ trình chuyển tiếp lên bậc hoặc chương trình đích. Cơ sở đích có thể tổ chức khối kiến thức bổ sung, khối được xem xét công nhận và phần chương trình còn phải hoàn thành.

Cần giữ riêng ba quyết định:

1. Người học có đủ điều kiện tuyển sinh vào lộ trình liên thông không?
2. Kết quả hoặc khối kiến thức nào được công nhận?
3. Người học còn phải học gì để hoàn thành chương trình đích?

Có văn bằng dùng để dự tuyển không đồng nghĩa mọi học phần của văn bằng đó được chuyển thành tín chỉ đích. Có thể tồn tại bảng đối sánh chuẩn cho một lộ trình, nhưng bảng đó vẫn cần đúng cơ sở nguồn, ngành/chương trình, giai đoạn và phiên bản được phê duyệt.

### 5.2. Các cách xét cần được mô hình hóa

- **Theo học phần:** đối chiếu từng kết quả đã đạt.
- **Theo tổ hợp/khối:** chấp nhận một tập kết quả cho một khối yêu cầu đích, nếu cơ sở cho phép.
- **Theo lộ trình đã phê duyệt:** áp dụng cấu hình công nhận cho một nhóm đầu vào xác định, sau khi kiểm tra người học thuộc đúng nhóm và đáp ứng điều kiện.
- **Trường hợp ngoại lệ:** cần đánh giá riêng khi hồ sơ lệch khỏi phạm vi lộ trình.

Khối được công nhận phải có cách đóng góp rõ ràng vào chương trình đích. Không được vừa cộng tín chỉ của khối, vừa cộng lại toàn bộ các học phần thành phần. Nếu khối được ghi nhận không gán tương đương từng học phần, việc thỏa điều kiện tiên quyết của một học phần cụ thể phải có quy tắc riêng, không suy ra chỉ từ tổng tín chỉ.

### 5.3. Ví dụ liên thông và khác phiên bản chương trình

B có lộ trình giả định `LT-A-B/v1`, áp dụng cho người tốt nghiệp chương trình `CD-A-2023` của A và vào chương trình đích `DH-B-2026`. Lộ trình cho phép xét một khối nền tảng 12 tín chỉ đích khi hồ sơ thỏa điều kiện.

Chi tốt nghiệp đúng `CD-A-2023`; Dũng tốt nghiệp `CD-A-2025`. Cả hai có văn bằng cùng tên.

- Chi có thể được xét theo `LT-A-B/v1`, nhưng vẫn phải xác minh hồ sơ, điều kiện và quyết định cá nhân.
- Không tự áp dụng `LT-A-B/v1` cho Dũng chỉ vì tên ngành giống nhau.
- Dũng cần lộ trình có phạm vi bao phủ phiên bản 2025 hoặc được thẩm định riêng theo quy trình của B.
- Nếu Chi được công nhận khối 12 tín chỉ, phần còn lại được tính theo cấu trúc `DH-B-2026`, không đơn thuần lấy tổng tín chỉ văn bằng trước để trừ khỏi tổng chương trình mới.

Một khối nền tảng 12 tín chỉ trong ví dụ này không phải quy định chung cho đào tạo liên thông. Nó chỉ là kết quả được quy định trong lộ trình giả định cụ thể.

## 6. So sánh để chọn đúng luồng hồ sơ

| Khía cạnh | Chuyển trường | Trao đổi | Liên thông |
|---|---|---|---|
| Ngữ cảnh chính | Tiếp tục học tại cơ sở/chương trình đích sau quá trình học ở nơi khác | Học một giai đoạn tại đối tác trong quan hệ trao đổi | Tiếp nối từ nền đào tạo trước sang bậc/chương trình đích |
| Căn cứ đặc thù | Quá trình học và kết quả đã có trước khi tiếp nhận | Thỏa thuận học tập, thay đổi được phê duyệt, kết quả thực học | Văn bằng/kết quả trước đó và phạm vi lộ trình liên thông |
| Rủi ro nổi bật | Nhận nhầm kết quả học lại, công nhận nối tiếp thiếu nguồn | Nhầm chấp thuận trước với công nhận sau học | Áp dụng sai nhóm đầu vào hoặc sai phiên bản lộ trình |
| Cách đối chiếu thường cần hỗ trợ | Học phần, tổ hợp kết quả | Danh mục dự kiến so với thực học và phiên bản thỏa thuận | Học phần, khối, lộ trình đã phê duyệt |
| Điều không được suy ra | Đã tiếp nhận thì được công nhận hết | Đã đi trao đổi thì mọi học phần đều được tích lũy | Có bằng đầu vào thì được miễn toàn bộ khối cơ sở |

Một người học có thể có cả ba loại nguồn trong suốt quá trình đào tạo. Ví dụ, người học liên thông sau đó đi trao đổi. Vì vậy:

- Loại nguồn nên gắn với hồ sơ hoặc nhóm kết quả liên quan, không phải nhãn duy nhất cố định của người học.
- Kênh tuyển sinh “liên thông” không đủ để phân loại một bảng điểm trao đổi sau nhập học.
- Kết quả từ nhiều nguồn phải gặp nhau tại cơ chế chống trùng và đánh giá yêu cầu chương trình đích.

## 7. Hồ sơ dữ liệu phục vụ việc xét nguồn tín chỉ

### 7.1. Thông tin tối thiểu theo nhóm nghiệp vụ

| Nhóm | Dữ liệu cần bảo toàn | Mục đích |
|---|---|---|
| Người học và đích công nhận | Định danh người học, hồ sơ học tại B, chương trình và phiên bản đích | Không đưa kết quả vào nhầm hồ sơ/chương trình |
| Nguồn kết quả | Cơ sở nguồn, mã người học nguồn nếu có, chương trình nguồn, loại nguồn | Nhận biết bối cảnh đào tạo |
| Kết quả nguồn | Mã/tên/phiên bản học phần; kỳ; tín chỉ và hệ đơn vị nguồn; điểm, thang điểm, trạng thái chính thức | Giữ sự thật nguồn trước khi diễn giải |
| Chi tiết quá trình khi có | Lớp học phần, lần đăng ký, các lần thi và lần xác nhận kết quả | Phân biệt học lại, thi lại, rút và điều chỉnh |
| Chứng cứ | Loại tài liệu, đơn vị phát hành, phiên bản, thời điểm xác nhận, phạm vi đã xác minh | Giải thích tại sao kết quả được tin cậy |
| Căn cứ theo nguồn | Thỏa thuận học tập hoặc lộ trình liên thông và các phiên bản liên quan | Kiểm tra đúng phạm vi thỏa thuận |
| Đối chiếu đích | Tập kết quả nguồn, học phần/khối đích, số tín chỉ đích đề nghị, giới hạn sử dụng | Hỗ trợ quan hệ nhiều–một hoặc một–nhiều có kiểm soát |
| Quyết định | Cơ sở/thẩm quyền, số quyết định, phạm vi, ngày hiệu lực, chính sách áp dụng, lý do | Theo dõi cơ sở ghi nhận hoặc từ chối |
| Đóng góp học vụ | Tín chỉ tích lũy, cách hiển thị, cách xử lý điểm và các ảnh hưởng được phép | Không gộp mọi tác động thành một cờ “được miễn” |

Việc lưu điểm và bằng chứng phải nằm trong phạm vi cần thiết cho nghiệp vụ, có quyền truy cập theo vai trò và quy định lưu trữ của cơ sở. Không sao chép toàn bộ hồ sơ cá nhân không liên quan chỉ vì tài liệu nguồn có đính kèm.

### 7.2. Giữ nguyên đơn vị nguồn, tách kết quả đích

Không ghi đè “4 tín chỉ nguồn” thành “3 tín chỉ” trên dữ liệu gốc. Cần giữ:

- Số lượng và tên hệ đơn vị ở nguồn.
- Căn cứ diễn giải khối lượng học tập nếu cần.
- Số tín chỉ đích được phê duyệt.
- Yêu cầu chương trình mà số tín chỉ đích đó đáp ứng.

Khác hệ tín chỉ không nên xử lý bằng một tỷ lệ quy đổi duy nhất cho mọi môn. Tín chỉ mô tả khối lượng học tập không thay thế việc xem nội dung, chuẩn đầu ra và điều kiện công nhận.

Nếu một học phần nguồn được phân bổ cho nhiều yêu cầu đích, phải có căn cứ cho phép và giới hạn tổng đóng góp. Không được nhân số tín chỉ chỉ bằng cách tạo nhiều dòng ánh xạ.

### 7.3. Bằng chứng có phiên bản

Một bảng điểm điều chỉnh là phiên bản mới của bằng chứng, không phải lý do để xóa bản từng dùng xét trước đó. Hồ sơ cần trả lời được:

- Quyết định trước dựa trên tài liệu nào?
- Phần nào trong tài liệu mới thay đổi?
- Những dòng công nhận nào bị ảnh hưởng?
- Kết quả học vụ đã được cập nhật theo quyết định điều chỉnh nào?

“Bản mới nhất” có ích cho vận hành, nhưng không đủ để giải thích lịch sử.

## 8. Chính sách luôn thuộc một cơ sở và một phiên bản

Không xây dựng một bộ quy tắc công nhận được ngầm áp dụng cho mọi trường. Mỗi căn cứ xét cần xác định tối thiểu:

- Cơ sở ban hành và phạm vi thẩm quyền.
- Mã, phiên bản và khoảng hiệu lực của chính sách.
- Chương trình, bậc, khóa hoặc nhóm người học được áp dụng.
- Cách chọn chính sách theo mốc học vụ được quy định: chẳng hạn khóa nhập học, ngày nộp hoặc ngày quyết định.
- Điều khoản chuyển tiếp, ngoại lệ và người có quyền phê duyệt nếu có.
- Các chính sách liên quan về thang điểm, khối lượng tích lũy và tốt nghiệp.

Không mặc định chính sách mới nhất tại ngày xử lý sẽ thay thế chính sách đang áp dụng cho người học. Ngược lại, cũng không đóng băng vĩnh viễn theo khóa tuyển sinh nếu chính sách có điều khoản chuyển tiếp khác.

### 8.1. Các nhóm quy tắc cần xác định

| Nhóm quy tắc | Câu hỏi nghiệp vụ |
|---|---|
| Đủ điều kiện nguồn | Loại cơ sở, chương trình, kết quả hoặc lộ trình nào được xét? |
| Phạm vi thời gian | Có giới hạn thời gian kể từ khi hoàn thành học phần không? Tính theo mốc nào? |
| Tương thích | Xét chuẩn đầu ra, nội dung, khối lượng và hình thức đánh giá như thế nào? |
| Giới hạn công nhận | Có trần theo chương trình/khối, yêu cầu học tại cơ sở đích hoặc phần không được công nhận không? |
| Điểm và tích lũy | Ghi điểm số, ký hiệu công nhận hay chỉ tín chỉ? Có đưa vào GPA không? |
| Quyền học tiếp | Có đáp ứng điều kiện tiên quyết, điều kiện thực tập hoặc điều kiện khác không? |
| Thay đổi sau quyết định | Sửa, thay thế, hủy công nhận và xử lý khi đã xét tốt nghiệp ra sao? |

Bảng này là tập câu hỏi để làm rõ chính sách của cơ sở, không hàm ý mọi cơ sở đều có cùng giới hạn hoặc cùng cách tính.

### 8.2. Ba tác động phải xét độc lập

**Công nhận tín chỉ**, **miễn học/miễn một nghĩa vụ học tập** và **đưa điểm vào tính trung bình** không phải ba tên gọi của một việc.

Ví dụ, B có thể quy định một kết quả được chấp nhận đóng góp tín chỉ và đáp ứng học phần đích, nhưng hiển thị ký hiệu công nhận, không đưa điểm nguồn vào GPA. Cơ sở khác hoặc một chương trình khác có thể có cách xử lý khác.

Cũng không tự suy ra hoàn học phí, xếp học bổng hay đủ điều kiện tốt nghiệp chỉ từ việc có quyết định công nhận. Nếu các nghiệp vụ này phụ thuộc công nhận, phải chỉ rõ chính sách liên quan và dữ liệu đã được ghi nhận có hiệu lực.

## 9. Từ hồ sơ nguồn đến đóng góp chính thức

Một luồng chung có thể dùng để kết nối ba loại nguồn:

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ theo loại nguồn"] --> B["Xác minh nguồn và nhận diện người học"]
    B --> C{"Chứng cứ đủ và hợp lệ?"}
    C -->|Chưa đủ| D["Yêu cầu bổ sung và giữ lý do"]
    D --> B
    C -->|Đủ| E["Chọn chương trình theo khóa và chính sách áp dụng"]
    E --> F["Đối chiếu học phần, tổ hợp hoặc lộ trình; kiểm tra trùng"]
    F --> G{"Thẩm quyền chấp thuận?"}
    G -->|Không| H["Lưu kết quả từ chối và căn cứ"]
    G -->|Có| I["Ban hành quyết định và xác định hiệu lực"]
    I --> J["Ghi đóng góp theo dòng quyết định, không ghi trùng"]
    J --> K["Theo dõi điều chỉnh, thay thế hoặc thu hồi"]
    K -->|Có chứng cứ mới| B
```

Đây là luồng tham chiếu. Cơ sở có thể có thứ tự hoặc cơ chế phê duyệt riêng. Điểm cần giữ là **hồ sơ đã nhận**, **chứng cứ đã xác minh**, **đã được phê duyệt** và **đã ghi nhận vào hồ sơ học tập** là các sự kiện khác nhau.

### 9.1. Không dùng một trạng thái cho mọi thứ

Có thể theo dõi các trục độc lập:

- **Chứng cứ:** chưa đủ, chờ xác minh, đã xác minh, bị thay thế.
- **Xét chuyên môn:** chưa xét, cần bổ sung, đề nghị chấp thuận, đề nghị từ chối.
- **Quyết định:** chưa ban hành, có hiệu lực, được thay thế hoặc bị hủy theo thẩm quyền.
- **Ghi nhận:** chưa ghi, đã ghi, lỗi ghi cần xử lý, đã điều chỉnh.

Một hồ sơ được xác minh không có nghĩa đủ điều kiện chuyên môn. Một đề nghị chấp thuận chưa phải quyết định chính thức. Quyết định có hiệu lực nhưng ghi nhận thất bại không được hiển thị như thể tín chỉ đã cập nhật xong.

### 9.2. Ghi nhận lại không được làm tăng tín chỉ

Một quyết định có thể được gửi lại do lỗi vận hành. Đóng góp học vụ cần nhận diện được quyết định, dòng quyết định và phiên bản hiệu lực để không ghi trùng.

Khi có điều chỉnh, hệ thống cần biết dòng cũ bị thay thế hay vẫn còn hiệu lực. Chỉ cộng các đóng góp có hiệu lực, không cộng cả quyết định cũ và mới.

Ví dụ, dòng công nhận `B-MATH` đã có từ nguồn chuyển trường thì kết quả trao đổi mới cũng đề nghị cho `B-MATH` phải được phát hiện xung đột. Cách chọn, thay thế hoặc chuyển sang nhóm khác cần phê duyệt theo chính sách, không âm thầm cộng hai lần.

### 9.3. Sau khi hồ sơ nguồn thay đổi

Nếu trường nguồn sửa một điểm từ đạt thành chưa đạt:

1. Ghi nhận phiên bản tài liệu mới và xác minh thay đổi.
2. Xác định các dòng công nhận đang dựa vào kết quả bị ảnh hưởng.
3. Chuyển việc xét điều chỉnh đến đúng thẩm quyền; không tự xóa lịch sử.
4. Khi có quyết định mới, điều chỉnh đóng góp và các đánh giá học vụ phụ thuộc.
5. Nếu đã có kết luận tốt nghiệp hoặc hồ sơ đã khóa, áp dụng thủ tục xử lý tương ứng của cơ sở, không sửa trực tiếp như một bảng điểm đang mở.

Tài liệu mới là tín hiệu để xử lý, không phải quyền tự động thu hồi quyết định.

## 10. Các tình huống biên dễ làm sai dữ liệu

| Tình huống | Cách hiểu đúng |
|---|---|
| Bảng điểm ghi cả điểm thi lần đầu và thi lại | Lưu các lần thi khi có; xác định kết quả chính thức theo xác nhận nguồn, không cộng mỗi lần thi thành tín chỉ |
| Người học nộp cùng bảng điểm qua hai kênh | Đối chiếu nguồn và hồ sơ đã có; hai bản nộp không tạo hai quá trình học |
| Học phần tại đối tác bị rút | Không xem “đã đăng ký” là “đã hoàn thành”; kiểm tra kết quả và trạng thái chính thức |
| Kế hoạch trao đổi được đồng ý nhưng bảng điểm thiếu học phần | Chưa đủ căn cứ ghi nhận phần đó; giữ liên hệ với kế hoạch để theo dõi |
| Cùng tên môn nhưng khác đề cương hoặc khác bậc | Không tự tương đương; cần xét đúng nội dung và phiên bản |
| Liên thông trong cùng cơ sở | Vẫn cần phân biệt chương trình, bậc và kết quả đích; “nội bộ” không loại bỏ quyết định công nhận |
| Đầu vào có hai văn bằng chứa cùng một khối kiến thức | Kiểm tra trùng đóng góp và chuỗi nguồn, không cộng theo số văn bằng |
| Kết quả được chấp nhận nhưng không tính GPA | Ghi nhận tín chỉ và cách hiển thị đúng chính sách; không tự đưa điểm vào trung bình |
| Học phần đích đã được người học hoàn thành tại B | Phát hiện xung đột trước khi ghi; không cộng thêm tín chỉ cho cùng nghĩa vụ |
| Chuyển sang phiên bản chương trình đích mới sau công nhận | Đánh giá khả năng sử dụng lại quyết định theo quy tắc chuyển chương trình; không mặc nhiên giữ nguyên mọi ánh xạ |

## Sản phẩm mẫu: Hồ sơ chuyển trường của An từ tiếp nhận đến ghi nhận

### Đầu vào và căn cứ giả định

Tiếp tục ví dụ An ở mục 3.3: An thuộc khóa `K26`, học chương trình `CT-B-2026` tại B; hồ sơ công nhận `CN-AN-01` là nguồn chuyển trường từ A. Bảng điểm chính thức `A-TR-AN/v1` và đề cương tương ứng đã được xác minh, bao gồm ba kết quả đạt: `A-MATH-v2` 4 tín chỉ, `A-PROG1-v1` 2 tín chỉ và `A-PROG2-v1` 2 tín chỉ. Không có đóng góp đang hiệu lực cho hai học phần đích dưới đây.

Chính sách giả định của B `B-CN-2026.1` áp dụng cho khóa K26/chương trình này, cho phép các ánh xạ đã được thẩm định ở mục 3.3; chỉ công nhận tổ hợp lập trình khi đạt cả hai thành phần. Ký hiệu đích là `CN`, không đưa điểm nguồn vào GPA. Tín chỉ được ghi nhận có hiệu lực đáp ứng điều kiện hoàn thành học phần tiên quyết tương ứng; không tự tạo đăng ký lớp hay quyền ưu tiên chỗ học. Phạm vi mẫu chỉ có hai đề nghị này, chưa kết luận tổng trần công nhận hoặc điều kiện tốt nghiệp toàn chương trình.

### Bộ quy tắc và đầu ra đã hoàn tất

Các quy tắc sau được xét theo thứ tự. Nếu nhận lại đúng dòng đã ghi, trả kết quả đã có và dừng; với đề nghị mới, điều kiện chặn phải giải quyết trước khi đến bước phê duyệt:

| Quy tắc | Điều kiện kiểm tra | Kết quả cần lưu |
|---|---|---|
| R1 | Nhận lại cùng hồ sơ học, quyết định, dòng và phiên bản đã ghi thành công | Xác nhận đã ghi; không tạo đóng góp mới |
| R2 | Chưa xác minh đúng người học, bảng điểm hoặc đề cương | Chờ bổ sung, nêu chứng cứ thiếu; không ghi tín chỉ |
| R3 | Chương trình/khóa không thuộc `B-CN-2026.1` | Chờ chọn đúng căn cứ hoặc thẩm định theo thẩm quyền; không tự áp chính sách mới nhất |
| R4 | Đề nghị cho `B-PROG-v2` nhưng một thành phần tổ hợp chưa đạt | Không phê duyệt dòng đó theo quy tắc tổ hợp; không tự chuyển thành tự chọn |
| R5 | Yêu cầu đích đã có đóng góp hiệu lực hoặc đã hoàn thành tại B | Chặn cộng trùng; chuyển xử lý chọn/thay thế theo chính sách |
| R6 | Đủ chứng cứ, đúng phạm vi, đạt ánh xạ, không trùng và được đúng thẩm quyền duyệt | Ban hành quyết định, ghi đúng tín chỉ đích và ký hiệu `CN` khi đến hiệu lực |

Sau xác minh và thẩm định, người có thẩm quyền tại B ban hành `QD-B-026/v1`, có hiệu lực trong kỳ `B-2026-1`. Bản ghi nghiệp vụ cuối cùng gồm:

| Dòng | Tập kết quả nguồn, chứng cứ | Yêu cầu đích thuộc `CT-B-2026` | Tín chỉ đích | Ghi nhận và hiệu lực |
|---|---|---|---:|---|
| `L1` | `A-MATH-v2`; `A-TR-AN/v1` + đề cương đã xác minh | `B-MATH-v3` | 3 | `QD-B-026/v1/L1`, đã ghi, có hiệu lực, `CN`, không tính GPA |
| `L2` | `A-PROG1-v1` + `A-PROG2-v1`; cùng bảng điểm và hai đề cương đã xác minh | `B-PROG-v2` | 3 | `QD-B-026/v1/L2`, đã ghi, có hiệu lực, `CN`, không tính GPA |

Hồ sơ `CN-AN-01` giữ người học An, B là cơ sở quyết định, loại nguồn chuyển trường, khóa K26, `CT-B-2026`, `B-CN-2026.1`, kết quả xác minh, người phê duyệt và liên kết hai dòng quyết định. Đầu ra tích lũy của hồ sơ là **6 tín chỉ đích**, nguồn vẫn là **8 tín chỉ**; GPA của B không được bổ sung các điểm này. Màn hình tiến độ thể hiện hai yêu cầu đã đáp ứng bằng công nhận, không dựng hai lớp học phần tại B. Kỳ ghi nhận `B-2026-1` không thay thế các kỳ đã học tại A.

Các tiêu chí nghiệm thu đầu-cuối:

| Mã | Given: dữ kiện | When: thao tác | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC1 | Ba kết quả đạt, chứng cứ đã xác minh, khóa/chương trình và chính sách đúng như trên | Phê duyệt rồi ghi `QD-B-026/v1` khi có hiệu lực | Có đúng `L1`, `L2`; tổng 6 tín chỉ; không thay 8 tín chỉ trên nguồn |
| AC2 | Hai dòng đã ghi thành công | Gửi lại cùng quyết định để phục hồi sau lỗi kết nối | Tổng vẫn 6; không sinh hai dòng đóng góp trùng |
| AC3 | Bảng điểm điều chỉnh xác nhận `A-PROG2-v1` chưa đạt sau phúc khảo | Tiếp nhận chứng cứ `A-TR-AN/v2` | Mở xét điều chỉnh `L2`; giữ bản v1 và quyết định cũ; chưa tự xóa tín chỉ |
| AC4 | B đã ban hành quyết định điều chỉnh có hiệu lực, chấm dứt đóng góp `L2`, giữ `L1` | Ghi nhận điều chỉnh và đánh giá lại tiến độ | Tổng hiệu lực còn 3; yêu cầu `B-PROG-v2` chưa đáp ứng; rà soát các đánh giá tiên quyết đã dựa vào `L2` |

### Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Đối chiếu theo yêu cầu đích thay vì tổng tín chỉ nguồn:** giữ quan hệ nhiều–một của hai môn lập trình, nên giải thích được vì sao 8 tín chỉ nguồn chỉ đáp ứng 6 tín chỉ tại B.
2. **Khóa K26 đi cùng phiên bản chương trình và chính sách:** có thể kiểm tra đúng phạm vi áp dụng khi đổi chương trình; không dùng cùng tên ngành làm căn cứ thay thế phiên bản.
3. **Quyết định, dòng và phiên bản được truy vết riêng:** phân biệt lần gửi lại với quyết định sửa đổi, tránh tăng tích lũy do thao tác lặp hoặc cộng cả bản cũ và bản mới.
4. **Tách công nhận khỏi đăng ký lớp:** với học phần `B-ADV-v1` yêu cầu `B-PROG-v2`, đóng góp hiệu lực chỉ giải quyết nhánh tiên quyết theo chính sách mẫu. Đăng ký vào lớp cụ thể vẫn kiểm tra kỳ, lịch, sức chứa và danh sách chờ; không coi `L2` là giữ sẵn một suất.

Ngoại lệ phúc khảo ở AC3–AC4 không được xử lý bằng sửa điểm gốc hoặc âm thầm rút người học khỏi lớp đang học. B cần xác định phạm vi ảnh hưởng, thẩm quyền xử lý đăng ký phụ thuộc và căn cứ điều chỉnh của mình. Việc nguồn gửi tài liệu v2 chưa tự cho phép hủy quyết định; chỉ sau quyết định mới có hiệu lực mới thay đổi đóng góp theo phạm vi được duyệt. Nếu hồ sơ đã khóa sau tốt nghiệp, chuyển sang thủ tục tương ứng của B thay vì cập nhật như hồ sơ đang mở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng trạng thái “đã chuyển trường” để ghi toàn bộ bảng điểm vào B | Trộn tiếp nhận người học với thẩm định; tín chỉ chưa được duyệt vẫn xuất hiện trong tích lũy | Sai: nhập học xong là cộng hết → Đúng: từng dòng đích phải có quyết định có hiệu lực và kết quả ghi nhận |
| Nhập thỏa thuận trao đổi như kết quả đã hoàn thành | Nhầm kế hoạch với chứng cứ thực học; học phần rút hoặc chưa đạt vẫn được tính | Đối chiếu phiên bản thỏa thuận, bảng điểm chính thức và điều kiện tổ hợp; thiếu một thành phần thì chưa ghi học phần đích |
| Áp lộ trình liên thông chỉ theo tên bằng | Bỏ phiên bản chương trình nguồn; người ngoài phạm vi được miễn sai khối kiến thức | So `CD-A-2023` với phạm vi lộ trình; `CD-A-2025` cần căn cứ bao phủ hoặc thẩm định riêng, không tự mở rộng |
| Biến mỗi lần thi lại thành một nguồn 3 tín chỉ | Không tách lần thi khỏi lần đăng ký và kết quả chính thức; cộng trùng cùng quá trình học | Giữ quan hệ `R2 → E1, E2`, dùng kết quả chính thức của `R2` để xét một đóng góp đích |
| Ghi đè 4 tín chỉ nguồn thành 3 để khớp đích | Đánh mất sự thật nguồn; không kiểm toán được phép quy đổi | Lưu số và hệ đơn vị nguồn, rồi ghi 3 tín chỉ đích kèm ánh xạ; không sửa bảng điểm nguồn |
| Gửi lại quyết định tạo thêm dòng tích lũy | Nhận diện theo lần gửi thay vì dòng quyết định; 6 biến thành 12 tín chỉ | Đối chiếu hồ sơ học, quyết định, dòng và phiên bản; lần gửi lặp chỉ trả kết quả đã ghi |
| Nhận bảng điểm sau phúc khảo rồi xóa quyết định cũ | Trộn thay đổi chứng cứ với quyền thu hồi; mất lịch sử và bỏ sót đăng ký phụ thuộc | Giữ chứng cứ cũ/mới, xác định dòng chịu ảnh hưởng, xét điều chỉnh theo thẩm quyền rồi cập nhật đóng góp khi có hiệu lực |

## Bài thực hành

Các ca dưới đây độc lập, không cộng dồn tín chỉ giữa các ca. Chỉ dùng dữ kiện cho sẵn; không tự bổ sung quy định học vụ.

### Bài 1 (Ca A): Chuyển trường có học lại

Hồ sơ nguồn của Hà tại A thể hiện:

- Học phần `A-DB-v1`, kỳ `A-2024-2`, lần đăng ký `R1`: không đạt.
- Cùng học phần, kỳ `A-2025-1`, lần đăng ký `R2`: bảng điểm xác nhận đạt.
- Trong `R2` có lần thi `E1` không đạt và `E2` đạt; kết quả chính thức của `R2` đã được A xác nhận.
- B đề nghị xét vào `B-DB-v3` 3 tín chỉ, theo chính sách giả định `B-CN-2026.1`.
- Chính sách này cho phép xét kết quả chính thức đạt sau học lại; công nhận không tính điểm vào GPA.

Đích xét là chương trình `CT-B-2026`, khóa K26 tại B; `B-CN-2026.1` đã được xác định áp dụng cho nhóm này. Đầu ra: bảng bốn kết luận trả lời các câu dưới đây, chỉ rõ dữ kiện nào chưa biết, không tự tạo lớp/lần thi nguồn.

Câu hỏi:

1. Có bao nhiêu lần đăng ký và bao nhiêu lần thi được biết chắc từ dữ kiện?
2. Đối tượng nào là căn cứ kết quả đạt để xét?
3. Nếu được phê duyệt, có được ghi hai lần 3 tín chỉ vì Hà có hai lần đăng ký không?
4. Có được đưa điểm `E2` vào GPA của B không?

### Bài 2 (Ca B): Trao đổi chưa đủ điều kiện tổ hợp

Người học Lan đi trao đổi theo `LA-042/v2`. Thỏa thuận này đề nghị tổ hợp `X-A + X-B` thay thế học phần đích `B-C` 3 tín chỉ. Bảng điểm chính thức xác nhận đạt `X-A`, chưa đạt `X-B`. Chính sách của B yêu cầu đạt đủ tổ hợp, không công nhận một phần cho `B-C`. Chưa có quyết định cho phép dùng `X-A` vào một nhóm khác.

Lan thuộc chương trình `CT-B-2026`, khóa K26; quy tắc trên là `B-TD-2026.1` của B áp dụng cho nhóm này. Đầu ra: kết luận cho `B-C`, kết luận về phương án tự chọn và danh sách dữ liệu cần bảo toàn, kèm căn cứ cho mỗi kết luận.

Câu hỏi:

1. Có thể ghi 3 tín chỉ cho `B-C` ngay không?
2. Có thể tự chuyển `X-A` sang tín chỉ tự chọn không?
3. Những dữ kiện nào cần giữ để xử lý khi kết quả `X-B` thay đổi?

### Bài 3 (Ca C): Liên thông không đúng phạm vi lộ trình

Lộ trình `LT-09/v1` chỉ áp dụng cho chương trình nguồn `CD-A-2023`. Minh có văn bằng của A nhưng thuộc `CD-A-2025`. Hồ sơ có bảng điểm hợp lệ; chưa có lộ trình hoặc quyết định ngoại lệ bao phủ phiên bản 2025.

Minh đề nghị công nhận vào `DH-B-2026`, khóa liên thông K26 tại B. Chính sách giả định `B-LT-2026.1` yêu cầu đúng phạm vi chương trình nguồn của lộ trình hoặc quyết định ngoại lệ do đúng thẩm quyền ban hành. Đầu ra: ghi chú xử lý ba vấn đề dưới đây, phân biệt phần đủ căn cứ, phần cần bổ sung và quyết định tuyển sinh.

Câu hỏi:

1. Bảng điểm hợp lệ có đủ để áp dụng ngay lộ trình không?
2. Điều gì cần làm rõ trước khi quyết định công nhận theo lộ trình?
3. Việc chưa thể dùng `LT-09/v1` có đồng nghĩa Minh bị từ chối tuyển sinh không?

### Bài 4 (Ca D): Tổng hợp nguồn, tiên quyết và tranh suất cuối

Tại B, Mai thuộc khóa K26/chương trình `CT-B-2026`. Các dữ kiện độc lập với ba ca trên:

- `QD-M/v1` từ nguồn chuyển trường đã ghi nhận `B-PROG-v2` 3 tín chỉ hiệu lực. Hồ sơ trao đổi mới của Mai lại đề nghị cùng yêu cầu đích; chưa có quyết định thay thế hoặc chuyển sang yêu cầu khác.
- `B-CN-2026.1` áp dụng cho Mai: không cộng trùng cùng yêu cầu; công nhận hiệu lực thỏa tiên quyết tương ứng; không tính GPA. `B-DK-2026.1` áp dụng cho K26: đăng ký chỉ thành công khi đủ tiên quyết, không trùng lịch và còn chỗ tại lúc xác nhận; khi hết chỗ, có thể vào danh sách chờ nếu vẫn đủ điều kiện.
- Trong kỳ `B-2026-2`, lớp `L-ADV-01` của `B-ADV-v1` yêu cầu `B-PROG-v2`; lớp còn một chỗ. Lịch của Mai không trùng, Nam đã được xác nhận đủ mọi điều kiện và đăng ký thành công chỗ cuối trước khi yêu cầu của Mai được xác nhận.
- Lớp `L-ADV-02` còn chỗ nhưng trùng lịch với lớp Mai đã đăng ký. Danh sách chờ không được dùng để bỏ qua trùng lịch.
- Sau đó A gửi bảng điểm sửa sau phúc khảo làm kết quả nền của `QD-M/v1` chuyển thành chưa đạt. B mới tiếp nhận chứng cứ, chưa có quyết định điều chỉnh công nhận. Quy tắc của B yêu cầu mở rà soát ảnh hưởng; không tự hủy công nhận hay đăng ký từ thông báo nguồn.

Đầu ra: bảng quyết định có bốn dòng (đề nghị trao đổi trùng, `L-ADV-01`, `L-ADV-02`, chứng cứ sau phúc khảo), mỗi dòng nêu trạng thái, lý do và việc tiếp theo. Nêu tổng tín chỉ công nhận hiệu lực cho `B-PROG-v2` và các định danh phải lưu để rà soát sau này.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1 (Ca A):** Có hai lần đăng ký. Chỉ biết chắc hai lần thi của `R2`; dữ kiện không nói số lần thi trong `R1`. Căn cứ xét là kết quả chính thức đạt của `R2` cùng hồ sơ nguồn, không tách `E2` thành nguồn độc lập. Nếu phê duyệt đúng đề nghị thì đóng góp là một học phần đích 3 tín chỉ, không phải 6. Không đưa điểm vào GPA của B vì chính sách giả định đã quy định như vậy.

**Bài 2 (Ca B):** Chưa đủ điều kiện ghi nhận `B-C`. Không tự đổi `X-A` sang tự chọn. Cần giữ phiên bản thỏa thuận, quan hệ tổ hợp, bảng điểm và phiên bản điều chỉnh sau này, định danh quá trình học và chính sách áp dụng. Một kết quả thi lại được xác nhận có thể là căn cứ mở lại việc xét, nhưng chưa tự tạo quyết định mới.

**Bài 3 (Ca C):** Tính hợp lệ của bảng điểm không mở rộng phạm vi của lộ trình. Cần xác định lộ trình phù hợp hoặc cơ chế thẩm định/ngoại lệ được phép cho phiên bản 2025. Không suy ra việc từ chối tuyển sinh: tư cách tuyển sinh và công nhận tín chỉ là hai quyết định khác nhau. Ghi hồ sơ chờ căn cứ phù hợp, không ghi khối công nhận khi chưa có quyết định.

**Bài 4 (Ca D):**

| Dòng xử lý | Trạng thái và lý do | Việc tiếp theo |
|---|---|---|
| Đề nghị trao đổi cùng `B-PROG-v2` | Chặn cộng trùng; `QD-M/v1` đã đáp ứng cùng yêu cầu | Giữ hồ sơ nguồn mới, chuyển thẩm quyền xét chọn/thay thế nếu được chính sách cho phép |
| `L-ADV-01` | Mai đạt tiên quyết nhưng không đăng ký thành công vì Nam đã lấy chỗ cuối | Cho phép đề nghị vào danh sách chờ theo `B-DK-2026.1`; kiểm tra lại điều kiện khi được cấp chỗ, không tăng sức chứa |
| `L-ADV-02` | Không đủ điều kiện vì trùng lịch, dù còn chỗ | Chọn lớp không trùng hoặc xử lý thay đổi lịch/đăng ký hợp lệ; không dùng chờ để né điều kiện |
| Chứng cứ sau phúc khảo | Mở rà soát, chưa tự hủy `QD-M/v1` | Xác minh v2, liên kết v1, xác định dòng công nhận và đăng ký/danh sách chờ bị ảnh hưởng; chờ quyết định đúng thẩm quyền |

Tổng công nhận hiệu lực cho `B-PROG-v2` vẫn **3 tín chỉ**, vì chưa có quyết định thay đổi hiệu lực. Lưu Mai, K26, `CT-B-2026`, hai chính sách của B, nguồn chuyển trường và trao đổi, bảng điểm nguồn/các phiên bản, `QD-M/v1` và dòng công nhận, kỳ `B-2026-2`, hai mã lớp, lần đăng ký hoặc yêu cầu chờ thực tế và các mốc xác nhận chỗ. Không tạo một lần đăng ký thành công cho Mai ở `L-ADV-01`; nếu về sau có quyết định điều chỉnh, đánh giá lại tiên quyết và nhánh đăng ký/chờ bị ảnh hưởng theo chính sách B, không mặc nhiên giữ điều kiện cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao loại nguồn nên gắn với hồ sơ/kết quả thay vì chỉ gắn cố định vào người học?
2. Hai bảng điểm được nộp qua hai kênh có luôn tạo hai nguồn tích lũy độc lập không? Cần đối chiếu điều gì?
3. Một học phần có hai lần thi đạt khác với hai học phần nguồn cùng đạt như thế nào khi xét tổ hợp?
4. Vì sao một quyết định công nhận khối 12 tín chỉ chưa chắc đáp ứng tiên quyết của một học phần cụ thể?
5. Nếu quyết định có hiệu lực nhưng ghi nhận vào hồ sơ học tập thất bại, nên thể hiện trạng thái ra sao?
6. Vì sao không tự áp chính sách mới nhất cho một hồ sơ cũ, cũng không mặc định mọi hồ sơ cũ luôn theo chính sách ban đầu?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Một người có thể vào học bằng liên thông rồi đi trao đổi; hai tập kết quả có căn cứ khác nhau. Gắn loại nguồn với đúng hồ sơ giúp chọn bộ chứng cứ và luồng xét phù hợp thay vì ép cả lịch sử vào một nhãn.
2. Không. Cần đối chiếu người học, cơ sở nguồn, học phần/phiên bản, quá trình học, tài liệu và các đóng góp đã có; hai bản nộp có thể chỉ là hai bản sao cùng chứng cứ, không phải hai lần học.
3. Lần thi thuộc một lần đăng ký và đóng góp vào kết quả chính thức của học phần; nhiều lần thi không tạo nhiều thành phần kiến thức độc lập. Hai học phần riêng có thể tạo tổ hợp nhưng vẫn phải được đối chiếu và phê duyệt theo chính sách đích.
4. Khối có thể chỉ đóng góp vào một nhóm yêu cầu mà không ánh xạ từng học phần. Quyền đáp ứng tiên quyết cần một quy tắc hoặc quyết định riêng theo chương trình áp dụng, không suy ra từ số 12.
5. Giữ hai trục: quyết định có hiệu lực, ghi nhận lỗi/chưa hoàn tất. Theo dõi xử lý và thử lại có chống trùng; không báo “đã cập nhật tích lũy” khi thao tác ghi còn thất bại.
6. Cần đọc phạm vi, mốc chọn chính sách và điều khoản chuyển tiếp của B. Chính sách mới có thể chỉ áp dụng khóa mới hoặc có quy tắc chuyển tiếp; cả “luôn mới nhất” và “luôn bản cũ” đều có thể chọn sai căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tập kết quả có loại nguồn chuyển trường/trao đổi/liên thông đúng bối cảnh, không suy từ tên kênh tuyển sinh.
- [ ] Người học, cơ sở nguồn/đích, chương trình và phiên bản áp dụng cho khóa được định danh rõ.
- [ ] Chính sách có cơ sở ban hành, phiên bản, phạm vi và căn cứ chọn theo mốc học vụ/điều khoản chuyển tiếp.
- [ ] Chứng cứ chính thức, đề cương và thỏa thuận/lộ trình được kiểm đúng phiên bản, có kết quả xác minh và lý do chờ bổ sung.
- [ ] Học phần, lớp học phần, kỳ, lần đăng ký và lần thi không bị gộp; thông tin nguồn thiếu không bị điền giả.
- [ ] Quan hệ một–một, nhiều–một hoặc khối có căn cứ; tín chỉ nguồn được giữ riêng với đóng góp đích.
- [ ] Học lại, thi lại, rút học phần và tổ hợp chưa đạt đủ không tạo tín chỉ tự động.
- [ ] Kiểm tra trùng với công nhận đang hiệu lực và kết quả học tại B trước khi ghi; gửi lại cùng dòng không cộng thêm.
- [ ] Tín chỉ, cách hiển thị, GPA và tác động tiên quyết được ghi riêng theo chính sách; không tự suy ra học phí hay tốt nghiệp.
- [ ] Khi công nhận hỗ trợ đăng ký, vẫn kiểm tra lớp, kỳ, trùng lịch, chỗ còn lại và danh sách chờ theo chính sách đăng ký của cơ sở.
- [ ] Bảng điểm sau phúc khảo có liên kết phiên bản, phạm vi ảnh hưởng và quyết định điều chỉnh; lịch sử cũ không bị xóa.
- [ ] Chỉ người có quyền được xem chứng cứ cần thiết; trạng thái quyết định và trạng thái ghi nhận được kiểm tra riêng trước khi báo hoàn tất.

## 12. Kết luận

Nguồn chuyển trường, trao đổi và liên thông không chỉ là ba nhãn trên đơn xin công nhận. Mỗi nguồn mang một chuỗi bằng chứng và một bối cảnh đào tạo khác nhau:

- Chuyển trường cần giải thích kết quả đã có trước khi tiếp tục học tại nơi mới.
- Trao đổi cần nối kế hoạch được chấp thuận với danh mục thực học và kết quả sau học.
- Liên thông cần đối chiếu nền đào tạo trước với đúng phạm vi lộ trình và chương trình đích.

Điểm chung là phải giữ nguyên sự thật nguồn, phân biệt học phần với lớp học phần, kỳ, lần đăng ký và lần thi; sau đó ghi nhận phần được chấp nhận vào chương trình đích bằng quyết định có thể truy vết. Mọi điều kiện về thời hạn, giới hạn, điểm và đóng góp tốt nghiệp phải thuộc về một cơ sở đào tạo và một phiên bản chính sách cụ thể.

## Tài liệu tham khảo

Các tài liệu dưới đây là nguồn chính thống để tra cứu khung khái niệm và căn cứ; không thay thế quy chế cụ thể của cơ sở đích. Khi áp dụng thực tế, kiểm tra phạm vi pháp lý, hiệu lực, sửa đổi và quy định nội bộ tại thời điểm xử lý. Các mã chính sách B trong bài hoàn toàn giả định.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, đặc biệt nội dung về công nhận kết quả học tập và chuyển đổi tín chỉ. Tra cứu căn cứ trong bối cảnh Việt Nam, trách nhiệm quy định của cơ sở và các trường hợp học tập trước đó; tìm theo số văn bản tại [Cổng Bộ GDĐT](https://moet.gov.vn/), đồng thời kiểm tra văn bản sửa đổi/thay thế nếu có.
2. **European Commission, ECTS Users’ Guide (2015)**, các phần về credit recognition, learning agreements và học tập trong chương trình trao đổi. Tra cứu cách nối chuẩn đầu ra, khối lượng học tập, thỏa thuận trước học và kết quả thực học; truy cập [cổng giáo dục European Commission](https://education.ec.europa.eu/) theo đúng tên tài liệu, không lấy tỷ lệ tín chỉ trong một hệ làm quy tắc chung cho mọi cơ sở.
3. **Council of Europe và UNESCO, Convention on the Recognition of Qualifications concerning Higher Education in the European Region (Lisbon Recognition Convention, 1997)**, phần về công nhận giai đoạn học tập. Tra cứu nguyên tắc đánh giá bằng chứng và công nhận quá trình học, có lưu ý phạm vi áp dụng của công ước; tìm theo tên đầy đủ tại [Council of Europe](https://www.coe.int/). Nguồn này không phải quy chế học vụ tự động áp dụng cho B.
