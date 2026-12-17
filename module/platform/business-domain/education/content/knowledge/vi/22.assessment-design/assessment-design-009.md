# Phê duyệt phương án đánh giá trước khi tổ chức lớp

> **Trọng tâm bài học:** Phê duyệt một phiên bản phương án đánh giá cho đúng học phần, chương trình của khóa và lớp học phần, kèm bằng chứng thẩm định và điều kiện triển khai. **Nguyên tắc cốt lõi:** Một quyết định đã duyệt không thay thế kiểm tra tiên quyết, trùng lịch hay sức chứa và không cho phép sửa ngược nội dung đã áp dụng cho từng lần đăng ký, lần thi.

## Mục tiêu học tập

- Xác định đúng đối tượng và phạm vi của một quyết định phê duyệt.
- Phân biệt phê duyệt nội dung đánh giá với cho phép mở lớp, mở đăng ký và tổ chức thi.
- Thiết kế các cổng kiểm soát có điều kiện đạt và bằng chứng trước khi lớp nhận đăng ký.
- Xử lý sửa đổi, mất hiệu lực và thay thế phương án mà không làm mất dấu chính sách đã áp dụng.
- Kiểm chứng học lại, thi lại, phúc khảo và công nhận tín chỉ theo chương trình của khóa và phiên bản chính sách.

## 1. Mục tiêu và phạm vi

Phương án đánh giá xác định người học phải cung cấp bằng chứng gì để chứng minh đạt chuẩn đầu ra học phần, bằng chứng được chấm như thế nào và kết quả được sử dụng ra sao. Trước khi một lớp học phần được tổ chức, cơ sở đào tạo cần bảo đảm phương án đó đúng chương trình, đúng chính sách áp dụng và thực hiện được với nguồn lực dự kiến.

Trong nghiệp vụ quản lý đào tạo, một quyết định “đã duyệt” chỉ có giá trị khi trả lời đủ bốn câu hỏi:

1. Duyệt **phiên bản nào** của phương án?
2. Duyệt cho **học phần, chương trình, khóa và phạm vi triển khai nào**?
3. Ai có thẩm quyền duyệt theo **chính sách nào**?
4. Quyết định cho phép thực hiện việc gì, và việc gì vẫn phải chờ kiểm tra khác?

Bài học tập trung vào hồ sơ, quy tắc, trạng thái và tình huống ngoại lệ của nghiệp vụ phê duyệt. Không lặp lại kiến thức BA cơ bản như kỹ thuật phỏng vấn, cách viết yêu cầu chung hoặc cách tổ chức workshop.

> Toàn bộ tên cơ sở, mã chương trình, tỷ trọng điểm và quy tắc định lượng trong ví dụ dưới đây là giả định học tập. Khi triển khai thực tế phải dùng quy định do đúng cơ sở đào tạo ban hành, đúng đối tượng và phiên bản hiệu lực; không coi ví dụ là quy chế chung của ngành giáo dục.

## 2. Xác định đúng các đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong bài học | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị học tập có mã, số tín chỉ và chuẩn đầu ra theo phiên bản | Duyệt một mã học phần rồi mặc nhiên áp dụng cho mọi phiên bản nội dung |
| Chương trình áp dụng cho khóa | Bộ yêu cầu đào tạo được gắn với khóa và lộ trình của người học | Dùng chương trình mới nhất thay cho chương trình của khóa đang học |
| Kỳ học | Khoảng tổ chức đào tạo có lịch và các mốc quản lý | Coi mọi lớp trong cùng kỳ đều dùng một chính sách |
| Lớp học phần | Một đợt triển khai cụ thể của học phần trong kỳ học | Đồng nhất lớp với học phần trong danh mục |
| Lần đăng ký | Một lần người học đăng ký học phần vào lớp, với vòng đời và kết quả riêng | Ghi đè lần đăng ký cũ khi học lại |
| Lần thi | Một lần dự thi hoặc đánh giá thi được quản lý riêng, gắn với đăng ký và thành phần liên quan | Tạo một lần đăng ký mới chỉ vì người học thi lại |
| Phương án đánh giá | Nội dung, hình thức, thành phần, tỷ trọng, chuẩn đầu ra và quy tắc xử lý kết quả | Coi việc có đề thi là đã có phương án đầy đủ |
| Phiên bản phương án | Một bản nội dung có định danh, lịch sử sửa đổi và phạm vi áp dụng rõ ràng | Sửa bản đã duyệt tại chỗ, làm thay đổi ý nghĩa quyết định cũ |
| Quyết định phê duyệt | Bằng chứng người có thẩm quyền chấp nhận một phiên bản trong phạm vi cụ thể | Chỉ lưu một cờ đúng/sai trên học phần |

Một học phần có thể được mở thành nhiều lớp học phần; một người học có thể có nhiều lần đăng ký do học lại; trong một lần đăng ký có thể có nhiều lần thi nếu chính sách cho phép. Phương án đánh giá phải làm rõ quy tắc nào áp dụng ở từng cấp.

Ví dụ: học phần CSDL có một bài thi cuối kỳ. Sinh viên đăng ký học lần đầu ở lớp CSDL-01 và được thi lại theo quy định thì vẫn thuộc lần đăng ký đó. Sang kỳ sau sinh viên học lại toàn bộ ở lớp CSDL-03 thì phải có lần đăng ký mới. Kết quả thi lại và kết quả học lại không được hòa thành một bản ghi “điểm mới nhất” không rõ nguồn gốc.

### 2.1. Hai lớp phạm vi thường gặp

Cơ sở đào tạo có thể tổ chức hồ sơ thành:

- **Phương án khung:** gắn với phiên bản học phần và các chương trình, khóa được phép áp dụng. Nội dung gồm chuẩn đầu ra, các thành phần đánh giá và quy tắc tính điểm.
- **Phương án triển khai:** gắn với lớp học phần hoặc nhóm lớp cụ thể. Nội dung bổ sung gồm giảng viên, hình thức thực hiện, mốc đánh giá, nguồn lực và các điều chỉnh được phép.

Không bắt buộc mọi cơ sở phải dùng hai hồ sơ riêng. Nếu dùng một hồ sơ duy nhất, vẫn phải thể hiện được hai phạm vi trên và quyết định nào kiểm soát từng phần. Phương án khung đã duyệt chưa chứng minh lớp cụ thể có đủ phòng máy, người chấm hoặc lịch thi phù hợp.

## 3. Hồ sơ đủ điều kiện trình duyệt

Một hồ sơ cần cho phép người duyệt đánh giá chất lượng học thuật, tính phù hợp chính sách và khả năng thực hiện, thay vì chỉ xem tổng tỷ trọng có bằng 100% hay không.

