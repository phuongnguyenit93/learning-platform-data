# Xác nhận tình trạng sinh viên tại một thời điểm

> **Trọng tâm bài học:** Tái dựng tình trạng của đúng hồ sơ, cơ sở và chương trình tại thời điểm `T`, theo các căn cứ đã được biết tại mốc `K`. **Nguyên tắc cốt lõi:** Mỗi kết luận phải truy được quyết định có thẩm quyền và phiên bản chính sách áp dụng; tình trạng sinh viên, điều kiện cấp giấy và tình trạng xử lý yêu cầu phải được xác định riêng.

## Mục tiêu học tập

- Xác định đúng hồ sơ, phạm vi chương trình, thời điểm `T` và mốc dữ liệu `K` của yêu cầu xác nhận.
- Phân biệt tình trạng đào tạo với tình trạng đăng ký học phần, thi, tài chính và tài khoản.
- Tái dựng tình trạng từ các quyết định có hiệu lực, kể cả quyết định cập nhật muộn.
- Thiết kế kết quả giải thích được bằng chứng cứ, chương trình áp dụng cho khóa và phiên bản chính sách.
- Xử lý rà soát, điều chỉnh hoặc thu hồi xác nhận theo thẩm quyền khi dữ liệu nguồn thay đổi.

## 1. Vấn đề nghiệp vụ cần giải quyết

“Người này có phải sinh viên của trường vào ngày 05/10 không?” không đồng nghĩa với “Hồ sơ hiện tại có trạng thái đang học không?”. Giữa hai ngày có thể phát sinh bảo lưu, thôi học, chuyển chương trình, trở lại học hoặc quyết định có hiệu lực hồi tố. Một người cũng có thể đang học ở chương trình này nhưng đã thôi học ở chương trình khác.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, xác nhận tình trạng sinh viên là việc xác lập một kết luận có căn cứ về **quan hệ đào tạo của một người với một cơ sở, chương trình và thời điểm cụ thể**. Kết luận được dùng để giải quyết một yêu cầu, chẳng hạn cấp giấy xác nhận đang theo học, xác minh thời gian từng theo học hoặc kiểm tra điều kiện của một thủ tục học vụ.

Bài học tập trung vào nghiệp vụ hồ sơ người học, không nhắc lại kỹ thuật BA cơ bản.

> Các cơ sở, mã hồ sơ, mốc thời gian và quy định trong ví dụ dưới đây đều là dữ liệu giả định để học phân tích nghiệp vụ. Không sử dụng như quy chế chung cho mọi trường hoặc như căn cứ pháp lý cho một cơ sở thực tế.

## 2. Trước hết phải xác định “tình trạng của ai, ở đâu, khi nào”

### 2.1. Đối tượng không chỉ là một mã sinh viên

Một người có thể có nhiều quan hệ đào tạo. Mã người, mã sinh viên, hồ sơ theo học và hồ sơ chương trình không nhất thiết là một đối tượng duy nhất.

| Khái niệm | Vai trò trong việc xác nhận |
|---|---|
| Người học | Cá nhân được định danh; không đủ để kết luận tình trạng tại một chương trình |
| Cơ sở đào tạo | Đơn vị chịu trách nhiệm về quan hệ đào tạo và nội dung xác nhận |
| Hồ sơ theo học | Quan hệ được thiết lập khi người học hoàn tất điều kiện nhập học theo quy định của cơ sở |
| Chương trình, ngành hoặc hệ đào tạo | Phạm vi mà tình trạng đang được xác định |
| Khóa tuyển sinh | Gắn hồ sơ với chương trình áp dụng và các quy định chuyển tiếp liên quan |
| Phiên bản chương trình áp dụng | Căn cứ giải thích yêu cầu học tập và tiến độ của hồ sơ đó, không tự thay bằng chương trình mới nhất |
| Quyết định học vụ | Căn cứ tạo ra hoặc thay đổi tình trạng, với thời gian hiệu lực và thẩm quyền cụ thể |

Ví dụ, người học P001 có hồ sơ HS-A thuộc chương trình A và HS-B thuộc chương trình B. HS-A đang tạm ngừng học, còn HS-B đang học. Hệ thống không được gán một nhãn “đang học” ở cấp cá nhân rồi dùng nhãn đó để xác nhận cho cả hai chương trình.

Nếu thủ tục chỉ cần xác nhận “còn ít nhất một quan hệ đào tạo đang hoạt động tại trường”, phải có quy tắc tổng hợp được cơ sở phê duyệt. Kết quả vẫn cần chỉ rõ phạm vi; không suy diễn thành “đang học tất cả các chương trình”.

### 2.2. Hợp đồng câu hỏi cần đủ thông tin

Một yêu cầu có thể mô tả bằng các trường sau:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Người học/hồ sơ | Đang xác minh đúng cá nhân và quan hệ đào tạo nào? |
| Cơ sở | Đơn vị nào có thẩm quyền xác nhận? |
| Phạm vi chương trình | Một chương trình, một hệ hay toàn bộ các quan hệ đào tạo tại cơ sở? |
| Thời điểm cần xác nhận `T` | Cần biết tình trạng tại thời điểm nào? |
| Mốc dữ liệu được biết `K` | Dùng toàn bộ dữ liệu hiện biết hay tái hiện dữ liệu đã biết vào một thời điểm trong quá khứ? |
| Mục đích | Xác nhận từng theo học, đang theo học hay phục vụ một thủ tục có điều kiện riêng? |
| Hình thức kết quả | Tra cứu nội bộ, bản dự thảo hay văn bản đã ký/cấp? |
| Độ chính xác thời gian | Ngày, thời điểm cụ thể, múi giờ và cách diễn giải ngày hiệu lực? |

“Xác nhận cho kỳ I” vẫn chưa đủ rõ: tình trạng tại ngày đầu kỳ, tại ngày nộp hồ sơ hay trong toàn bộ kỳ? Không tự chọn một ngày đại diện nếu câu hỏi thật sự nói về cả khoảng thời gian.

## 3. Phân biệt các chiều tình trạng

### 3.1. Tình trạng đào tạo khác tình trạng hoạt động học tập

| Chiều thông tin | Ví dụ | Không được tự suy ra |
|---|---|---|
| Tuyển sinh | Trúng tuyển, được mời nhập học | Đã trở thành sinh viên tại ngày trúng tuyển |
| Quan hệ đào tạo | Đang học, tạm ngừng, thôi học, đã tốt nghiệp theo danh mục của cơ sở | Có mặt tại lớp hoặc đang đăng ký học phần cụ thể |
| Tiến độ học tập | Đạt 80/120 tín chỉ theo chương trình áp dụng | Đã tốt nghiệp hoặc đã kết thúc quan hệ đào tạo |
| Đăng ký học tập theo kỳ | Chưa đăng ký, đang xử lý, đã xác nhận | Đương nhiên thôi học khi chưa có đăng ký |
| Tài chính | Có công nợ, được miễn giảm, đã thanh toán | Không còn là sinh viên khi còn nợ |
| Kỷ luật/cảnh báo | Cảnh báo học tập, hạn chế một thủ tục | Đã đình chỉ hoặc chấm dứt học nếu chưa có căn cứ tương ứng |
| Tài khoản số | Tài khoản bị khóa hoặc hết quyền truy cập | Quan hệ đào tạo đã kết thúc |