| Nhóm nội dung | Dữ liệu hoặc bằng chứng cần có | Câu hỏi người duyệt phải trả lời |
|---|---|---|
| Định danh và phạm vi | Mã học phần, phiên bản đề cương, số tín chỉ, chương trình, khóa, kỳ và lớp liên quan | Phương án này thực sự áp dụng cho ai? |
| Căn cứ áp dụng | Mã, phiên bản, phạm vi, thời điểm hiệu lực của chính sách; điều khoản chuyển tiếp và ngoại lệ | Dùng đúng chính sách của nhóm người học chưa? |
| Chuẩn đầu ra | Các chuẩn đầu ra học phần, mức độ cần đạt và quan hệ với thành phần đánh giá | Có chuẩn đầu ra bắt buộc nào chưa được đánh giá không? |
| Thành phần đánh giá | Mã thành phần, hình thức, cá nhân/nhóm, tỷ trọng, thang điểm, rubric hoặc hướng dẫn chấm | Bằng chứng có đủ để phân biệt mức độ đạt không? |
| Quy tắc tổng hợp | Công thức, điểm tối thiểu nếu có, cách làm tròn, trạng thái thiếu điểm, điều kiện đạt | Có thể tính lại kết quả mà không cần đoán ý giảng viên không? |
| Tổ chức thực hiện | Mốc dự kiến, thời lượng, địa điểm hoặc nền tảng, quy mô, thiết bị, người chấm | Phương án có khả thi với lớp này không? |
| Trường hợp đặc biệt | Vắng có phép, thi lại, học lại, miễn thành phần nếu được phép, công nhận tín chỉ | Từng trường hợp dựa vào quy định nào? |
| Phúc khảo và công bố | Phần nào được phúc khảo, lưu bài, quyền truy cập, mốc và thẩm quyền xử lý | Kết quả sau phúc khảo có truy xuất được không? |
| Kiểm soát thay đổi | Lịch sử phiên bản, lý do sửa, đối tượng bị ảnh hưởng, thông báo cần thực hiện | Ai đã biết và chấp nhận sự thay đổi? |

“Chưa có lịch thi chi tiết” không tự động đồng nghĩa “không được duyệt”. Cần xác định cổng nào chỉ yêu cầu khung thời gian và cổng nào bắt buộc có lịch chi tiết. Nếu phương án đòi thi thực hành có giám sát mà chưa chứng minh được sức chứa phòng máy, đó có thể là thiếu sót ngăn phê duyệt triển khai, dù lịch chính xác chưa đến hạn chốt.

### 3.1. Kiểm tra nội dung thay vì chỉ kiểm tra biểu mẫu

Các kiểm tra có giá trị nghiệp vụ gồm:

- Tỷ trọng hợp lệ theo chính sách; tổng tỷ trọng đúng nhưng không có bằng chứng cho một chuẩn đầu ra bắt buộc vẫn chưa đạt.
- Thành phần mang tên “bài nhóm” nhưng chuẩn đầu ra yêu cầu năng lực cá nhân phải có cách nhận diện đóng góp cá nhân.
- Rubric và thang điểm thống nhất với công thức tính điểm; không để điểm thô trên thang 20 được cộng trực tiếp như thang 10.
- Phân biệt điểm 0 với chưa có điểm, chưa dự thi, đang chờ xử lý và được miễn hợp lệ.
- Công thức nêu rõ thứ tự kiểm tra ngưỡng, làm tròn và xếp loại; không để hai đơn vị hiểu khác nhau.
- Cách xử lý vi phạm học thuật, hỗ trợ tiếp cận và bảo quản minh chứng phải dẫn đến chính sách riêng thích hợp, không tự đặt chế tài trong phương án.

## 4. Quyền hạn và các cổng kiểm soát

### 4.1. Vai trò được xác định theo quy định của cơ sở

Một mô hình giả định có thể chia trách nhiệm như sau:

| Vai trò | Trách nhiệm chính | Giới hạn |
|---|---|---|
| Chủ trì học phần | Soạn phương án, giải trình, đề xuất phạm vi | Không tự phê duyệt hồ sơ mình soạn nếu chính sách yêu cầu độc lập |
| Bộ môn hoặc hội đồng chuyên môn | Kiểm tra chuẩn đầu ra, hình thức và chất lượng đánh giá | Không tự miễn điều kiện học vụ ngoài thẩm quyền |
| Đơn vị khảo thí | Kiểm tra khả năng tổ chức thi, chấm, bảo mật và phúc khảo | Không tự thay đổi chuẩn đầu ra học phần |
| Đơn vị đào tạo | Kiểm tra chương trình theo khóa, chính sách và phạm vi triển khai | Không tự sửa nội dung đánh giá trong lúc kiểm tra |
| Người có thẩm quyền | Ban hành quyết định chấp thuận hoặc từ chối trong phạm vi được giao | Việc ủy quyền phải còn hiệu lực, đúng đơn vị và đúng loại quyết định |
| Đơn vị tổ chức lớp | Dùng phương án đã được chấp thuận để chuẩn bị triển khai | Không coi bản nháp mới là bản đã được duyệt |

Không suy ra quyền duyệt chỉ từ chức danh hiển thị hoặc vai trò kỹ thuật trong phần mềm. Cần xét cơ sở đào tạo, đơn vị phụ trách, phạm vi học phần, thời gian ủy quyền và xung đột lợi ích theo quy định cụ thể.

### 4.2. Tách những quyết định dễ bị nhập làm một

| Cổng | Nội dung được xác nhận | Những điều chưa được xác nhận chỉ bởi cổng này |
|---|---|---|
| Duyệt phương án khung | Nội dung đánh giá phù hợp học phần, chương trình và chính sách | Một lớp cụ thể đã đủ nguồn lực |
| Chấp thuận triển khai cho lớp | Lớp dùng đúng bản đã duyệt và có điều kiện tổ chức phù hợp | Mọi sinh viên đều được phép đăng ký |
| Mở đăng ký | Lớp đủ điều kiện nhận đăng ký theo quy trình mở lớp | Từng người học vượt qua tiên quyết, trùng lịch và giới hạn tín chỉ |
| Chốt tổ chức thi | Danh sách đủ điều kiện, lịch, phòng và nhân sự thi hợp lệ | Kết quả đã được chấm và công nhận |
| Công nhận kết quả | Điểm và các quyết định liên quan đã hoàn tất đúng thẩm quyền | Được sửa ngược phương án từng áp dụng |

Một cơ sở có thể gộp một số cổng vào cùng quyết định. Khi đó hồ sơ phải ghi rõ quyết định bao gồm những nội dung gì. Không để người vận hành tự hiểu “đã duyệt phương án” đồng nghĩa “có thể mở đăng ký ngay”.

### 4.3. “Duyệt có điều kiện” cần giới hạn rõ

Nếu chính sách cho phép duyệt có điều kiện, mỗi điều kiện phải có người chịu trách nhiệm, hạn hoàn tất, bằng chứng và hành động bị chặn khi chưa hoàn tất.

Ví dụ: chấp thuận nội dung phương án nhưng chưa cho triển khai thi thực hành đến khi đơn vị khảo thí xác nhận đủ máy và giám sát. Điều kiện không được chỉ ghi “bổ sung sau” rồi cho phép mọi thao tác như hồ sơ hoàn chỉnh.

Các thiếu sót như sai chương trình áp dụng, chưa có quy tắc tính điểm hoặc thiếu phê duyệt bắt buộc nên được trả sửa theo chính sách, không được che bằng trạng thái có điều kiện.

## 5. Vòng đời hồ sơ và quy trình phê duyệt

### 5.1. Trạng thái của hồ sơ

| Trạng thái | Ý nghĩa | Hành động hợp lệ điển hình |
|---|---|---|
| Bản nháp | Nội dung đang soạn, chưa có hiệu lực | Sửa, kiểm tra sơ bộ, trình duyệt |
| Chờ thẩm định | Một phiên bản cụ thể đã được trình | Ghi nhận ý kiến; trả sửa; chuyển bước nếu đủ |
| Yêu cầu sửa | Có nội dung phải xử lý trước khi xét tiếp | Tạo bản chỉnh sửa, giải trình và trình lại |
| Chờ phê duyệt | Đã đủ các ý kiến bắt buộc | Người có thẩm quyền quyết định |
| Đã phê duyệt | Quyết định đã chấp thuận đúng phiên bản và phạm vi | Gắn vào lớp phù hợp; không sửa nội dung đã duyệt tại chỗ |
| Bị từ chối | Hồ sơ không được chấp thuận ở lượt xét này | Lưu lý do; lập hồ sơ khác nếu được phép |
| Bị thay thế | Có phiên bản mới được chỉ định thay thế trong phạm vi xác định | Giữ để truy xuất lịch sử, không gắn mới ngoài phạm vi còn hiệu lực |
| Bị thu hồi | Quyết định bị rút theo thẩm quyền | Chặn sử dụng mới và xử lý tác động theo quyết định |

Không nên dùng duy nhất trạng thái “đã duyệt” để suy ra hiệu lực sử dụng. Ngoài trạng thái còn phải xét ngày hiệu lực, phạm vi, quyết định thu hồi hoặc thay thế và tình trạng điều kiện còn mở.

Việc tạo bản nháp phiên bản mới không làm bản đã duyệt cũ tự mất hiệu lực. Ngược lại, bản đã duyệt cho một kỳ không được tự động kéo dài sang kỳ tiếp theo chỉ vì chưa có bản mới.

### 5.2. Luồng xử lý đầy đủ

```mermaid
flowchart TD
    A["Xác định học phần, chương trình của khóa và lớp"] --> B["Lập hồ sơ và đóng phiên bản trình"]
    B --> C["Thẩm định học thuật, chính sách và nguồn lực"]
    C --> D{"Đủ ý kiến bắt buộc và đúng phạm vi?"}
    D -- "Chưa đủ" --> E["Trả sửa, nêu nội dung cần thẩm định lại"]
    E --> B
    D -- "Đủ" --> F["Kiểm tra lại thẩm quyền và phiên bản trước quyết định"]
    F --> G{"Quyết định chấp thuận?"}
    G -- "Không" --> H["Lưu từ chối cùng lý do"]
    G -- "Có" --> I["Ban hành quyết định gắn chính xác phiên bản"]
    I --> J{"Đủ điều kiện triển khai và đã công bố?"}
    J -- "Chưa" --> K["Giữ chặn mở đăng ký và hoàn tất bằng chứng"]
    K --> J
    J -- "Đủ" --> L["Cho lớp nhận yêu cầu đăng ký"]
    L --> M["Xét từng người: tiên quyết, lịch, phạm vi và chỗ"]
```

Sơ đồ mô tả tuyến chấp thuận trong ví dụ; từng cổng phải được cấu hình theo quy định của cơ sở. Nhánh trả sửa tạo phiên bản trình mới khi nội dung thay đổi; nhánh chưa đủ điều kiện triển khai không làm quyết định đã ban hành tự biến mất.

1. **Xác định phạm vi.** Chọn phiên bản học phần, chương trình của khóa và các lớp dự kiến. Nếu lớp nhận nhiều nhóm chương trình, khai báo rõ từng nhóm.
2. **Lập phương án.** Điền các thành phần đánh giá, chuẩn đầu ra, công thức và quy tắc cho trường hợp đặc biệt.
3. **Kiểm tra trước trình.** Phát hiện thiếu dữ liệu, tỷ trọng sai, căn cứ hết hiệu lực hoặc phạm vi mâu thuẫn.
4. **Đóng phiên bản trình duyệt.** Ghi nhận nội dung được gửi, người trình, thời điểm, các tài liệu căn cứ và phiên bản của chúng.
5. **Thẩm định theo tuyến.** Các đơn vị có thể kiểm tra song song nếu quy trình cho phép. Ý kiến bắt buộc phải hoàn tất trước quyết định cuối.
6. **Trả sửa khi cần.** Ghi rõ vấn đề, vị trí, yêu cầu sửa. Nếu thay đổi ảnh hưởng phần đã thẩm định, phải xin ý kiến lại theo quy định; không giữ nguyên chữ ký cho nội dung đã khác.
7. **Kiểm tra lần cuối trước quyết định.** Xác nhận người duyệt còn thẩm quyền, không phát sinh sửa đổi đồng thời và căn cứ vẫn áp dụng.
8. **Ban hành quyết định.** Lưu phiên bản được duyệt, phạm vi, hiệu lực, điều kiện, người duyệt, căn cứ và lý do.
9. **Gắn vào lớp học phần.** Lớp tham chiếu chính xác phiên bản và quyết định tương ứng. Kiểm tra nguồn lực và các điều kiện còn mở trước khi cho phép triển khai.
10. **Công bố và theo dõi thay đổi.** Người học và đơn vị tổ chức được tiếp cận thông tin cần biết; lưu bằng chứng công bố theo chính sách.

Sự kiện “đã phê duyệt” cần chỉ ra phiên bản và phạm vi, không chỉ có mã học phần. Nếu thông báo chưa gửi thành công, quyết định có thể vẫn tồn tại; nhưng cổng yêu cầu đã công bố phải tiếp tục bị chặn đến khi có bằng chứng phù hợp.

## 6. Những quy tắc cần diễn đạt kiểm chứng được

### 6.1. Áp dụng đúng chương trình và chính sách

Không chỉ lưu “quy chế hiện hành”. Hồ sơ cần chỉ rõ:

- Cơ sở đào tạo và đơn vị ban hành.
- Mã văn bản hoặc chính sách, phiên bản và ngày hiệu lực.
- Khóa, chương trình, hình thức đào tạo và phạm vi học phần chịu tác động.
- Quy định chuyển tiếp: giữ chính sách cũ, chuyển sang chính sách mới hoặc cần quyết định riêng.
- Ngoại lệ được chấp thuận và người có thẩm quyền chấp thuận.

Ngày phê duyệt mới hơn không có nghĩa mọi khóa phải dùng chính sách mới hơn. Một lớp học ghép nhiều khóa có thể cần hai phạm vi đánh giá được quản lý rõ; nếu không bảo đảm tổ chức đúng hai phạm vi thì phải tách lớp hoặc xin phương án khác theo thẩm quyền.

Nếu hai căn cứ có vẻ xung đột và chưa xác định được thứ tự ưu tiên, kết quả kiểm tra là **cần làm rõ**, không phải tự chọn căn cứ thuận tiện hơn.

### 6.2. Điều kiện để gắn phương án vào lớp

Có thể mô tả quy tắc bằng biểu thức nghiệp vụ:

```text
Cho phép sử dụng phương án cho lớp khi:
  đúng cơ sở và đơn vị chịu trách nhiệm
  VÀ khớp phiên bản học phần
  VÀ bao phủ các chương trình, khóa thuộc phạm vi của lớp
  VÀ quyết định cho phép sử dụng tại mốc nghiệp vụ đang xét
  VÀ không bị thu hồi hoặc thay thế đối với phạm vi đó
  VÀ các điều kiện bắt buộc tại cổng này đã hoàn tất
  VÀ lớp không có điều chỉnh vượt phạm vi cho phép.
```

Nếu thiếu dữ liệu để xác nhận một điều kiện thì chưa được xem là đạt. Tuy nhiên, thông báo nên phân biệt “không hợp lệ” với “chưa đủ bằng chứng” để người xử lý biết cần làm gì tiếp.

### 6.3. Đăng ký học và các tình huống biên

Phương án đã duyệt là một đầu vào để tổ chức lớp, không thay thế việc xét điều kiện đăng ký.