Danh mục trạng thái ở trên chỉ mang tính minh họa. Một cơ sở có thể dùng tên và phạm vi khác; bài toán triển khai phải xác định mã, ý nghĩa và văn bản quy định của từng trạng thái.

**Tình trạng tồn tại** và **đủ điều kiện được cấp một loại xác nhận** là hai kết luận riêng. Một hồ sơ có thể được xác định là đang học nhưng yêu cầu cấp văn bản đang chờ bổ sung giấy tờ. Không đổi tình trạng sinh viên thành “không đang học” chỉ để biểu diễn việc chưa cấp được văn bản.

### 3.2. Không nhầm các đối tượng học tập

- **Học phần**: đơn vị kiến thức trong chương trình, ví dụ CSDL201.
- **Lớp học phần**: đợt tổ chức giảng dạy học phần, ví dụ CSDL201-N01 trong kỳ 2026-HK1.
- **Kỳ học**: khoảng tổ chức hoạt động đào tạo theo lịch của cơ sở.
- **Lần đăng ký**: một lần người học đăng ký một lớp học phần, có thể chờ xử lý, chờ suất, được nhận, rút hoặc bị hủy.
- **Lần thi**: một lần dự thi/đánh giá theo quy định, gắn với dữ liệu học tập liên quan; không đồng nhất với lần đăng ký hoặc kết quả cuối cùng của học phần.

Hệ quả đối với xác nhận tình trạng:

1. Một lần đăng ký đang ở danh sách chờ vì tranh suất cuối không chứng minh sinh viên đã được nhận vào lớp; nó cũng không tự chứng minh người đó đã mất tư cách sinh viên.
2. Bị từ chối đăng ký vì thiếu điều kiện tiên quyết hoặc trùng lịch là kết quả của một yêu cầu học tập, không tự đổi trạng thái quan hệ đào tạo.
3. Học lại tạo ra lần đăng ký và kết quả cần phân biệt với lần học trước; không tạo một con người hoặc quan hệ đào tạo mới nếu cơ sở không quy định như vậy.
4. Phúc khảo có thể thay đổi điểm và kéo theo việc rà soát điều kiện học vụ. Chỉ khi có căn cứ làm thay đổi tình trạng thì hồ sơ tình trạng mới được cập nhật theo quy trình tương ứng.
5. Công nhận tín chỉ có thể làm thay đổi tiến độ theo chương trình áp dụng của khóa. “Đủ tín chỉ” chưa tự trở thành “đã được công nhận tốt nghiệp”.

Những dữ liệu này có thể là đầu vào cho quyết định học vụ, nhưng kết quả xác nhận cần truy được đến quyết định hoặc quy tắc có thẩm quyền, không dựa vào suy đoán từ màn hình đăng ký môn.

## 4. Thời gian là một phần của ý nghĩa nghiệp vụ

### 4.1. Ba mốc dễ bị nhập làm một

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngày ra quyết định | Ngày văn bản được ban hành | Quyết định được ký ngày 08/10 |
| Thời gian hiệu lực | Khoảng mà quyết định chi phối tình trạng | Tạm ngừng từ ngày 01/10 |
| Thời gian ghi nhận | Khi hệ thống có dữ liệu quyết định để sử dụng | Được nhập và xác nhận ngày 10/10 |

Ngày ký không mặc nhiên là ngày bắt đầu hiệu lực. Thời gian ghi nhận cũng không được dùng thay ngày hiệu lực. Nếu cơ sở không cho phép hồi tố, quy trình phải phát hiện và chuyển xử lý hồ sơ có ngày hiệu lực trước ngày được phép, thay vì lặng lẽ chấp nhận.

### 4.2. Hai câu hỏi lịch sử khác nhau

Ký hiệu:

- `T`: thời điểm nghiệp vụ cần xác định tình trạng.
- `K`: mốc dữ liệu được biết, tức chỉ xét các phiên bản đã được ghi nhận đến mốc này.

Hai yêu cầu sau có thể cho kết quả khác nhau:

- **Tái dựng hiện nay:** “Với dữ liệu hiện có, tình trạng ngày 05/10 là gì?”
- **Tái hiện quyết định cũ:** “Ngày 06/10, hệ thống đã dựa trên những dữ liệu nào để cấp xác nhận cho ngày 05/10?”

Câu thứ nhất dùng `T` trong quá khứ và `K` là mốc tra cứu hiện tại. Câu thứ hai dùng cả `T` và `K` trong quá khứ. Không gọi cả hai là một nút “xem lịch sử” mà bỏ mất khác biệt này.

### 4.3. Khoảng hiệu lực và ranh giới

Trong ví dụ học tập, cơ sở quy ước khoảng thời gian dạng **`[từ, đến)`**: có hiệu lực tại mốc đầu, không còn hiệu lực tại mốc cuối. Nếu mốc cuối chưa xác định, khoảng còn mở, không phải tự động kéo dài đến ngày tốt nghiệp dự kiến.

```text
Đang học:      [01/09/2024 00:00, 01/10/2026 00:00)
Tạm ngừng:    [01/10/2026 00:00, 01/02/2027 00:00)
Đang học lại: [01/02/2027 00:00, chưa có mốc kết thúc)
```

Nếu có quyết định trở lại học hợp lệ từ 01/02/2027, đúng mốc đó thuộc khoảng đang học lại, không còn thuộc khoảng tạm ngừng. **Nếu chưa có quyết định hoặc quy tắc tự chuyển trạng thái được phê duyệt**, không tự sinh khoảng đang học lại chỉ vì thời hạn tạm ngừng dự kiến đã hết.

Khi văn bản chỉ ghi ngày, phải biết cơ sở hiểu “đến ngày 31/01” có bao gồm toàn bộ ngày đó không. Chỉ chuyển sang mốc đầu ngày 01/02 sau khi đã xác định ý nghĩa. Không dùng tùy ý 23:59:59 vì có thể gây hở dữ liệu ở độ chính xác cao hơn.

Với yêu cầu theo ngày, nếu tình trạng đổi giữa ngày thì phải áp dụng quy tắc đã thống nhất: xác nhận tại một giờ quy định, trả các khoảng trong ngày hoặc chuyển xử lý thủ công. Một kết quả “ngày đó đang học” có thể che mất thay đổi quan trọng.

### 4.4. Quyết định tương lai và dữ liệu chưa hoàn tất

- Quyết định đã ghi nhận nhưng chưa đến hiệu lực không làm đổi tình trạng tại `T` trước mốc hiệu lực.
- Một đề nghị đang chờ duyệt không được đối xử như quyết định đã phê duyệt.
- Thiếu dữ liệu lịch sử không đồng nghĩa với “không phải sinh viên”. Có thể phải trả “chưa đủ căn cứ xác nhận”.
- Hai quyết định còn hiệu lực, mâu thuẫn và chưa rõ quan hệ thay thế không được giải quyết bằng cách lấy bản nhập mới nhất.

## 5. Ràng buộc chính sách theo cơ sở, khóa và phiên bản

Đối với mỗi kết luận, cần xác định **bộ quy định nào thực sự áp dụng**, thay vì lấy một bộ mặc định mới nhất.