| Tình huống | Liên hệ với phương án đã duyệt | Kiểm tra nghiệp vụ còn cần |
|---|---|---|
| Điều kiện tiên quyết | Phương án dựa trên nền tảng người học dự kiến đã có | Xét tiên quyết theo chương trình của khóa; dùng kết quả được công nhận hợp lệ |
| Trùng lịch | Thi thực hành hoặc đánh giá bắt buộc có thể tạo ràng buộc lịch | Xét lịch học và lịch đánh giá theo chính sách; lịch chưa chốt không được coi là chắc chắn không trùng |
| Tranh suất cuối | Phương án có thể giới hạn quy mô theo phòng, thiết bị và người chấm | Chỉ một đăng ký được xác nhận nếu còn đúng một chỗ; không vượt sức chứa vì cả hai cùng đã xem thấy còn chỗ |
| Danh sách chờ | Được xét khi có chỗ theo quy tắc ưu tiên | Kiểm tra lại điều kiện tại lúc chuyển lên, gồm bản phương án còn được phép dùng |
| Học lại | Lần đăng ký mới có thể thuộc kỳ và lớp khác | Xác định chương trình của người học, chính sách học lại và bản phương án hợp lệ cho lớp mới |
| Thi lại | Có thể là lần thi mới của đăng ký hiện có | Kiểm tra quyền thi lại, điểm được giữ, điểm thay thế và hạn chế theo đúng chính sách |
| Phúc khảo | Cần rubric, bài làm và công thức đã áp dụng | Dùng phiên bản gốc để xét lại kết quả; không lấy rubric mới thay thế âm thầm |
| Công nhận tín chỉ | Có thể làm người học không cần học học phần đích hoặc đáp ứng tiên quyết | Phải có quyết định công nhận và ánh xạ chương trình; không tự biến thành điểm từng thành phần |

Các tình huống trên giúp kiểm tra tính đầy đủ của phạm vi và việc sử dụng quyết định. Chúng không biến quy trình phê duyệt phương án thành nơi tự động quyết định toàn bộ điều kiện học vụ của từng sinh viên.

### 6.4. Chống duyệt nhầm phiên bản và thao tác đồng thời

Tình huống: người duyệt đang xem phiên bản 1.2, trong khi người soạn vừa sửa tỷ trọng và tạo phiên bản 1.3. Nếu hệ thống chỉ nhận thao tác “duyệt học phần CSDL”, quyết định có thể vô tình áp dụng cho nội dung người duyệt chưa xem.

Quy tắc cần có:

- Thao tác phê duyệt phải chỉ đúng phiên bản đã xem và bộ hồ sơ được thẩm định.
- Nếu nội dung thay đổi, thao tác cũ bị từ chối với yêu cầu xem lại; không tự chuyển chữ ký sang bản mới.
- Hai người cùng gửi quyết định cuối không được sinh hai quyết định mâu thuẫn cho cùng lượt xét.
- Yêu cầu gửi lại do mất kết nối không được tạo trùng quyết định.
- Nếu căn cứ hoặc thẩm quyền thay đổi giữa lúc mở hồ sơ và lúc xác nhận, phải kiểm tra lại trước khi ghi quyết định.
- Quyết định và bản nội dung mà nó duyệt phải được liên kết nhất quán; không có trạng thái đã duyệt mà không xác định được nội dung tương ứng.

Đây là các ràng buộc nghiệp vụ về tính toàn vẹn. Việc chọn cơ chế kỹ thuật cụ thể thuộc thiết kế giải pháp.

## 7. Ví dụ hoàn chỉnh: duyệt phương án học phần Cơ sở dữ liệu

### 7.1. Dữ kiện giả định

Cơ sở đào tạo **EDU-A** dự kiến mở lớp **CSDL-271-01**, kỳ **HK1-2027**, tối đa **40 người học**. Lớp triển khai học phần **CSDL**, phiên bản **HP-3**, thuộc chương trình **CNTT-2027.1** áp dụng cho khóa **K2027**.

Để so sánh phạm vi, chương trình **CNTT-2026.2** áp dụng cho khóa **K2026** vẫn dùng chính sách riêng theo điều khoản chuyển tiếp. Lớp CSDL-271-01 ban đầu chỉ được đề xuất cho K2027, không mặc nhiên nhận K2026.

Bộ dữ kiện chính sách của EDU-A cho ví dụ này:

| Mã/phiên bản | Phạm vi và quy tắc được dùng trong ví dụ |
|---|---|
| HV-2027.1 | Áp dụng cho CNTT-2027.1/K2027 trong HK1-2027; để đăng ký CSDL cần đạt Lập trình cơ bản hoặc có quyết định công nhận tương đương; không được có xung đột các buổi bắt buộc đã xác định |
| DG-2027.1 | Với CSDL/HP-3 của K2027: tỷ trọng 20%–30%–50%; điểm tổng tối thiểu 5,0 và điểm thi cuối kỳ tối thiểu 4,0; kiểm tra ngưỡng cuối kỳ trên điểm thành phần đã chốt trước khi xét điểm tổng làm tròn |
| DG-2026.2 | Theo điều khoản chuyển tiếp cho CNTT-2026.2/K2026: tỷ trọng 30%–20%–50%; không có ngưỡng riêng 4,0 của thi cuối kỳ; không được tự áp dụng DG-2027.1 |
| PD-2027.1 | Chủ trì soạn, bộ môn thẩm định nội dung, khảo thí xác nhận khả năng thi thực hành, trưởng khoa được ủy quyền duyệt; bắt buộc công bố phương án trước khi nhận đăng ký |
| THI-2027.1 | Trong lần đăng ký K2027, nếu thuộc diện thi lại được phép thì giữ hai thành phần đầu và thay điểm thi cuối kỳ bằng điểm lần thi lại được công nhận; không tự chọn điểm cao nhất |
| CK-2027.1 | Quyết định công nhận tín chỉ phải ghi chương trình đích và học phần được công nhận; chỉ khi được công nhận đủ học phần tiên quyết mới dùng để vượt kiểm tra tiên quyết |

Các chính sách trên chỉ là dữ kiện được đặt cho tình huống, không mô tả quy định của một trường thực tế. Nếu đưa vào vận hành, từng dòng phải có văn bản gốc, thẩm quyền và phạm vi hiệu lực tương ứng.

Phương án **PA-CSDL-1.2** được đề xuất như sau:

| Thành phần | Hình thức | Tỷ trọng | Chuẩn đầu ra chính |
|---|---|---:|---|
| TP1 | Bài cá nhân thiết kế mô hình dữ liệu | 20% | CLO1: xây dựng mô hình dữ liệu |
| TP2 | Bài thực hành nhóm kèm giải trình cá nhân | 30% | CLO2: xây dựng truy vấn và kiểm chứng kết quả |
| TP3 | Thi thực hành cá nhân có giám sát | 50% | CLO2 và CLO3: vận dụng ràng buộc và giao dịch dữ liệu |

Mỗi thành phần dùng thang 10. Bài nhóm có rubric tách sản phẩm chung và minh chứng cá nhân; không dùng cùng một điểm cho cả nhóm mà thiếu căn cứ đánh giá cá nhân. Công thức điểm tổng:

```text
Điểm tổng thô = TP1 × 0,20 + TP2 × 0,30 + TP3 × 0,50

Chỉ tính kết quả cuối khi mọi thành phần đã chốt
hoặc có quyết định xử lý hợp lệ theo chính sách.

Đạt khi:
  TP3 đã chốt >= 4,0
  VÀ điểm tổng làm tròn một chữ số thập phân >= 5,0.

Quy tắc làm tròn của tình huống:
  làm tròn số học; chữ số tiếp theo từ 5 thì tăng.
```

Giả sử TP1 = 7,0; TP2 = 8,0; TP3 = 3,5:

```text
Điểm tổng thô = 7,0 × 0,20 + 8,0 × 0,30 + 3,5 × 0,50
               = 1,40 + 2,40 + 1,75 = 5,55
Điểm tổng làm tròn = 5,6
Kết quả = Không đạt, vì TP3 < 4,0.
```

Người duyệt phải nhìn thấy quy tắc ngưỡng, không chỉ thấy công thức cho ra 5,6. Nếu TP3 chưa chấm, kết quả phải còn chờ hoàn tất, không tự đổi TP3 thành 0.

Nếu người học này đủ điều kiện thi lại và lần thi lại TP3 được công nhận là 6,0 theo THI-2027.1:

```text
Điểm tổng tính lại = 1,40 + 2,40 + 6,0 × 0,50 = 6,80
Điểm tổng làm tròn = 6,8
Kết quả = Đạt.
```

Vẫn giữ lần thi đầu 3,5 trong lịch sử. Điểm sử dụng hiện tại là 6,0 do quy tắc thay thế đã nêu, không phải vì hệ thống mặc định lấy điểm lớn nhất.

### 7.2. Kết quả thẩm định và quyết định

Trong lượt trình đầu:

- Bộ môn xác nhận các chuẩn đầu ra đã có minh chứng, nhưng yêu cầu bổ sung rubric giải trình cá nhân cho TP2.
- Khảo thí thông báo một phòng chỉ có 20 máy. Nếu tổ chức 40 người cùng lúc thì không khả thi.
- Chủ trì đề xuất chia hai ca 20 người, dùng bộ đề tương đương và bố trí giám sát để hạn chế trao đổi giữa ca. Đây là nội dung cần khảo thí thẩm định, không tự coi là đã giải quyết.
- Đơn vị đào tạo phát hiện phạm vi có thêm K2026 nhưng hồ sơ chỉ viện dẫn DG-2027.1.

Quyết định phù hợp ở thời điểm này là **yêu cầu sửa**, chưa phê duyệt triển khai:

1. Bổ sung rubric cá nhân của TP2.
2. Hoàn thiện phương án tổ chức hai ca và xác nhận nguồn lực.
3. Loại K2026 khỏi phạm vi lớp đang xét, hoặc lập phạm vi riêng đáp ứng DG-2026.2 rồi thẩm định lại.

Sau khi phạm vi chỉ còn K2027 và các nội dung trên đã được thẩm định, người có thẩm quyền duyệt **PA-CSDL-1.3** bằng quyết định **QD-PA-017**. Quyết định ghi rõ CSDL/HP-3, CNTT-2027.1/K2027, HK1-2027 và lớp CSDL-271-01.

Bản 1.2 đã được thẩm định một phần không tự trở thành bản được duyệt. Phải lưu được chính xác các ý kiến nào còn áp dụng và các phần sửa đã được xác nhận lại.

**Sản phẩm đầu ra sau khi hoàn tất các yêu cầu sửa:** hồ sơ quyết định nghiệp vụ dưới đây đủ để kiểm tra việc sử dụng, không chỉ là nhãn “đã duyệt”. Các minh chứng phải được lưu cùng phiên bản trình; bảng này là bản đặc tả học tập, không phải văn bản hành chính có hiệu lực.

| Trường kiểm soát | Nội dung của hồ sơ hoàn tất |
|---|---|
| Định danh quyết định và nội dung | QD-PA-017 duyệt PA-CSDL-1.3, không duyệt bản 1.2 |
| Phạm vi | EDU-A; CSDL/HP-3; CNTT-2027.1/K2027; HK1-2027; CSDL-271-01; tối đa 40 người |
| Căn cứ và thẩm quyền | DG-2027.1, PD-2027.1; trưởng khoa có ủy quyền còn hiệu lực theo hồ sơ tại lúc xác nhận |
| Bằng chứng học thuật | Bộ môn đã xác nhận ma trận CLO và rubric TP2 có minh chứng cá nhân trên chính bản 1.3 |
| Bằng chứng tổ chức | Khảo thí đã xác nhận hai ca 20 người, phòng máy, giám sát và bộ đề tương đương; không để đề xuất chưa xác nhận thành bằng chứng hoàn tất |
| Quy tắc kết quả | TP1/TP2/TP3 là 20%/30%/50%, thang 10; tổng làm tròn một chữ số; tổng ít nhất 5,0 và TP3 đã chốt ít nhất 4,0; chưa có điểm không tự thành 0 |
| Trường hợp đặc biệt | Thi lại dùng THI-2027.1 và lưu cả các lần thi; công nhận tiên quyết dùng CK-2027.1; học lại tạo lần đăng ký mới; phúc khảo dùng rubric đã áp dụng |
| Điều kiện mở đăng ký | Quyết định chỉ được sử dụng trong phạm vi trên khi chưa bị thu hồi/thay thế, đủ điều kiện triển khai và có bằng chứng công bố theo PD-2027.1 |
| Lưu vết | Bản 1.2, ý kiến trả sửa, bản 1.3, xác nhận lại các phần bị ảnh hưởng, ủy quyền, quyết định và bằng chứng công bố đều truy xuất được |

Để hoàn tất kịch bản, xét mốc đơn vị đã lưu bằng chứng công bố PA-CSDL-1.3 và hoàn tất các điều kiện triển khai nêu trên. Lớp khi đó được nhận yêu cầu đăng ký; từng yêu cầu vẫn qua HV-2027.1, CK-2027.1 và kiểm tra chỗ. Nếu chưa có bằng chứng công bố thì dừng tại cổng này, không mặc định kịch bản đã hoàn tất.

Ba lựa chọn thiết kế quan trọng:

1. **Liên kết quyết định với phiên bản, không chỉ mã học phần:** bảo đảm chữ ký chỉ áp dụng cho nội dung đã thẩm định, giúp tái hiện phương án khi phúc khảo.
2. **Ghi rõ chương trình của khóa và giới hạn lớp:** tránh dùng DG-2027.1 cho K2026 hoặc suy ra đã duyệt là được vượt sức chứa 40 người.
3. **Tách bằng chứng duyệt và bằng chứng công bố:** quyết định hợp lệ nhưng thông báo chưa hoàn tất vẫn chưa mở đăng ký; việc gửi lại thông báo không cần tạo một quyết định trùng.

Nhánh ngoại lệ đã gặp là đề nghị thêm K2026 vào hồ sơ chỉ dẫn DG-2027.1. Đầu ra đúng là yêu cầu sửa phạm vi hoặc thẩm định một phạm vi riêng theo DG-2026.2, không gắn thêm người học vào QD-PA-017 sau khi ký.

### 7.3. Kiểm chứng ở các bước tiếp theo

- Một sinh viên K2027 có quyết định công nhận đủ học phần Lập trình cơ bản theo CK-2027.1 có thể được xem là thỏa tiên quyết. Quyết định ấy không tạo ra điểm TP1, TP2 hoặc TP3 của CSDL.
- Một sinh viên K2026 không được đưa vào phạm vi QD-PA-017 chỉ vì còn chỗ trống. Cần xử lý sự phù hợp chương trình và phương án trước.
- Hai sinh viên cùng tranh chỗ thứ 40: chỉ một người được xác nhận; người còn lại vào danh sách chờ nếu đủ điều kiện. Việc phương án đã duyệt không cho phép tăng thành 41.
- Khi có người rút, ứng viên đầu danh sách chờ phải được kiểm tra lại tiên quyết, lịch và phạm vi chính sách trước khi nhận chỗ.
- Một sinh viên đã trượt ở kỳ trước và học lại trong lớp này có lần đăng ký mới. Cần xác định chính sách của khóa người đó trước khi gắn PA-CSDL-1.3, không suy ra từ năm tổ chức lớp.
- Khi phúc khảo TP3, đơn vị xử lý dùng rubric và bản bài thi đã áp dụng cho lần thi cần phúc khảo. Kết quả mới liên kết với quyết định phúc khảo và được tính lại theo đúng phương án, không sửa ngược tỷ trọng.