| Nhóm căn cứ | Nội dung cần lưu vết |
|---|---|
| Quan hệ đào tạo | Cơ sở, hệ, chương trình, khóa và ngày thiết lập quan hệ |
| Chương trình | Phiên bản chương trình được áp dụng cho khóa/hồ sơ; quyết định chuyển chương trình nếu có |
| Quy định học vụ | Mã, phiên bản, hiệu lực và phạm vi áp dụng; quy định chuyển tiếp |
| Quyết định cá biệt | Mã quyết định, người có thẩm quyền, trạng thái phê duyệt, khoảng hiệu lực, hồ sơ bị tác động |
| Quy trình cấp xác nhận | Loại xác nhận, điều kiện, thẩm quyền ký, thời hạn và cách xử lý điều chỉnh |

Quy định dùng để xác định tình trạng tại `T` có thể khác phiên bản thủ tục cấp văn bản tại ngày phát hành. Chẳng hạn, xác nhận một giai đoạn của khóa K24 cần diễn giải tình trạng theo quy định học vụ áp dụng cho giai đoạn đó; cách cấp và ký văn bản hôm nay có thể theo quy trình hiện hành. Cơ sở phải quy định rõ cách phối hợp hai nhóm căn cứ này.

Một cấu hình minh họa:

```yaml
co_so: CS-A  # giả định
ho_so: HS-24017
chuong_trinh: CNTT
khoa: K24
chuong_trinh_ap_dung: CT-CNTT-K24-v1
quy_dinh_hoc_vu: HV-CS-A-2026-v2
pham_vi_quy_dinh: K24-he-chinh-quy
quy_trinh_cap_xac_nhan: XN-CS-A-2026-v3
mui_gio: Asia/Ho_Chi_Minh
```

Không sử dụng cấu hình này để mặc định cho các khóa hoặc trường khác. Nếu sinh viên chuyển sang chương trình khác, cần xác định quan hệ cũ kết thúc, chuyển tiếp hay cùng tồn tại; việc công nhận tín chỉ từ chương trình cũ được ghi riêng, không tự giữ nguyên tình trạng của quan hệ cũ.

## 6. Luồng nghiệp vụ xác nhận

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu] --> B[Xác minh người học và phạm vi hồ sơ]
    B --> C[Làm rõ T, K và mục đích]
    C --> D[Tập hợp căn cứ và phiên bản áp dụng]
    D --> E{Dữ liệu đủ và nhất quán?}
    E -- Không --> F[Chờ bổ sung hoặc xử lý xung đột]
    E -- Có --> G[Xác định tình trạng tại T]
    G --> H[Đánh giá điều kiện cấp theo mục đích]
    H --> I[Soạn kết quả và kiểm tra thẩm quyền]
    I --> J[Phê duyệt, ký và phát hành nếu đủ điều kiện]
    J --> K[Lưu bản đã cấp và dấu vết căn cứ]
```

### Bước 1: Tiếp nhận và định danh

Kiểm tra đúng hồ sơ, cơ sở, chương trình và người có quyền yêu cầu/nhận. Hai sinh viên trùng họ tên không phải một hồ sơ. Kết quả có chứa thông tin cá nhân nên phạm vi nội dung phải phù hợp mục đích và người nhận.

### Bước 2: Chốt câu hỏi thời gian

Ghi `T`, `K`, múi giờ và độ chính xác. Nếu yêu cầu là một khoảng, xác định rõ cần “đang học tại ít nhất một thời điểm” hay “đang học liên tục trong toàn khoảng”. Hai điều kiện này không tương đương.

### Bước 3: Thu thập căn cứ có thẩm quyền

Xác định quyết định nhập học, tạm ngừng, trở lại học, thôi học, chuyển chương trình, công nhận tốt nghiệp và các điều chỉnh liên quan. Chỉ dùng hồ sơ được duyệt theo quy trình của cơ sở. Liên kết bản thay thế/hủy bỏ với bản cũ để phân biệt “hết hiệu lực từ nay” và “bị điều chỉnh cho cả quá khứ”.

### Bước 4: Tái dựng tình trạng

Xét các phiên bản được biết tại `K`, sau đó xác định hiệu lực tại `T`. Việc lựa chọn căn cứ phải theo quan hệ thay thế, phạm vi và quy tắc ưu tiên đã được phê duyệt. Không dùng thời gian nhập liệu làm quy tắc ưu tiên ngầm.

Nếu không có khoảng bao phủ `T`, trả thiếu căn cứ hoặc không có quan hệ theo chứng cứ thực tế. Nếu có nhiều khoảng mâu thuẫn, chuyển xử lý xung đột. Tránh trả một kết luận có vẻ chắc chắn chỉ vì hệ thống bắt buộc chọn trong một danh sách trạng thái ngắn.

### Bước 5: Tách kết luận khỏi quyền cấp

Ví dụ:

```text
Tình trạng xác định: Tạm ngừng học theo quyết định QD-17.
Thời điểm xác nhận: 05/10/2026 12:00, Asia/Ho_Chi_Minh.
Kết quả yêu cầu: Không cấp mẫu “đang theo học” cho thời điểm này.
Hướng xử lý: Có thể dùng mẫu xác nhận lịch sử theo học nếu quy trình cho phép.
```

Không biến một yêu cầu không đạt điều kiện thành “không tìm thấy sinh viên”. Cũng không chủ động cấp loại văn bản khác khi chưa có yêu cầu hoặc thẩm quyền tương ứng.

### Bước 6: Cấp và lưu dấu vết

Bản đã cấp cần gắn mã xác nhận, phạm vi, thời điểm được xác nhận, ngày cấp, căn cứ, người phê duyệt/ký và phiên bản mẫu. Bản dự thảo không được trình bày như văn bản chính thức.

Trước khi phát hành, kiểm tra dữ liệu nguồn có thay đổi so với lúc duyệt không. Nếu có quyết định mới tác động đến `T`, phải tái đánh giá; không ký trên một bản xem trước đã lỗi thời.

## 7. Sản phẩm mẫu: xác nhận với quyết định nhập muộn

### 7.1. Dữ kiện

Tại cơ sở giả định CS-A:

- Hồ sơ HS-24017 thuộc khóa K24, chương trình CNTT, áp dụng CT-CNTT-K24-v1.
- Quy định học vụ HV-CS-A-2026-v2 áp dụng cho hồ sơ này ở các mốc đang xét.
- Người học được thiết lập quan hệ đang học từ 01/09/2024 theo quyết định nhập học đã ghi nhận.
- Quyết định QD-17 được ký ngày 08/10/2026 và ghi nhận/phê duyệt vào hệ thống lúc 09:00 ngày 10/10/2026.
- QD-17 cho phép tạm ngừng từ 00:00 ngày 01/10/2026 đến trước 00:00 ngày 01/02/2027. Ví dụ giả định rằng thẩm quyền và hiệu lực hồi tố này được quy định cho phép.
- Không có quyết định khác tác động đến tình trạng ngày 05/10.
- Các thời điểm đều theo Asia/Ho_Chi_Minh. Chưa giả định có quyết định trở lại học sau 01/02/2027.

### 7.2. Hai truy vấn, hai góc nhìn

| Truy vấn | `T` | `K` | Kết quả về dữ liệu |
|---|---|---|---|
| Tái hiện hồ sơ khi yêu cầu đầu tiên được xử lý | 05/10/2026 12:00 | 06/10/2026 09:00 | Dữ liệu lúc đó thể hiện đang học; QD-17 chưa được ghi nhận |
| Tái dựng cùng thời điểm với căn cứ cập nhật | 05/10/2026 12:00 | 11/10/2026 09:00 | Tạm ngừng học theo QD-17 có hiệu lực từ 01/10 |

Không được diễn giải dòng đầu thành khẳng định rằng văn bản cấp ngày 06/10 chắc chắn hợp lệ trong mọi phương diện. Nó giải thích **dữ liệu mà người xử lý khi đó có thể sử dụng**. Việc một xác nhận đã cấp có cần điều chỉnh, thu hồi hay giữ nguyên kèm giải trình phải theo quy trình và thẩm quyền của CS-A.

### 7.3. Nếu đã cấp một xác nhận ngày 06/10

Giả sử XN-0610 xác nhận tình trạng tại `T = 05/10/2026 12:00` và được ký ngày 06/10. Khi ghi nhận QD-17, cần:

1. Tìm các xác nhận đã cấp có phạm vi giao với khoảng bị thay đổi, không chỉ tìm bản cấp sau ngày 10/10.
2. Đánh dấu cần rà soát vì căn cứ hồi tố có thể làm thay đổi kết luận.
3. Chuyển người có thẩm quyền quyết định cách xử lý XN-0610 theo quy trình XN-CS-A-2026-v3.
4. Nếu phải cấp bản điều chỉnh/thay thế, liên kết hai bản và ghi lý do, ngày xử lý, người duyệt.
5. Giữ bản đã cấp và dấu vết xử lý theo quy định lưu trữ; không sửa âm thầm nội dung lịch sử để khiến bản cũ giống dữ liệu hôm nay.
6. Chỉ thông báo cho các bên đúng thẩm quyền, phạm vi và nội dung được phép; không tự gửi toàn bộ hồ sơ học vụ cho người đã nhận giấy.

Nếu QD-17 sau đó bị điều chỉnh, không đơn giản xóa nó. Phải biết quyết định điều chỉnh chỉ đổi thời gian từ một mốc mới hay sửa cả giai đoạn cũ, rồi rà soát lại những xác nhận bị ảnh hưởng.

### 7.4. Đầu ra hoàn chỉnh của một yêu cầu

Tiếp nối dữ kiện CS-A, yêu cầu YC-A-1110 được tiếp nhận lúc 09:00 ngày 11/10/2026, đề nghị xác nhận **đang theo học tại 12:00 ngày 05/10/2026**. Danh tính, quyền yêu cầu và phạm vi HS-24017 đã được kiểm tra. Trong tình huống này, XN-CS-A-2026-v3 quy định mẫu đang theo học chỉ được cấp khi kết luận tại `T` là đang học; người xử lý không được tự đổi sang mẫu lịch sử. Tập căn cứ đã duyệt gồm quyết định nhập học NH-A-24017 và QD-17, không có xung đột hay thay đổi tiếp trong lúc xét yêu cầu.

Quy tắc dùng cho loại yêu cầu này:

| Căn cứ tại `T`, được biết tại `K` | Điều kiện khác của mẫu | Kết quả xử lý |
|---|---|---|
| Đủ, nhất quán, kết luận đang học | Đạt | Lập dự thảo, chuyển duyệt và kiểm tra lại trước ký; chưa coi là đã cấp |
| Đủ, nhất quán, kết luận đang học | Chưa đạt | Giữ kết luận đang học, trả yêu cầu chờ bổ sung theo điều kiện còn thiếu |
| Đủ, nhất quán, kết luận tạm ngừng | Đã kiểm tra đầy đủ | Không đạt điều kiện mẫu đang theo học; không phát hành mẫu này |
| Thiếu hoặc mâu thuẫn | Bất kỳ | Chờ bổ sung/xử lý xung đột; không suy ra không còn là sinh viên |

Bản ghi kết quả nội bộ đã hoàn tất của YC-A-1110:

```yaml
yeu_cau: YC-A-1110
trang_thai_xu_ly: DA_KET_LUAN_KHONG_DAT_DIEU_KIEN_MAU
pham_vi:
  co_so: CS-A
  ho_so: HS-24017
  chuong_trinh: CNTT
  khoa: K24
  chuong_trinh_ap_dung: CT-CNTT-K24-v1