## 8. Thay đổi phương án sau khi đã phê duyệt

### 8.1. Phân loại theo tác động

| Thay đổi | Ví dụ | Hướng xử lý cần xác định |
|---|---|---|
| Đính chính không đổi ý nghĩa | Sửa lỗi chính tả trong tên thành phần | Ghi nhận đính chính theo quyền hạn; giữ được bản trước và sau |
| Điều chỉnh tổ chức trong phạm vi cho phép | Đổi phòng với năng lực tương đương | Kiểm tra lại nguồn lực, lịch và thông báo; có thể không cần duyệt lại nội dung nếu chính sách cho phép |
| Thay đổi nội dung đánh giá | Đổi tỷ trọng, hình thức thi, ngưỡng đạt hoặc rubric làm thay đổi cách chấm | Tạo phiên bản mới, đánh giá tác động, thẩm định và phê duyệt lại |
| Mở rộng phạm vi | Thêm khóa, chương trình hoặc lớp chưa có trong quyết định | Kiểm tra căn cứ của phạm vi mới; không sửa danh sách áp dụng âm thầm |
| Thu hồi vì không thể triển khai | Không còn nguồn lực tổ chức hình thức thi đã duyệt | Chặn sử dụng mới, xác định lớp và người học bị ảnh hưởng, xin quyết định xử lý |

Việc “chỉ đổi ngày” cũng có thể làm người học trùng lịch, bỏ lỡ hạn đăng ký hoặc không còn khả năng tham dự. Mức tác động phải xét theo kết quả thực tế, không chỉ theo tên trường dữ liệu.

### 8.2. Khi lớp đã nhận đăng ký hoặc đã bắt đầu học

Cần xác định tối thiểu:

1. Có bao nhiêu lớp, lần đăng ký và lần thi đã tham chiếu phiên bản cũ?
2. Người học đã được công bố nội dung gì? Đã nộp bài hoặc nhận điểm thành phần nào?
3. Chính sách có cho phép thay đổi ở mốc này không, ai có quyền cho phép và có yêu cầu tham vấn hoặc chấp thuận nào không?
4. Có giữ bản cũ cho đăng ký hiện tại và dùng bản mới cho đối tượng sau hay không?
5. Nếu chuyển phiên bản, điểm và minh chứng đã có được xử lý thế nào, ai duyệt chuyển và cách thông báo ra sao?

Không tự động áp dụng bản mới cho mọi đăng ký đang học. Không sửa công thức cũ chỉ để kết quả cuối cùng “trông hợp lý”. Nếu phát hiện lỗi thật trong công thức đã công bố, phải đi theo quyết định sửa sai có căn cứ và lưu dấu ảnh hưởng tới kết quả.

Khi thu hồi phương án, không xóa quyết định cũ hoặc chuyển hàng loạt người học sang bản mới thiếu quyết định chuyển tiếp. Có thể cần tạm dừng một hoạt động cụ thể trong lúc chờ giải pháp; phải xác định rõ ai ra quyết định và hoạt động nào bị dừng.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau có thể dùng để kiểm tra quy trình và hệ thống quản lý đào tạo:

| Mã | Dữ kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC01 | Trình phương án có tổng tỷ trọng 95% trong khi chính sách yêu cầu 100% | Không chuyển sang chờ phê duyệt; chỉ rõ thành phần và tổng đang sai |
| AC02 | Tổng tỷ trọng đúng nhưng CLO3 bắt buộc chưa có thành phần đánh giá | Không hoàn tất thẩm định học thuật |
| AC03 | Gắn PA-CSDL-1.3 vào lớp chỉ thuộc K2026 | Từ chối do không khớp phạm vi chương trình/chính sách |
| AC04 | Người duyệt không còn ủy quyền tại thời điểm xác nhận | Không ban hành quyết định, giữ hồ sơ để xử lý đúng tuyến |
| AC05 | Người duyệt xem 1.2 nhưng chủ trì đã trình 1.3 thay thế | Không duyệt 1.3 bằng thao tác trên 1.2; yêu cầu xem lại |
| AC06 | Gửi lặp cùng yêu cầu phê duyệt do mất kết nối | Chỉ có một quyết định cho yêu cầu đó; phản hồi cùng kết quả |
| AC07 | Đã duyệt nội dung nhưng điều kiện phòng máy chưa hoàn tất | Chặn đúng cổng triển khai còn phụ thuộc điều kiện |
| AC08 | QD-PA-017 hợp lệ nhưng chưa công bố theo PD-2027.1 | Chưa được nhận đăng ký |
| AC09 | Hai người đồng thời đăng ký chỗ cuối của lớp 40 người | Tối đa 40 đăng ký được xác nhận; phần còn lại theo quy tắc danh sách chờ |
| AC10 | Chuyển người chờ lên nhưng người đó vừa phát sinh trùng lịch bắt buộc | Không xác nhận đăng ký trước khi xử lý xung đột hợp lệ |
| AC11 | Điểm TP1 = 7,0; TP2 = 8,0; TP3 = 3,5 theo DG-2027.1 | Tổng hiển thị 5,6 nhưng kết quả không đạt do ngưỡng TP3 |
| AC12 | TP3 chưa chốt và chưa có quyết định xử lý thiếu điểm | Chưa kết luận đạt/không đạt bằng cách tự thay thành 0 |
| AC13 | Thi lại TP3 được công nhận 6,0 theo THI-2027.1 | Tổng 6,8; giữ lịch sử lần thi 3,5 và căn cứ thay thế |
| AC14 | Học lại toàn bộ ở kỳ sau | Có lần đăng ký mới; không ghi đè lịch sử lần trước; xác định lại bản áp dụng |
| AC15 | Có quyết định công nhận tín chỉ tiên quyết | Dùng đúng phạm vi để xét tiên quyết; không tự ghi điểm thành phần CSDL |
| AC16 | Phúc khảo diễn ra sau khi có rubric mới | Dùng rubric đã áp dụng cho lần thi cần xét, trừ quyết định sửa sai hợp lệ có phạm vi rõ |

Các trường hợp chưa xác định được do thiếu chính sách phải được ghi thành câu hỏi mở có người xử lý. Không biến giả định của đội dự án thành quy định học vụ chính thức.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra tỷ trọng bằng 100% rồi duyệt | Đồng nhất đúng công thức với đủ bằng chứng học thuật; CLO bắt buộc có thể không được đánh giá | Sai: tổng 100% là đủ. Đúng: đối chiếu từng CLO với thành phần, rubric, minh chứng và năng lực tổ chức trước khi kết luận |
| Gắn PA-CSDL-1.3 cho mọi sinh viên trong HK1-2027 | Lấy kỳ tổ chức thay chương trình của khóa; K2026 bị tính theo tỷ trọng hoặc ngưỡng sai | Kiểm tra CNTT-2027.1/K2027 trong phạm vi QD-PA-017; trường hợp K2026 trả xử lý riêng theo DG-2026.2 |
| Người duyệt xem 1.2 nhưng xác nhận cho 1.3 | Thao tác chỉ ghi mã học phần, không định danh nội dung đã xem; chữ ký bị dùng cho sửa đổi chưa được xét | Gắn yêu cầu duyệt với phiên bản trình và ý kiến bắt buộc; nếu nội dung đổi, yêu cầu xem và thẩm định lại phần bị ảnh hưởng |
| “Đã duyệt” là tự mở đăng ký dù chưa công bố | Gộp cổng quyết định với cổng triển khai; người học nhận lớp trước khi biết cách đánh giá | Lưu quyết định riêng và bằng chứng công bố riêng; PD-2027.1 chưa có bằng chứng công bố thì cổng nhận đăng ký vẫn bị chặn |
| Dùng 0 cho TP3 chưa chấm hoặc mặc định lấy điểm thi cao nhất | Trộn trạng thái với giá trị điểm và bỏ qua chính sách thay thế; kết quả cuối có thể bị công nhận sai | Giữ trạng thái chờ khi chưa chốt; theo THI-2027.1, chỉ thay TP3 bằng lần thi lại được công nhận và giữ lịch sử mọi lần thi |
| Phúc khảo bằng rubric mới vì rõ hơn | Không giữ phiên bản đã áp dụng; tiêu chuẩn đánh giá bị thay đổi hồi tố, ảnh hưởng công bằng | Truy xuất rubric và bài thi của lần thi gốc; chỉ đi tuyến sửa sai riêng khi có quyết định đúng thẩm quyền và phạm vi, không thay rubric tại chỗ |

## Bài thực hành

Dùng EDU-A, QD-PA-017 và toàn bộ chính sách giả định ở mục 7. Sáu bài dưới đây độc lập, đi từ tính kết quả và kiểm tra phạm vi tới xử lý biên, truy vết và thiết kế thay đổi. Không cộng 5 người trong bài 2 vào lớp của bài 3.

1. **Tính kết quả và phân biệt thi lại:** Sinh viên K2027 có TP1 = 8,0; TP2 = 7,0; TP3 = 3,0, sau đó đủ điều kiện và được công nhận TP3 thi lại = 5,0 theo THI-2027.1. Xuất bảng điểm tổng trước/sau, kết luận đạt và các bản ghi phải giữ; nêu có tạo lần đăng ký mới không.
2. **Kiểm tra phạm vi quyết định:** Đơn vị đào tạo muốn thêm 5 người K2026 vào lớp vì còn chỗ. Không có quyết định cho dùng DG-2027.1 đối với K2026. Viết kết luận có/không được dùng QD-PA-017, chỉ rõ đối tượng bị ảnh hưởng, căn cứ cần kiểm tra và tuyến xử lý trước khi nhận đăng ký.
3. **Tranh suất cuối:** Lớp đã công bố phương án, có 39 đăng ký xác nhận. Hai sinh viên K2027 đủ điều kiện đồng thời lấy chỗ cuối. Viết hai tiêu chí Given–When–Then kiểm chứng sức chứa và kết quả yêu cầu còn lại; xác định có phải duyệt lại phương án chỉ vì tranh chỗ hay không.
4. **Danh sách chờ và trùng lịch:** Một người K2027 đang chờ đã được công nhận đủ học phần tiên quyết nhưng vừa nhận một lớp khác có buổi bắt buộc trùng CSDL. Khi lớp có chỗ, lập bảng điều kiện tiên quyết/lịch/phạm vi/chỗ, kết luận có xác nhận ngay không và nêu bằng chứng cần lưu. Không giả định được miễn trùng lịch.
5. **Phúc khảo và truy vết:** Khi phúc khảo lần thi đầu của một sinh viên khác, chủ trì muốn dùng rubric kỳ tới vì rõ hơn; không có quyết định sửa sai hay chuyển tiếp. Vẽ chuỗi truy vết bằng danh sách hoặc sơ đồ từ lần thi tới bản phương án, rubric và quyết định; nêu cách xử lý yêu cầu và nhánh xử lý nếu phát hiện rubric cũ thực sự sai.
6. **Thiết kế thay đổi tổng hợp:** Sau khi PA-CSDL-1.3 đã được duyệt, khảo thí đề xuất đổi TP3 từ thi thực hành cá nhân sang trắc nghiệm trực tuyến tại nhà, vẫn 50%; chưa thẩm định khả năng đánh giá CLO3. Lập bảng tác động gồm nội dung thay đổi, bằng chứng học thuật/tổ chức, người xử lý, cổng chặn và cách xử lý hai mốc “chưa công bố” và “đã nhận đăng ký”. Chỉ rõ những quyết định nào chưa thể kết luận từ dữ kiện đề bài.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Thi lại:** Trước thi lại: 8,0 × 0,20 + 7,0 × 0,30 + 3,0 × 0,50 = 5,2; không đạt vì TP3 < 4,0. Sau thi lại: 1,6 + 2,1 + 2,5 = 6,2; đạt. Đây là lần thi mới trong cùng lần đăng ký, không phải học lại. Giữ điểm hai lần thi, trạng thái công nhận lần thi lại và căn cứ thay TP3 theo THI-2027.1 để tính lại được kết quả.
2. **Thêm K2026:** Chưa được dùng QD-PA-017 cho nhóm này vì phạm vi chỉ gồm CNTT-2027.1/K2027. Phải xác định phương án phù hợp DG-2026.2 hoặc có quyết định chuyển tiếp đúng thẩm quyền, rồi thẩm định, phê duyệt và công bố theo phạm vi mới. Lưu căn cứ chương trình từng người, ý kiến xử lý và quyết định mới; còn chỗ không làm phạm vi quyết định tự mở rộng.
3. **Tranh chỗ cuối:** Tiêu chí A: Given lớp có 39/40 xác nhận và hai yêu cầu đều hợp lệ, When xử lý đồng thời, Then chỉ một yêu cầu được xác nhận và tổng không vượt 40. Tiêu chí B: Given yêu cầu còn lại chưa có chỗ, When ghi kết quả, Then không báo xác nhận; chỉ đưa vào danh sách chờ nếu chính sách cho phép, lưu kết quả từng yêu cầu. Không tự chọn người thắng nếu đề chưa cho quy tắc ưu tiên. Phương án đánh giá không đổi nên tranh chỗ không tự tạo nhu cầu duyệt lại.
4. **Chuyển từ danh sách chờ:** Tiên quyết: đạt nếu quyết định CK-2027.1 đúng học phần và chương trình; lịch: không đạt do buổi bắt buộc trùng; phạm vi: cần xác nhận chương trình K2027 và bản phương án còn hiệu lực; chỗ: vừa có nhưng không thay các điều kiện khác. Chưa xác nhận, vì công nhận tín chỉ chỉ giải quyết tiên quyết. Lưu ảnh chụp dữ kiện hoặc bản ghi kiểm tra lịch, phạm vi, quyết định công nhận và kết quả xử lý chờ; không bịa quy tắc giữ chỗ hay bỏ qua người chờ khi chưa có chính sách.
5. **Phúc khảo:** Chuỗi tối thiểu là lần thi → lần đăng ký/lớp CSDL-271-01 → PA-CSDL-1.3/QD-PA-017 → thành phần TP3/rubric đã áp dụng → bài làm, kết quả và quyết định phúc khảo. Dùng rubric gốc vì bản kỳ tới không có hiệu lực hồi tố. Nếu rubric cũ sai, trình xử lý sửa sai đúng thẩm quyền, xác định toàn bộ người học bị ảnh hưởng và phạm vi tính lại; chưa có quyết định thì không tự dùng rubric mới để chấm lại một người.
6. **Đổi hình thức TP3:** Nội dung đánh giá thay đổi dù tỷ trọng giữ nguyên. Bảng tác động cần có: chủ trì bổ sung bằng chứng đánh giá CLO3 và rubric; bộ môn thẩm định chất lượng học thuật; khảo thí kiểm tra điều kiện thi trực tuyến, minh chứng cá nhân và tổ chức; đơn vị đào tạo kiểm tra phạm vi/chính sách; người có thẩm quyền xem bản trình mới. Trước công bố: chưa sử dụng hình thức mới khi chưa được thẩm định, phê duyệt và công bố. Sau nhận đăng ký: thêm danh sách lần đăng ký/lần thi, thông tin đã công bố, tác động và quyết định chuyển tiếp theo chính sách; không tự áp dụng bản mới cho người đang học. Chưa kết luận được trắc nghiệm tương đương CLO3 hay được phép chuyển mốc này vì đề chưa có bằng chứng và điều khoản cho phép. Giữ bản cũ và lịch sử, chặn sử dụng thay đổi chưa được duyệt thay vì xóa quyết định cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu một cờ “đã duyệt” trên mã học phần chưa đủ để giải trình kết quả của một người học?
2. Bản nháp mới được tạo có làm bản đã duyệt cũ tự hết hiệu lực không? Điều gì quyết định phạm vi còn dùng được?
3. Phê duyệt phương án khung và chấp thuận triển khai cho lớp khác nhau ở bằng chứng nào?
4. Khi tổng tỷ trọng đúng nhưng một CLO bắt buộc không có minh chứng, hồ sơ thiếu điều gì?
5. Vì sao yêu cầu phê duyệt gửi lại do mất kết nối phải trả cùng một quyết định, trong khi yêu cầu duyệt bản nội dung khác không được dùng lại quyết định đó?
6. Điều kiện “bổ sung phòng máy sau” cần thêm dữ liệu gì để trở thành điều kiện duyệt kiểm chứng được?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cờ chỉ phản ánh trạng thái chung, không chỉ phiên bản, khóa/chương trình, lớp và căn cứ. Giải trình cần lần đăng ký/lần thi truy được đúng nội dung, rubric và quyết định đã áp dụng để không tính lại bằng bản hiện tại.
2. Không. Phải xét quyết định thay thế/thu hồi, mốc hiệu lực, phạm vi và điều kiện sử dụng. Bản nháp chưa có quyết định không tự thay bản cũ, nhưng bản cũ cũng không tự kéo dài qua kỳ ngoài phạm vi được duyệt.
3. Khung cần bằng chứng về chuẩn đầu ra, thành phần và quy tắc phù hợp học phần/chương trình. Triển khai cần thêm lớp dùng đúng khung và có nguồn lực thực tế như phòng máy, nhân sự, quy mô; khung đúng không chứng minh một lớp cụ thể tổ chức được.
4. Thiếu tính bao phủ chuẩn đầu ra trong thiết kế đánh giá. Tổng 100% chỉ kiểm tra phân bổ điểm, không chứng minh người học có cơ hội thể hiện từng năng lực bắt buộc; phải bổ sung hoặc sửa thành phần/minh chứng rồi thẩm định.
5. Gửi lại cùng một yêu cầu không tạo một ý chí phê duyệt mới nên không được sinh quyết định trùng. Bản nội dung khác là đối tượng xem xét khác; dùng lại quyết định cũ sẽ gắn chữ ký vào điều người duyệt chưa xem, phải kiểm tra và quyết định theo đúng phiên bản.
6. Cần người chịu trách nhiệm, hạn hoàn tất, bằng chứng xác nhận năng lực và hành động bị chặn khi chưa đạt. Ví dụ chặn triển khai thi thực hành tới khi khảo thí xác nhận số máy và giám sát; điều kiện chỉ hợp lệ nếu chính sách cơ sở cho phép duyệt có điều kiện.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phương án gắn với đúng phiên bản học phần và chương trình áp dụng cho khóa.
- [ ] Các chính sách đều có cơ sở đào tạo, phiên bản, phạm vi và mốc hiệu lực rõ ràng.
- [ ] Mỗi chuẩn đầu ra bắt buộc có minh chứng đánh giá và cách chấm phù hợp.
- [ ] Công thức phân biệt chưa có điểm, điểm 0, miễn hợp lệ và kết quả đang chờ xử lý.
- [ ] Ngưỡng, làm tròn, thi lại, học lại và phúc khảo không phụ thuộc suy đoán của người vận hành.
- [ ] Người duyệt có thẩm quyền, quyết định chỉ đúng phiên bản và không dùng lại chữ ký cho nội dung đã thay đổi.
- [ ] Duyệt nội dung, chấp thuận triển khai, mở đăng ký và chốt thi được phân biệt rõ.
- [ ] Các điều kiện còn mở chặn đúng hành động cần chặn.
- [ ] Lớp, lần đăng ký và lần thi truy xuất được bản phương án thực sự đã áp dụng.
- [ ] Thay đổi sau công bố có phân tích tác động và quyết định chuyển tiếp nếu cần.
- [ ] Công nhận tín chỉ không tự biến thành điểm thành phần; thi lại không tự biến thành học lại.
- [ ] Có bằng chứng quyết định, công bố, thay đổi và xử lý ngoại lệ để giải trình về sau.