thoi_gian:
  T: "2026-10-05T12:00:00+07:00"
  K: "2026-10-11T09:00:00+07:00"
  mui_gio: Asia/Ho_Chi_Minh
  khoang_hieu_luc: "[tu, den)"
ket_luan:
  tinh_trang_dao_tao: TAM_NGUNG
  can_cu: [NH-A-24017, QD-17]
  hieu_luc_tam_ngung_tu: "2026-10-01T00:00:00+07:00"
  hieu_luc_tam_ngung_den: "2027-02-01T00:00:00+07:00"
  quy_dinh_hoc_vu: HV-CS-A-2026-v2
cap_xac_nhan:
  loai_de_nghi: DANG_THEO_HOC
  quy_trinh: XN-CS-A-2026-v3
  duoc_cap_mau_de_nghi: false
  ly_do: "Tai T, ho so dang tam ngung theo QD-17."
  van_ban_da_phat_hanh: null
  nguoi_kiem_tra: CAN_BO_HO_SO_A01
ra_soat_lien_quan:
  van_ban_cu: XN-0610
  trang_thai: CHO_NGUOI_CO_THAM_QUYEN_XU_LY
  ly_do: "QD-17 hoi to tac dong den thoi diem da xac nhan."
```

Các mã và nhãn trong bản ghi là quy ước minh họa, không phải định dạng bắt buộc của ngành. Kết quả gửi cho người yêu cầu chỉ cần nêu hồ sơ, thời điểm, tình trạng tạm ngừng và việc không đạt điều kiện mẫu đã đề nghị; không gửi toàn bộ căn cứ nội bộ. Bản ghi YC-A-1110 khép lại việc xét yêu cầu mới, còn xử lý văn bản cũ XN-0610 là một việc riêng chưa hoàn tất, không được ghi như đã thu hồi.

Ba lựa chọn thiết kế cần giải thích được:

1. **Lưu cả `T` và `K`:** Nhờ đó có thể đối chiếu kết luận mới với dữ liệu đã dùng ngày 06/10 mà không gán lỗi chắc chắn cho người xử lý cũ.
2. **Tách kết luận và việc cấp mẫu:** Tạm ngừng là kết luận học vụ; không đạt điều kiện mẫu là kết quả yêu cầu. Không biến từ chối mẫu thành xóa hồ sơ hoặc từ chối mọi loại xác nhận.
3. **Tách rà soát bản cũ:** Thay đổi hồi tố tạo việc rà soát có thẩm quyền, không sửa đè hoặc tự động thu hồi XN-0610. Giữ được bằng chứng về từng lần xử lý.

Tiêu chí chấp nhận cho luồng chính và ngoại lệ:

- **Given** dữ kiện YC-A-1110 và QD-17 đã được duyệt tại `K`, **When** xác định tình trạng tại `T`, **Then** trả tạm ngừng, không phát hành mẫu đang theo học, lưu đủ phạm vi và căn cứ như bản ghi trên.
- **Given** XN-0610 đã cấp cho cùng `T` trước lúc biết QD-17, **When** ghi nhận quyết định hồi tố, **Then** tạo việc rà soát liên kết XN-0610, giữ bản gốc và chờ kết luận có thẩm quyền, không đánh dấu đã thu hồi chỉ vì phát hiện tác động.
- **Given** xuất hiện căn cứ mới sau lúc duyệt dự thảo nhưng trước ký, **When** kiểm tra phát hành, **Then** dừng ký và tái đánh giá phiên bản căn cứ, không phát hành từ bản xem trước cũ.

## 8. Dữ liệu đầu ra và bằng chứng tối thiểu

### 8.1. Kết quả nghiệp vụ có thể giải thích

Một kết quả nội bộ nên đủ thông tin sau, nhưng không có nghĩa mọi trường đều phải in lên giấy gửi ra ngoài:

| Nhóm | Nội dung |
|---|---|
| Định danh | Mã hồ sơ, cơ sở, chương trình, khóa |
| Phạm vi thời gian | `T`, `K`, múi giờ, quy tắc diễn giải ngày |
| Kết luận | Tình trạng đã xác định hoặc chưa đủ căn cứ/xung đột cần xử lý |
| Căn cứ | Các quyết định được sử dụng, phạm vi hiệu lực, phiên bản dữ liệu |
| Quy định áp dụng | Chương trình của khóa và chính sách học vụ liên quan |
| Xử lý yêu cầu | Được cấp, không đạt điều kiện của loại xác nhận, chờ bổ sung, chờ duyệt |
| Phát hành | Mã xác nhận, phiên bản mẫu, người ký, ngày cấp nếu đã phát hành |
| Lịch sử thay đổi | Liên hệ với bản bị thay thế/điều chỉnh và lý do |

“Kết luận không đủ căn cứ” không phải một trạng thái đào tạo mới. Nó là trạng thái chất lượng/kết quả xử lý yêu cầu. Tương tự, “chờ ký” thuộc vòng đời xác nhận, không thuộc vòng đời sinh viên.

### 8.2. Nội dung gửi người nhận

Văn bản chỉ nên thể hiện các thông tin cần cho mục đích được phép. Nếu cần xác nhận đang theo học thì không mặc nhiên đính kèm bảng điểm, công nợ, lý do sức khỏe của việc tạm ngừng hoặc hồ sơ kỷ luật.

Cần làm rõ cơ sở có công bố mã tra cứu hay không, ai được tra cứu, tra cứu được những trường nào và cơ chế xác thực người nhận. “Có mã tra cứu” không mặc nhiên cho phép mọi người xem toàn bộ hồ sơ. Thời hạn sử dụng văn bản và thời hạn lưu dữ liệu là hai quy định khác nhau, không tự đồng nhất hoặc tự đặt số ngày.

## 9. Quy tắc kiểm soát cần thống nhất

| Mã minh họa | Quy tắc nghiệp vụ | Vì sao cần |
|---|---|---|
| XN-01 | Mỗi kết luận chỉ rõ hồ sơ, cơ sở, chương trình và `T` | Tránh xác nhận sai phạm vi |
| XN-02 | Lưu `K` và phiên bản căn cứ đã dùng | Tái hiện được cách xử lý trước đây |
| XN-03 | Không dùng hồ sơ đề nghị chưa duyệt như quyết định có hiệu lực | Tránh đổi tình trạng quá sớm |
| XN-04 | Nếu chính sách quy định các trạng thái loại trừ nhau, không chấp nhận hai trạng thái chính mâu thuẫn trên cùng phạm vi và thời điểm | Phát hiện chồng lấn thay vì che giấu |
| XN-05 | Không suy ra đang học chỉ từ tài khoản, đăng ký môn hoặc thanh toán | Các đối tượng có vòng đời khác nhau |
| XN-06 | Trạng thái chưa đủ dữ liệu và không có quan hệ phải phân biệt | Tránh kết luận âm tính sai |
| XN-07 | Thay đổi hồi tố kích hoạt rà soát các xác nhận có thể bị ảnh hưởng | Không bỏ sót bản đã cấp |
| XN-08 | Bản đã phát hành không bị sửa đè; điều chỉnh qua quan hệ phiên bản có thẩm quyền | Giữ khả năng giải trình |
| XN-09 | Kiểm tra lại căn cứ ngay trước phát hành khi dữ liệu có thể đã thay đổi | Tránh cấp từ bản dự thảo lỗi thời |
| XN-10 | Dùng chính sách đúng phạm vi và phiên bản, không mặc định mới nhất | Không áp nhầm quy định giữa khóa/cơ sở |

Các mã này là bộ kiểm soát cho ví dụ, không phải mã quy định thực tế. Với các chiều được phép cùng tồn tại, chẳng hạn đang học đồng thời bị cảnh báo, cần mô hình hóa riêng thay vì coi là xung đột trạng thái chính.

## 10. Bộ tình huống nghiệm thu

| Tình huống | Dữ kiện chính | Kết quả cần quan sát |
|---|---|---|
| Trước ngày nhập học | Có thông báo trúng tuyển nhưng quan hệ đào tạo chưa hiệu lực | Không tự xác nhận đang là sinh viên |
| Đúng mốc tạm ngừng | Tạm ngừng hiệu lực lúc 00:00 ngày 01/10; hỏi đúng mốc đó | Áp dụng trạng thái tạm ngừng theo quy ước khoảng đã chốt |
| Quyết định tương lai | Đã ghi nhận quyết định hiệu lực ngày 01/11; hỏi ngày 20/10 | Không dùng hiệu lực tương lai để đổi quá khứ |
| Đề nghị chưa duyệt | Có đơn xin thôi học, chưa có quyết định hoặc căn cứ được phép khác | Không tự xác nhận đã thôi học |
| Nhập muộn/hồi tố | `T` trước ngày ghi nhận, `K` trước và sau ngày ghi nhận | Hai truy vấn có thể khác; giải thích được căn cứ |
| Nhiều chương trình | A tạm ngừng, B đang học | Trả theo từng phạm vi, không ghi đè ở cấp cá nhân |
| Chưa đăng ký môn | Vẫn có quan hệ đang học, không có lần đăng ký được nhận trong kỳ | Không tự kết luận chấm dứt quan hệ |
| Danh sách chờ | Lần đăng ký tranh suất cuối chưa được nhận | Không xác nhận đã học lớp; không tự đổi tình trạng sinh viên |
| Phúc khảo | Điểm thay đổi nhưng quyết định tốt nghiệp chưa ban hành | Không tự kết luận đã tốt nghiệp |
| Công nhận tín chỉ | Đủ tín chỉ theo CT-CNTT-K24-v1 nhưng còn điều kiện xét khác | Xác định tiến độ riêng, chưa tự đổi sang đã tốt nghiệp |
| Xung đột quyết định | Hai căn cứ mâu thuẫn cùng hiệu lực, chưa rõ bản thay thế | Chuyển xử lý, không lấy bản nhập cuối |
| Thiếu lịch sử | Hồ sơ chuyển đổi không có đủ quyết định cho `T` | Trả chưa đủ căn cứ, không giả định không từng theo học |
| Dữ liệu đổi khi chờ ký | Có quyết định mới tác động đến `T` sau lúc lập dự thảo | Tái đánh giá trước phát hành |
| Hết hạn tạm ngừng | Hết thời hạn dự kiến nhưng chưa có căn cứ trở lại học | Không tự chuyển đang học nếu chính sách không cho phép |

Nghiệm thu cả phần giải thích và dấu vết: đúng nhãn nhưng không truy được quyết định áp dụng vẫn chưa đủ cho một quy trình xác nhận đáng tin cậy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng trạng thái hiện tại trả cho mọi ngày quá khứ | Chỉ lưu một nhãn mới nhất, nên xác nhận sai giai đoạn trước tạm ngừng | Tái dựng theo `T`, lọc phiên bản được biết tại `K`; với CS-A, phân biệt dữ liệu trước và sau 10/10 thay vì ghi tất cả là tạm ngừng |
| Chọn quyết định nhập cuối để giải quyết xung đột | Nhầm thứ tự nhập liệu với thẩm quyền thay thế, có thể dùng bản không chi phối hồ sơ | Kiểm tra phạm vi, hiệu lực, quan hệ hủy/thay thế đã duyệt; nếu chưa rõ thì chuyển xử lý xung đột, không tự chọn |
| Gộp tình trạng ở cấp cá nhân khi học hai chương trình | Mất phạm vi quan hệ đào tạo; tình trạng đang học B bị dùng để xác nhận sai cho A | Trả theo hồ sơ–cơ sở–chương trình; chỉ tổng hợp “ít nhất một quan hệ đang học” khi quy tắc thủ tục cho phép |
| Còn nợ hoặc chờ suất lớp thì ghi không phải sinh viên | Trộn điều kiện tài chính/đăng ký với quan hệ đào tạo, tạo kết luận âm tính sai | Giữ riêng tình trạng học vụ, lần đăng ký và điều kiện cấp mẫu; công nợ chỉ chặn thủ tục khi phiên bản chính sách áp dụng quy định rõ |
| Hết thời hạn tạm ngừng là tự chuyển đang học | Giả định có cơ chế tự trở lại dù chưa được phê duyệt, che mất khoảng thiếu căn cứ | Tìm quyết định trở lại hoặc quy tắc chuyển hợp lệ; nếu thiếu thì trả chưa đủ căn cứ, không tự kéo dài tạm ngừng hoặc tạo khoảng đang học |
| Sửa đè bản xác nhận cũ sau khi có quyết định hồi tố | Chỉ quan tâm dữ liệu mới, làm mất bằng chứng người ký đã dùng và nội dung người nhận từng nhận | Giữ bản đã phát hành, lập việc rà soát và liên kết bản điều chỉnh/thay thế nếu được duyệt; không đánh dấu đã thu hồi khi mới chờ xử lý |

## Bài thực hành

Các bài độc lập, dùng dữ kiện giả định và múi giờ Asia/Ho_Chi_Minh. Không suy thêm quy định của một trường thực tế vào các tình huống này.

### Bài 1. Tách kết luận học vụ khỏi trạng thái yêu cầu

Cơ sở CS-C có hồ sơ HS-C-01, chương trình CNTT, khóa K25, áp dụng CT-CNTT-K25-v1 và HV-CS-C-v1. Quyết định NH-C-01 xác lập quan hệ đang học từ 01/09/2025; đã ghi nhận từ 02/09/2025 và không có quyết định thay đổi đến `K = 03/11/2026 09:00`. Yêu cầu xác nhận tại `T = 02/11/2026 12:00`. Người học có công nợ, đã được nhận lần đăng ký học lại CSDL201-N02 kỳ 2026-HK1, chưa có lần thi mới. XN-CS-C-v2 không dùng công nợ làm điều kiện chặn cấp mẫu đang theo học, nhưng yêu cầu kiểm tra danh tính; bước kiểm tra này chưa hoàn tất.

Đầu ra: bảng bốn dòng cho tình trạng đào tạo, tình trạng lần đăng ký, tình trạng lần thi và xử lý yêu cầu cấp mẫu; mỗi dòng có kết luận và căn cứ. Nêu bước tiếp theo trước khi được lập dự thảo.

### Bài 2. Quyết định nhập muộn và bản xác nhận đã cấp

Dùng đúng dữ kiện giả định sau; không cần áp dụng quy chế của trường thực tế:

- Cơ sở CS-B, hồ sơ HS-25008, chương trình QTKD, khóa K25; chương trình áp dụng CT-QTKD-K25-v1.
- Quy định học vụ HV-CS-B-v1 áp dụng cho các mốc dưới đây. Quy trình cấp xác nhận XN-CS-B-v2 cho phép xác nhận lịch sử và yêu cầu rà soát bản đã cấp khi có thay đổi hồi tố.
- Đang học từ 00:00 ngày 01/09/2025, đã được ghi nhận trước các mốc hỏi.
- Quyết định tạm ngừng QD-B1 hiệu lực từ 00:00 ngày 15/10/2026 đến trước 00:00 ngày 15/01/2027; ghi nhận/phê duyệt lúc 10:00 ngày 20/10/2026. Giả định thẩm quyền và hồi tố được cho phép.
- Chưa có quyết định trở lại học. Không có quyết định khác tác động giai đoạn đang xét.
- Ngày 18/10/2026, xác nhận XN-B1 đã được cấp cho tình trạng lúc 12:00 ngày 17/10/2026, căn cứ dữ liệu được biết lúc cấp.
- Người học còn một khoản công nợ và đang chờ suất lớp học phần MKT201-N02 của kỳ 2026-HK1. Trong ví dụ, hai dữ kiện này không tự thay đổi tình trạng đào tạo và không phải điều kiện cấm cấp mẫu xác nhận lịch sử.
- Múi giờ Asia/Ho_Chi_Minh, khoảng hiệu lực `[từ, đến)`.

Hãy trả lời:

1. Tại `T = 17/10/2026 12:00`, tình trạng theo dữ liệu biết lúc `K = 18/10/2026 09:00` và lúc `K = 21/10/2026 09:00` khác nhau thế nào?
2. Cần làm gì với XN-B1 sau khi QD-B1 được ghi nhận? Có được sửa trực tiếp bản đã cấp không?
3. Có đủ căn cứ kết luận đang học trở lại vào ngày 16/01/2027 không?
4. Có thể dùng công nợ hoặc danh sách chờ để thay thế việc xác định tình trạng không?
5. Những căn cứ và phạm vi nào phải gắn với kết quả?

### Bài 3. Kiểm chứng ranh giới và nhiều chương trình

Cơ sở CS-D có người P-D với hai hồ sơ. HS-D-A thuộc chương trình A, khóa K24, CT-A-K24-v1; HV-CS-D-A-v1 yêu cầu quyết định trở lại học, không cho tự chuyển trạng thái. HS-D-A đang học trước 15/10/2026, sau đó tạm ngừng theo QD-DA trong khoảng `[15/10/2026 00:00, 15/01/2027 00:00)`. Chưa có căn cứ cho giai đoạn sau mốc cuối. HS-D-B thuộc chương trình B, khóa K25, CT-B-K25-v1; HV-CS-D-B-v1 xác lập đang học đến trước 15/01/2027 00:00, rồi thôi học theo QD-DB đúng mốc đó. Mọi căn cứ đều đã duyệt và được biết trước `K = 16/01/2027 09:00`.

XN-CS-D-v1 cho phép trả lời câu hỏi tổng hợp “có ít nhất một quan hệ đang học tại cơ sở không?”; trả “có” khi chứng minh được ít nhất một hồ sơ đang học, nhưng chỉ trả “không” khi đủ căn cứ cho toàn bộ hồ sơ trong phạm vi và không hồ sơ nào đang học.

Đầu ra: bảng kết luận riêng A, B và kết luận tổng hợp tại ba mốc `14/10/2026 23:59`, `14/01/2027 12:00`, `15/01/2027 00:00`. Giải thích vì sao không dùng tình trạng B điền vào A, không kéo dài QD-DA để lấp lịch sử trống.

### Bài 4. Thiết kế kiểm soát trước phát hành

Cơ sở CS-E có HS-E-01, CNTT, K26, CT-CNTT-K26-v1, HV-CS-E-K26-v1. HV-CS-E-K27-v2 chỉ áp dụng K27, không có điều khoản chuyển tiếp sang K26. Yêu cầu xác nhận đang theo học tại `T = 10/11/2026 12:00`. Lúc 09:00 ngày 12/11, dự thảo DT-E-01 đã duyệt dựa trên tập căn cứ V1 có quyết định nhập học, kết luận đang học. Lúc 09:10, QD-E-07 được ghi nhận/phê duyệt hợp lệ, cho tạm ngừng từ 01/11/2026; hồ sơ căn cứ đổi thành V2. XN-CS-E-v3 chỉ cho cấp mẫu đang theo học khi kết luận tại `T` là đang học và tập căn cứ lúc ký trùng tập đã duyệt. Đến 09:15 người ký mở dự thảo; chưa có bản nào được phát hành.

Đầu ra: bảng quyết định ít nhất ba dòng gồm điều kiện phiên bản căn cứ, kết luận tại `T`, hành động phát hành; hai tiêu chí Given–When–Then cho ca dữ liệu ổn định và ca đổi căn cứ; bản ghi xử lý DT-E-01 gồm `T`, `K` mới, chính sách áp dụng, lý do dừng ký, kết quả xét lại và liên kết phiên bản. Không tự tạo văn bản đã cấp hoặc áp HV-CS-E-K27-v2.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1**

| Chiều | Kết luận | Căn cứ |
|---|---|---|
| Đào tạo | Đang học tại `T` | NH-C-01, HV-CS-C-v1; không có thay đổi được biết tại `K` |
| Lần đăng ký | Đã được nhận học lại CSDL201-N02, kỳ 2026-HK1 | Dữ kiện lần đăng ký, không phải quyết định thiết lập quan hệ đào tạo |
| Lần thi | Chưa có lần thi mới | Không được suy ra đã thi hoặc có kết quả mới từ việc được nhận học lại |
| Cấp mẫu | Chờ hoàn tất kiểm tra danh tính, chưa cấp | XN-CS-C-v2; công nợ không chặn loại mẫu này theo dữ kiện |

Bước tiếp theo là kiểm tra đúng danh tính/quyền yêu cầu, sau đó kiểm tra đủ điều kiện còn lại để lập dự thảo, không đổi kết luận học vụ thành không đang học. Cách tách này giữ đúng ý nghĩa mỗi vòng đời.

**Bài 2**

1. Với `K` ngày 18/10, dữ liệu được biết thể hiện đang học vì QD-B1 chưa được ghi nhận. Với `K` ngày 21/10, cùng `T` thuộc khoảng tạm ngừng theo QD-B1. Đây là khác biệt giữa tái hiện dữ liệu lúc xử lý và tái dựng hiện nay.
2. XN-B1 cần được rà soát vì kết luận có thể bị tác động hồi tố. Không sửa đè bản đã phát hành. Người có thẩm quyền quyết định điều chỉnh/thay thế/thu hồi theo XN-CS-B-v2 và giữ liên kết cùng dấu vết. Không suy ra một cách xử lý cuối cùng khi đề bài chưa cho quy định cụ thể đó.
3. Chưa đủ căn cứ. Thời hạn tạm ngừng đã hết không tự chứng minh đã trở lại học; cần quyết định hoặc quy tắc chuyển trạng thái phù hợp. Không kéo dài tình trạng tạm ngừng hay tự chuyển đang học chỉ để lấp khoảng trống.
4. Không. Chúng là thông tin ở chiều tài chính và lần đăng ký lớp học phần, không thay quyết định xác định quan hệ đào tạo.
5. Kết quả gắn CS-B, HS-25008, QTKD, K25, CT-QTKD-K25-v1, `T`, `K`, múi giờ, quyết định áp dụng và HV-CS-B-v1. Nếu cấp văn bản, bổ sung XN-CS-B-v2, mã bản cấp, thời gian cấp và người có thẩm quyền.

**Bài 3**

| `T` | HS-D-A | HS-D-B | Tổng hợp theo XN-CS-D-v1 |
|---|---|---|---|
| 14/10/2026 23:59 | Đang học, trước mốc hiệu lực QD-DA | Đang học | Có ít nhất một quan hệ đang học |
| 14/01/2027 12:00 | Tạm ngừng, trong khoảng QD-DA | Đang học | Có, nhờ hồ sơ B; không xác nhận A đang học |
| 15/01/2027 00:00 | Chưa đủ căn cứ cho giai đoạn sau tạm ngừng | Thôi học theo QD-DB | Chưa đủ căn cứ kết luận có hay không cho toàn phạm vi |

Mốc cuối không thuộc khoảng QD-DA. Không có quyết định trở lại nên không thể khẳng định A đang học, nhưng cũng không thể xác nhận A tiếp tục tạm ngừng hay đã thôi học. Ở dòng cuối, thiếu căn cứ A ngăn kết luận tổng hợp “không”; trạng thái của B không lấp được khoảng trống đó.

**Bài 4**

| Tập căn cứ lúc ký so với lúc duyệt | Kết luận tại `T` | Hành động |
|---|---|---|
| Trùng, đủ và nhất quán | Đang học | Có thể ký sau khi các kiểm tra thẩm quyền và điều kiện còn lại đạt |
| Khác | Bất kỳ kết luận dự thảo | Dừng ký, đánh dấu dự thảo cần xét lại, tái dựng theo tập căn cứ mới |
| Trùng sau xét lại V2 | Tạm ngừng | Không phát hành mẫu đang theo học; kết thúc yêu cầu bằng lý do không đạt điều kiện mẫu |

- **Given** căn cứ lúc ký vẫn là V1, đủ/nhất quán và các điều kiện khác đạt, **When** kiểm tra phát hành mẫu đang theo học, **Then** cho phép ký đúng dự thảo đã duyệt và lưu V1 cùng mã bản cấp.
- **Given** dự thảo duyệt V1 nhưng lúc ký đã có V2 chứa QD-E-07, **When** mở DT-E-01 lúc 09:15, **Then** chặn ký, xét lại theo V2; kết luận tạm ngừng nên không cấp mẫu đề nghị.

Bản ghi xét lại: DT-E-01, CS-E/HS-E-01/CNTT/K26/CT-CNTT-K26-v1; `T = 10/11/2026 12:00`, `K = 12/11/2026 09:15`, Asia/Ho_Chi_Minh; HV-CS-E-K26-v1 và XN-CS-E-v3. Lý do dừng ký: tập căn cứ V1 khác V2; căn cứ mới QD-E-07 có hiệu lực bao phủ `T`; kết luận mới tạm ngừng, yêu cầu không đạt điều kiện mẫu, bản phát hành không có. Giữ dự thảo đã duyệt V1, liên kết bản xét lại V2 và người kiểm tra theo vai trò được phân công. Không áp quy định K27 vì hồ sơ thuộc K26; không “thu hồi” DT-E-01 vì đây chưa từng là văn bản đã cấp.

</details>

## Câu hỏi tự kiểm tra

1. Ngày ký quyết định, thời gian hiệu lực và thời gian ghi nhận khác nhau ở điểm nào?
2. Vì sao cùng `T` nhưng hai giá trị `K` có thể cho hai kết luận dữ liệu khác nhau?
3. “Chưa đủ căn cứ xác nhận” có phải một trạng thái đào tạo như đang học hoặc thôi học không?
4. Khi xét một yêu cầu ở thời điểm hiện tại cho giai đoạn cũ, vì sao không mặc định dùng tất cả chính sách mới nhất?
5. Nếu phúc khảo làm người học đạt đủ tín chỉ theo chương trình của khóa, có được xác nhận đã tốt nghiệp ngay không?
6. Mã tra cứu giấy xác nhận có cho phép người nhận xem toàn bộ hồ sơ học vụ không? Cần giới hạn điều gì?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Ngày ký là thời điểm ban hành văn bản; hiệu lực chỉ giai đoạn quyết định chi phối tình trạng; ghi nhận là khi căn cứ đã vào tập dữ liệu sử dụng. Dùng lẫn ba mốc sẽ tái dựng sai quá khứ hoặc áp sớm quyết định tương lai.
2. Quyết định có thể được ghi nhận muộn hoặc bị điều chỉnh hồi tố. `K` khác nhau chọn tập phiên bản được biết khác nhau; phải giải thích bằng căn cứ, không sửa mất kết quả lịch sử để hai lần tra cứu giống nhau.
3. Không. Đó là kết quả về mức đầy đủ/nhất quán của căn cứ trong việc xử lý yêu cầu. Nó không chứng minh quan hệ đào tạo đang tồn tại hay đã chấm dứt, nên không dùng thay cho nhãn học vụ.
4. Tình trạng tại giai đoạn cũ phải theo quy định học vụ áp dụng đúng cơ sở, khóa và hiệu lực; thủ tục ký hôm nay có thể theo quy trình cấp hiện hành. Cần kiểm tra phạm vi và chuyển tiếp cho từng nhóm, không áp ngược chính sách mới chỉ vì ngày phát hành mới.
5. Chưa. Phúc khảo đổi kết quả của lần đánh giá và có thể đổi tiến độ đáp ứng chương trình, nhưng tốt nghiệp còn cần các điều kiện và quyết định công nhận có thẩm quyền theo phiên bản chính sách áp dụng. Tín chỉ được công nhận hoặc học lại cũng không tự thay thế quyết định này.
6. Không. Phải xác định đối tượng được tra cứu, cách xác thực và các trường được phép xem theo mục đích. Chỉ xác minh nội dung cần thiết của bản cấp, không mặc nhiên lộ bảng điểm, công nợ hoặc lý do riêng tư của tạm ngừng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi yêu cầu ghi đúng hồ sơ, cơ sở, chương trình và khóa; ca học hai chương trình không bị gộp sai.
- [ ] Có `T`, `K`, múi giờ và quy ước diễn giải ngày/khoảng; kiểm thử đúng mốc đầu và mốc cuối.
- [ ] Kết luận truy được quyết định đã duyệt, thời gian hiệu lực và phiên bản căn cứ được biết tại `K`.
- [ ] Chọn đúng chương trình của khóa, quy định học vụ và quy trình cấp; kiểm tra phạm vi cùng điều khoản chuyển tiếp.
- [ ] Đề nghị chưa duyệt và quyết định tương lai không đổi tình trạng trước mốc hợp lệ.
- [ ] Thiếu lịch sử hoặc xung đột quyết định cho kết quả cần xử lý, không bị ép thành không phải sinh viên hoặc chọn bản nhập cuối.
- [ ] Trạng thái quan hệ đào tạo, điều kiện cấp mẫu và vòng đời yêu cầu được lưu riêng; công nợ/danh sách chờ không tự đổi quan hệ đào tạo.
- [ ] Hết thời hạn tạm ngừng không tự trở lại học khi thiếu quyết định hoặc quy tắc chuyển đã được phê duyệt.
- [ ] Căn cứ đổi giữa duyệt và ký làm dừng phát hành để xét lại; dữ liệu dự thảo cũ không được dùng âm thầm.
- [ ] Thay đổi hồi tố tìm được các xác nhận bị ảnh hưởng; bản đã cấp được giữ nguyên và liên kết việc rà soát/bản thay thế có thẩm quyền.
- [ ] Nội dung bản cấp và kết quả tra cứu chỉ lộ trường cần thiết cho người nhận được phép; bản dự thảo không bị hiểu là đã phát hành.

## 12. Kết luận

Xác nhận tình trạng sinh viên không phải là in nhãn trạng thái hiện tại. Đó là một kết luận có phạm vi, thời gian, căn cứ và thẩm quyền rõ ràng.

Một quy trình tốt luôn trả lời được: **hồ sơ nào, tại cơ sở và chương trình nào, ở thời điểm nào, theo dữ liệu được biết khi nào, dựa trên quy định phiên bản nào, và vì sao có kết luận đó**. Khi căn cứ thay đổi, quy trình phải giải thích và xử lý được tác động tới các xác nhận đã cấp, thay vì viết lại lịch sử.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu các nội dung nghỉ học tạm thời, thôi học, chuyển chương trình và công nhận tốt nghiệp làm nền để đối chiếu quy chế riêng của cơ sở; cần kiểm tra văn bản sửa đổi, hiệu lực và phạm vi áp dụng cho giai đoạn thực tế. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **NCES, Common Education Data Standards (CEDS), miền dữ liệu Postsecondary và Enrollment**. Tra cứu thuật ngữ, phạm vi hồ sơ và các phần tử dữ liệu về quan hệ theo học khi trao đổi dữ liệu; chuẩn dữ liệu không thay thế quyết định học vụ hay quy trình cấp xác nhận của trường. Cổng chính thức: [CEDS](https://ceds.ed.gov/).
3. **W3C, PROV-O: The PROV Ontology, W3C Recommendation**. Tra cứu mô hình nguồn gốc bằng chứng giữa dữ liệu, hoạt động xử lý và người/đơn vị chịu trách nhiệm để thiết kế dấu vết kết luận, điều chỉnh và phiên bản bản cấp; mô hình không quy định tư cách sinh viên hoặc tính hợp lệ hồi tố. Tra theo tên khuyến nghị trên cổng chính thức: [W3C](https://www.w3.org/).

Các nguồn trên hỗ trợ tra cứu quy chế đào tạo, chuẩn hóa dữ liệu và lưu vết căn cứ. Không nguồn nào được dùng để tự áp các mã HV-CS-A hay XN-CS-A giả định cho trường thật; triển khai phải bổ sung quy định học vụ, quyết định cá biệt và quy trình cấp đã được cơ sở phê duyệt cho đúng phiên bản.