**Điểm cần nhớ:** Một phương án chỉ sẵn sàng sử dụng khi nội dung đúng, phạm vi đúng, thẩm quyền đúng và điều kiện triển khai phù hợp. Chất lượng phân tích nằm ở việc giữ được mối liên hệ giữa chương trình của khóa, phiên bản chính sách, lớp học phần và từng kết quả phát sinh, không nằm ở số lượng chữ ký trên biểu mẫu.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu khung để thiết kế tiêu chí thẩm định, không thay thế quy chế học vụ của EDU-A hay của một trường thực tế. Khi áp dụng phải xác minh văn bản của cơ sở, phiên bản hiệu lực và điều khoản chuyển tiếp; các ngưỡng điểm trong ví dụ không được suy ra từ những tài liệu này.

1. **ENQA và các tổ chức đồng tác giả — Standards and Guidelines for Quality Assurance in the European Higher Education Area (ESG), 2015, Phần 1, mục 1.2 và 1.3.** Tra cứu thiết kế/phê duyệt chương trình, đánh giá lấy người học làm trung tâm, tiêu chí công bố trước và quy trình khiếu nại kết quả. Trang chính thức: [ENQA](https://www.enqa.eu/).
2. **European Commission — ECTS Users' Guide, 2015.** Tra cứu các nội dung về thiết kế chương trình, mô tả học phần, chuẩn đầu ra, phương pháp/tiêu chí đánh giá, phân bổ tín chỉ và công nhận kết quả học tập; dùng để đối chiếu phạm vi khi phê duyệt phương án và công nhận tín chỉ. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **Quality Assurance Agency for Higher Education — UK Quality Code for Higher Education, 2024, Principle 11: Teaching, learning and assessment.** Tra cứu nguyên tắc bảo đảm chất lượng dạy, học và đánh giá để đặt câu hỏi thẩm định tính phù hợp, công bằng và sự nhất quán của phương án; không coi đây là quy chế tính điểm của mọi cơ sở. Trang chính thức: [QAA](https://www.qaa.ac.uk/).
