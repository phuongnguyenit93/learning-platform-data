# Điều kiện nhận sinh viên ngoài chương trình chủ quản

> **Trọng tâm bài học:** Tách quyền học theo chương trình áp dụng, quyền được cấp suất của lớp và quyền tính kết quả vào chương trình khi tiếp nhận sinh viên ngoài nhóm chủ quản. **Nguyên tắc cốt lõi:** Mỗi quyết định phải dựa trên đúng cơ sở đào tạo, phiên bản chính sách, khóa và dữ liệu có hiệu lực tại thời điểm xét; đủ điều kiện học thuật không tự tạo suất học hoặc quyền công nhận tín chỉ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong một hồ sơ học liên chương trình.
- Xác định bộ căn cứ áp dụng theo cơ sở, khóa, chương trình và phiên bản chính sách trước khi xét điều kiện tiếp nhận.
- Kiểm chứng tiên quyết, công nhận tương đương, học lại, tải tín chỉ và trùng lịch bằng dữ liệu có hiệu lực.
- Tính suất theo nhóm trước và sau mốc giải phóng, đồng thời kiểm tra tranh suất cuối và xét lại danh sách chờ.
- Thiết kế kết quả tiếp nhận có căn cứ, lý do, trạng thái học phí và phạm vi sử dụng kết quả để nghiệm thu được.

## 1. Bài toán nghiệp vụ và phạm vi

Một lớp học phần thường được mở để đáp ứng kế hoạch học tập của một hoặc một số chương trình đào tạo. Chương trình chủ quản chịu trách nhiệm về nhu cầu mở lớp, nội dung học thuật hoặc nhóm sinh viên được ưu tiên phục vụ theo quy định của cơ sở đào tạo. Khi sinh viên thuộc chương trình khác muốn học lớp đó, hệ thống phải trả lời đồng thời ba câu hỏi:

1. Sinh viên có được phép tiếp cận lớp này và đủ điều kiện học hay không?
2. Tại thời điểm xét, sinh viên có được cấp một suất học trong lớp hay chỉ được vào danh sách chờ?
3. Nếu hoàn thành học phần, kết quả được sử dụng như thế nào trong chương trình đang áp dụng cho sinh viên?

Ba câu trả lời có thể khác nhau. Một sinh viên có thể đủ điều kiện học nhưng chưa có suất. Một sinh viên đã được nhận vào lớp có thể chỉ được ghi nhận kết quả ngoài chương trình, chưa được dùng để hoàn thành một yêu cầu tốt nghiệp. Ngược lại, học phần phù hợp với chương trình không tự tạo quyền lấy suất dành riêng cho nhóm chủ quản.

Trong bài này, **ngoài chương trình chủ quản** là sinh viên có hồ sơ học tập đang được xét theo chương trình khác với chương trình chủ quản của lớp. Sinh viên vẫn thuộc cùng cơ sở đào tạo, trừ khi một thỏa thuận đào tạo liên trường được nêu riêng. Không suy từ việc mở lớp liên chương trình sang quyền nhận người học từ trường khác.

Nội dung tập trung vào phân tích nghiệp vụ giáo dục và đào tạo: xác định căn cứ học vụ, điều kiện tiếp nhận, phân bổ suất, ngoại lệ và tác động đến kết quả học tập. Các kỹ thuật BA nền tảng không được trình bày lại.

> Mọi mã cơ sở, chương trình và quy định trong tình huống dưới đây đều là dữ liệu giả lập phục vụ học tập. Đây không phải quy định áp dụng chung cho các trường. Khi triển khai thực tế, phải thay bằng văn bản của đúng cơ sở đào tạo, đúng thời kỳ hiệu lực và đúng nhóm sinh viên.

## 2. Xác định đúng đối tượng trước khi đặt điều kiện

### 2.1. Những khái niệm không được dùng thay thế nhau

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ giả lập |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo, có mã, số tín chỉ và phiên bản nội dung | `CS220` Cơ sở dữ liệu nâng cao, 3 tín chỉ, đề cương `v2` |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ cụ thể, có lịch, giảng viên, sĩ số và phạm vi tiếp nhận | `CS220-261-01` |
| Kỳ học | Khoảng tổ chức đào tạo và đăng ký, có lịch học vụ được ban hành | `HK1-2026-2027` |
| Chương trình áp dụng | Bộ yêu cầu đào tạo được gán cho một hồ sơ sinh viên theo khóa, ngành, lộ trình và quyết định chuyển đổi nếu có | `HTTT-K2025-v1` |
| Lần đăng ký | Một hồ sơ sinh viên đăng ký học một học phần trong một đợt/kỳ, liên kết với lớp học phần | `REG-LAN-261-01` |
| Lần thi | Một lượt đánh giá hoặc dự thi gắn với lần học/lần đăng ký theo quy định của cơ sở | Thi cuối kỳ lần đầu của `REG-LAN-261-01` |
| Quyết định công nhận | Căn cứ chấp nhận kết quả hoặc tín chỉ cho mục đích xác định | Công nhận `DB101` đáp ứng tiên quyết `CS120` |

Sinh viên học lại `CS220` ở kỳ sau có một lần đăng ký khác. Một lần thi bổ sung, thi lại hoặc kết quả phúc khảo không tự tạo thêm lần đăng ký. Chỉ tiêu tiếp nhận của lớp phải tính theo các hồ sơ chiếm suất, không tính theo số lần thi.

### 2.2. Chương trình chủ quản của lớp không quyết định chương trình của sinh viên

Giả sử lớp do chương trình Công nghệ phần mềm mở, nhưng sinh viên thuộc Hệ thống thông tin đăng ký. Việc học cùng lớp không chuyển sinh viên sang Công nghệ phần mềm. Những yêu cầu sau vẫn cần xét từ hồ sơ của sinh viên:

- Chương trình nào đang áp dụng cho khóa đó, có quyết định chuyển chương trình hoặc học chương trình thứ hai không?
- Học phần xin học nằm ở đâu trong chương trình: bắt buộc, tự chọn theo nhóm, học phần thay thế hay ngoài chương trình?
- Điều kiện tiên quyết, học trước và song hành nào áp dụng cho lộ trình ấy?
- Kết quả nào được dùng cho tiến độ, tích lũy tín chỉ, tính điểm và xét tốt nghiệp?

Nếu một người theo học hai chương trình, yêu cầu đăng ký phải chỉ rõ **hồ sơ/chương trình dùng để xét lần đăng ký này**. Không tùy tiện chọn bộ điều kiện dễ nhất hoặc ghi hai lần đăng ký chỉ để giữ hai suất.

## 3. Bộ căn cứ cần có cho một quyết định tiếp nhận

Một kết luận có thể kiểm chứng cần truy về các căn cứ có hiệu lực, thay vì một cờ `allowOtherPrograms` đứng riêng lẻ.

| Nhóm căn cứ | Thông tin cần xác định | Sai sót nếu bỏ qua |
|---|---|---|
| Cơ sở đào tạo | Đơn vị ban hành quy định và thẩm quyền phê duyệt | Áp quy định của trường khác hoặc phân hiệu khác |
| Quy chế đăng ký học | Mã phiên bản, thời gian hiệu lực, nhóm khóa và kỳ áp dụng | Dùng quy chế hiện tại để giải thích một quyết định cũ |
| Chương trình áp dụng | Mã, phiên bản, khóa, quyết định chuyển đổi | Xét điều kiện theo chương trình tuyển sinh mới nhất thay cho khóa của sinh viên |
| Đề cương học phần/lớp | Mã học phần, phiên bản đề cương, yêu cầu học thuật và hình thức học | Cho rằng cùng tên học phần là cùng nội dung |
| Quy tắc mở lớp | Chương trình chủ quản, nhóm được nhận, sĩ số, suất bảo lưu, lịch mở đăng ký | Nhận sinh viên ngoài nhóm sớm hơn đợt cho phép |
| Kết quả và công nhận | Điểm có hiệu lực, tín chỉ được công nhận, phạm vi sử dụng, quyết định liên quan | Dùng hồ sơ đang chờ phúc khảo như điểm đã thay đổi |
| Hồ sơ học vụ | Trạng thái đang học, giới hạn tín chỉ, quyền đăng ký, nghĩa vụ tài chính theo chính sách | Cho đăng ký khi đang có chặn học vụ còn hiệu lực |
| Lịch và tài nguyên | Các buổi học, nhóm thực hành, lịch đánh giá đã công bố | Chỉ kiểm tra giờ lý thuyết mà bỏ qua thực hành bắt buộc |

Một chính sách có thể có nhiều chiều áp dụng: kỳ học, khóa tuyển sinh, loại hình đào tạo, cơ sở học, chương trình, đối tượng sinh viên. Phải xác định cách ưu tiên giữa các văn bản khi có điều khoản chồng lấn. Nếu không giải được xung đột bằng quy tắc đã ban hành, kết quả nên là **cần xử lý học vụ**, không tự chọn văn bản thuận lợi hơn.

Cần phân biệt thời điểm văn bản bắt đầu có hiệu lực với thời điểm dữ liệu được nhập vào hệ thống. Một quyết định công nhận ký trước hạn nhưng nhập sau hạn có thể cần xử lý hồi tố; quyền hồi tố và tác động đến các hồ sơ khác phải được chính sách cho phép.

## 4. Tách các lớp điều kiện tiếp nhận

### 4.1. Lớp có mở cho đúng nhóm sinh viên không?

Quy tắc tiếp nhận có thể giới hạn theo danh sách chương trình, khóa, cơ sở học, loại hình đào tạo hoặc thỏa thuận liên thông. Các câu hỏi cụ thể gồm:

- Lớp chỉ dành cho chương trình chủ quản hay được chia sẻ?
- Tiếp nhận chương trình khác từ thời điểm nào? Có đợt ưu tiên riêng không?
- Danh sách chương trình được nhận là đóng hay mọi chương trình đều được nộp yêu cầu?
- Được đăng ký trực tiếp hay phải có phê duyệt trước?
- Có nhóm chỉ được học dự thính, không được đánh giá và tích lũy tín chỉ không?

Quyền nhìn thấy lớp trên cổng đăng ký không đồng nghĩa với quyền được nhận. Nếu hệ thống hiển thị lớp để sinh viên chuẩn bị kế hoạch, giao diện cần nói rõ thời điểm mở và lý do hiện tại chưa được đăng ký.

### 4.2. Sinh viên có đủ điều kiện học thuật không?

Các điều kiện cần xét theo đúng phạm vi được cơ sở ban hành, có thể bao gồm:

- **Tiên quyết:** học phần hoặc nhóm học phần phải đạt trước một mốc quy định.
- **Học trước:** đã học học phần nền tảng theo định nghĩa của cơ sở, không mặc nhiên đồng nghĩa với đã đạt.
- **Song hành:** phải đang đăng ký hoặc đã hoàn thành học phần liên quan, nếu quy chế cho phép.
- **Tương đương:** có kết quả hoặc quyết định thay thế được chấp nhận cho đúng mục đích xét.
- **Ngưỡng chuyên môn khác:** trình độ ngoại ngữ, tín chỉ tích lũy, hoàn thành thực hành hoặc điều kiện an toàn phòng thí nghiệm.

Không dùng một nhãn “tương đương” cho mọi mục đích. Một quyết định cho phép dùng `DB101` để đáp ứng tiên quyết `CS120` chưa chắc cho phép dùng `DB101` thay một học phần bắt buộc khi xét tốt nghiệp. Quyết định cần ghi rõ phạm vi, số tín chỉ được công nhận, phiên bản chương trình và thời gian áp dụng.

Nếu chương trình của sinh viên và đề cương lớp có các điều kiện bổ sung khác nhau, phải dùng quy tắc kết hợp đã được phê duyệt. Không mặc định lấy giao, lấy hợp hoặc chỉ dùng quy tắc của chương trình chủ quản. Trong tình huống mô phỏng của bài, chính sách sẽ nêu rõ cách kết hợp.

### 4.3. Sinh viên có được phép tạo lần đăng ký này không?

Ngoài học thuật, cần xác định:

- Hồ sơ sinh viên có trạng thái được đăng ký trong kỳ không?
- Đã có lần đăng ký đang có hiệu lực cho cùng học phần hoặc nhóm học phần tương đương chưa?
- Là học lần đầu, học lại sau không đạt, hay học cải thiện khi đã đạt?
- Sau khi thêm lớp, tổng khối lượng được tính theo chính sách có vượt ngưỡng không?
- Có chặn đăng ký do học vụ hoặc nghĩa vụ tài chính còn hiệu lực không?
- Nếu yêu cầu phê duyệt, quyết định có đúng lớp, đúng kỳ và còn hiệu lực không?

Học lại và học cải thiện có thể có điều kiện, hạn mức, cách tính điểm khác nhau. Không tạo quy tắc chung kiểu “đã từng học thì cấm” hoặc “còn chỗ thì cho học lại”. Một lần thi chưa đạt cũng chưa đủ để kết luận toàn bộ học phần không đạt nếu điểm tổng kết chưa chốt.

### 4.4. Lịch học và lịch đánh giá có tương thích không?

Việc xét trùng lịch cần bao phủ các thành phần mà sinh viên buộc phải tham gia:

- Lý thuyết, thực hành, thí nghiệm, thảo luận và nhóm thành phần được gán.
- Tuần thực học, ngày học bù, thời gian bắt đầu/kết thúc và địa điểm.
- Lịch thi hoặc đánh giá bắt buộc đã công bố, nếu quy định yêu cầu kiểm tra tại bước đăng ký.
- Khoảng di chuyển giữa cơ sở nếu được quy định thành điều kiện.

Hai lớp cùng thứ và giờ chưa chắc trùng nếu học ở hai tập tuần không giao nhau. Hai lớp không trùng giờ lý thuyết vẫn có thể trùng buổi thực hành. Khả năng xem bản ghi không tự tạo ngoại lệ vắng học.

Nếu lịch thi chưa được công bố, kết quả phải phản ánh **chưa kiểm tra được lịch thi**, đồng thời xác định cơ chế kiểm tra lại khi lịch được ban hành. Không hiển thị “không trùng lịch” theo nghĩa bao phủ dữ liệu chưa tồn tại.

### 4.5. Còn suất phù hợp với nhóm của sinh viên không?

Số ghế vật lý còn lại chưa đủ để quyết định. Một phần sức chứa có thể đang dành riêng cho nhóm chủ quản hoặc một nhóm liên kết. Hệ thống phải phân biệt:

- Sức chứa được phê duyệt của lớp và từng thành phần thực hành.
- Số sinh viên đã được xác nhận vào lớp.
- Số suất đang được giữ bằng lời mời/giữ chỗ có thời hạn, nếu có cơ chế này.
- Suất bảo lưu cho nhóm ưu tiên và điều kiện giải phóng.
- Giới hạn riêng đối với nhóm ngoài chương trình, nếu chính sách có quy định.

Không được bán hoặc cấp cùng một suất cho nhiều người do hai yêu cầu cùng nhìn thấy số ghế còn lại bằng 1. Việc kiểm tra và cấp suất phải tạo ra một kết quả duy nhất có thể kiểm chứng, kể cả khi người dùng gửi lại yêu cầu vì mất kết nối.

### 4.6. Kết quả học tập sẽ được dùng vào đâu?

Trước khi sinh viên xác nhận, nên thể hiện rõ một trong các kết luận:

- Học phần được tính vào một yêu cầu xác định của chương trình áp dụng.
- Chỉ được tính sau khi có quyết định thay thế/công nhận.
- Được học và ghi nhận kết quả, nhưng ngoài chương trình hiện tại.
- Chỉ dự thính theo một chế độ riêng, không tạo quyền tích lũy tín chỉ.

Trong từng trường hợp cần nói rõ căn cứ và phần chưa được quyết định. Không hứa rằng học xong sẽ chắc chắn được công nhận. Quyền học, nghĩa vụ học phí, quyền dự thi và việc tích lũy vào chương trình là các kết luận liên quan nhưng không đồng nhất.

## 5. Luồng quyết định tiếp nhận

```mermaid
flowchart TD
    A["Yêu cầu đăng ký theo hồ sơ chương trình đã chọn"] --> B["Xác định quy chế, chương trình áp dụng và quy tắc lớp"]
    B --> C{"Đủ căn cứ và được phép nộp yêu cầu?"}
    C -- Không --> D["Từ chối hoặc chuyển xử lý học vụ, có lý do"]
    C -- Có --> E["Kiểm tra học thuật, lần đăng ký, tải học và lịch"]
    E --> F{"Đủ điều kiện?"}
    F -- Không --> D
    F -- Có --> G{"Cấp được suất đúng nhóm?"}
    G -- Có --> H["Xác nhận lần đăng ký và ghi nhận căn cứ"]
    G -- Không --> I{"Cho phép danh sách chờ?"}
    I -- Không --> J["Đủ điều kiện nhưng chưa có suất"]
    I -- Có --> K["Vào danh sách chờ, chưa phải được học"]
    K --> L["Khi có suất: xét lại điều kiện và thứ tự"]
    L --> G
```

Sơ đồ thể hiện thứ tự phân tích, không yêu cầu mọi hệ thống phải xử lý bằng đúng một màn hình hay một giao dịch kỹ thuật. Nếu có giữ chỗ hoặc yêu cầu phê duyệt, cần bổ sung trạng thái và xác định trạng thái nào thực sự chiếm suất.

### 5.1. Kết quả nên tách thành nhiều chiều

| Chiều kết quả | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Điều kiện | Đạt / không đạt / thiếu căn cứ / chờ phê duyệt | Có quyền tiến đến bước cấp suất hay không |
| Phân bổ suất | Đã cấp / chưa cấp / đang giữ có hạn | Có chiếm sức chứa hay không |
| Đăng ký | Nháp / chờ / xác nhận / hủy / rút | Trạng thái của lần đăng ký |
| Công nhận vào chương trình | Đã xác định / cần quyết định / ngoài chương trình | Cách dự kiến sử dụng kết quả |

Không nên nén tất cả thành “đăng ký thành công”. Ví dụ thông báo rõ hơn là: “Đủ điều kiện học, đang ở danh sách chờ nhóm chia sẻ; chưa được cấp suất và chưa phát sinh khoản thu đăng ký theo chính sách kỳ này.”

### 5.2. Bằng chứng của quyết định

Mỗi kết luận quan trọng cần lưu được:

- Sinh viên, hồ sơ chương trình, lớp, kỳ, mã lần đăng ký hoặc yêu cầu.
- Bộ phiên bản chính sách và chương trình đã dùng.
- Kết quả kiểm tra từng điều kiện, mã lý do và dữ liệu học vụ có hiệu lực.
- Quyết định tương đương, công nhận, phê duyệt hoặc ngoại lệ liên quan.
- Nhóm suất được sử dụng, thời điểm cấp, thời hạn giữ nếu có.
- Người hoặc cơ chế đưa ra quyết định; lịch sử thay đổi và thông báo.

Lưu căn cứ không có nghĩa sao chép mọi dữ liệu cá nhân vào màn hình. Chỉ người có thẩm quyền mới được xem chi tiết tài chính, kết quả học tập hoặc lý do học vụ nhạy cảm. Sinh viên cần thấy lý do của chính mình và cách xử lý, không thấy điểm hay lý do bị chặn của người đang đứng trước trong danh sách chờ.

## 6. Sản phẩm mẫu: tiếp nhận vào lớp chia sẻ có suất bảo lưu

### 6.1. Dữ kiện và chính sách giả lập

**Cơ sở đào tạo:** Học viện Đông An, mã `DA`.

**Chính sách:** `DA-DKHP-2026.2`, áp dụng cho đợt đăng ký `HK1-2026-2027` trong tình huống này. Các mốc thời gian đều dùng giờ địa phương của cơ sở, UTC+07:00.

**Lớp:** `CS220-261-01`, học phần `CS220` Cơ sở dữ liệu nâng cao, đề cương `v2`, 3 tín chỉ. Chương trình chủ quản là `CNPM-K2025-v2`.

Các quy tắc sau là toàn bộ giả định cần dùng trong bài tập:

1. Lớp nhận sinh viên chủ quản và sinh viên `HTTT-K2025-v1`. Chương trình khác chưa thuộc phạm vi tiếp nhận.
2. Đợt ngoài chương trình bắt đầu lúc 09:00 ngày 10/08/2026. Không được vào danh sách chờ trước thời điểm này.
3. Sức chứa lớp là 40. Đến trước 09:00 ngày 12/08/2026, luôn dành tối đa 30 suất cho nhóm chủ quản; sinh viên nhóm chia sẻ dùng tối đa 10 suất. Phần chưa dùng trong 30 suất chủ quản chưa được cấp cho nhóm chia sẻ.
4. Từ 09:00 ngày 12/08/2026, các suất chưa sử dụng được đưa vào quỹ chung. Sau mốc này không thu hồi suất đã cấp hợp lệ cho nhóm chia sẻ để nhận thêm sinh viên chủ quản.
5. Chính sách kết hợp điều kiện của chương trình áp dụng và đề cương lớp theo nguyên tắc phải đạt cả hai. Với hai chương trình nêu trên, điều kiện cho `CS220-v2` là đạt `CS120` với điểm đã chốt từ 5,0/10 hoặc có quyết định công nhận được phê duyệt cho mục đích tiên quyết.
6. `CS220-v2` thuộc nhóm tự chọn chuyên ngành trong `HTTT-K2025-v1`. Hoàn thành học phần chỉ được tính vào nhóm này trong giới hạn tín chỉ của nhóm; không tự thay một học phần bắt buộc khác.
7. Tổng tín chỉ của các lần đăng ký đã xác nhận sau khi thêm lớp không được vượt 20. Danh sách chờ không tính vào tổng này. Không được đăng ký hai lớp của cùng `CS220` trong một kỳ. Học lại sau kết quả không đạt đã chốt được phép; học cải thiện sau khi đã đạt cần quyết định riêng.
8. Phải không trùng buổi học bắt buộc hoặc lịch thi đã công bố. Buổi học tính trùng khi cùng ngày, có giao nhau về thời gian và tuần học. Lớp chỉ có một nhóm thực hành bắt buộc; nhóm này đủ sức chứa cho cả 40 người.
9. Lớp học lý thuyết thứ Ba 08:00–10:00, tuần 1–15; thực hành thứ Năm 13:00–15:00, tuần 3–12. Lịch thi cuối kỳ đã công bố là 08:00–10:00 ngày 15/12/2026.
10. Chỉ hồ sơ đang học, không có chặn đăng ký học vụ hoặc tài chính còn hiệu lực mới được tiếp nhận. Không có ngoại lệ tự động.
11. Danh sách chờ có các nhóm ứng với suất mà sinh viên có quyền sử dụng. Trong cùng nhóm, xếp theo thời điểm nhận yêu cầu hợp lệ, sau đó theo mã yêu cầu để phá hòa. Khi chuyển sang quỹ chung, các yêu cầu đang chờ được gộp theo cùng thứ tự này. Được xét lại trước mỗi lần cấp suất; không đủ điều kiện thì tạm bỏ qua, ghi lý do và giữ lịch sử.
12. Tình huống dùng cơ chế tự động xác nhận từ danh sách chờ nếu sinh viên đã chấp thuận cơ chế này. Không giữ chỗ và không phát lời mời có hạn. Chỉ lần đăng ký được xác nhận mới phát sinh khoản phải thu theo biểu phí của sinh viên trong kỳ; danh sách chờ không phát sinh khoản thu.

Quy tắc 3 dùng **hạn mức theo nhóm**, không phải “tối đa 30 người chủ quản trong mọi thời điểm”. Sau khi chuyển quỹ chung, nhóm chủ quản có thể vượt 30 nếu còn suất và được xét theo quy tắc lúc đó.

### 6.2. Hồ sơ sinh viên cần xét

Tại 09:05 ngày 10/08/2026, lớp có 28 sinh viên chủ quản và 9 sinh viên nhóm chia sẻ đã được xác nhận. Không có suất giữ chỗ. Từng dòng sau là một hồ sơ độc lập để kiểm tra điều kiện; các ca chưa được coi là đã đăng ký trừ khi phần xử lý ghi rõ.

| Sinh viên | Chương trình áp dụng | Dữ kiện học vụ liên quan |
|---|---|---|
| Lan | `HTTT-K2025-v1` | `DB101` đã đạt; quyết định `CN-017` đã phê duyệt cho phép dùng làm tiên quyết `CS120` ở chương trình này; đã đăng ký 16 tín chỉ; không trùng lịch; không có chặn |
| Minh | `HTTT-K2025-v1` | Đã chốt `CS120` là 4,8; hồ sơ phúc khảo đang xử lý; đã đăng ký 15 tín chỉ; không trùng lịch; không có chặn |
| Hương | `HTTT-K2025-v1` | Đạt `CS120` với 7,0; đã đăng ký 15 tín chỉ; có lớp khác thực hành thứ Năm 14:00–16:00, tuần 5–10; không có chặn |
| Quân | `HTTT-K2024-v3` | Đạt `CS120` với 8,0; đã đăng ký 12 tín chỉ; không trùng lịch; không có chặn |
| Nam | `HTTT-K2025-v1` | Đạt `CS120` với 6,5; lần đăng ký `CS220` kỳ trước đã chốt không đạt; hiện đăng ký 18 tín chỉ; không trùng lịch; không có chặn |

Với Lan, quyết định `CN-017` chỉ chứng minh điều kiện tiên quyết. Quyền tính `CS220` vào tự chọn đến từ chính `HTTT-K2025-v1`, không phải từ quyết định công nhận `DB101`.

### 6.3. Tự đối chiếu kết quả điều kiện

| Sinh viên | Kết luận trước khi cấp suất | Lý do |
|---|---|---|
| Lan | Đạt điều kiện | Thuộc nhóm được nhận; có căn cứ tiên quyết; 16 + 3 = 19, không quá 20; không trùng lịch hoặc bị chặn |
| Minh | Chưa đạt tiên quyết | Điểm có hiệu lực vẫn là 4,8; yêu cầu phúc khảo chưa làm thay đổi điểm đã chốt |
| Hương | Không đạt điều kiện lịch | Hai buổi thực hành giao nhau 14:00–15:00 trong các tuần 5–10 |
| Quân | Ngoài phạm vi tiếp nhận | Chính sách chỉ mở cho `HTTT-K2025-v1`; cùng ngành nhưng khác khóa/phiên bản không đủ căn cứ |
| Nam | Không đạt giới hạn tín chỉ | Học lại được phép về loại đăng ký, nhưng 18 + 3 = 21, vượt 20 |

Với Nam, nếu rút hợp lệ một học phần 2 tín chỉ và không có thay đổi nào khác thì tải mới là 16 + 3 = 19, có thể xét lại. Việc này vẫn chưa bảo đảm còn suất tại thời điểm xét lại.

Nếu phúc khảo của Minh được phê duyệt nâng điểm `CS120` lên 5,2 sau đó, hệ thống dùng điểm có hiệu lực mới khi nhận yêu cầu hoặc xét lại theo chính sách. Không tự ghi Minh đã đủ điều kiện từ 09:05, không chiếm lại suất đã cấp hợp lệ và không tự đổi thứ tự chờ theo ý muốn.

### 6.4. Phân tích số suất đúng theo nhóm

Trước mốc chuyển quỹ chung:

```text
Đã xác nhận chủ quản   = 28
Đã xác nhận chia sẻ    = 9
Tổng đã xác nhận      = 37
Ghế vật lý còn lại    = 40 - 37 = 3
Suất chủ quản còn     = 30 - 28 = 2
Suất chia sẻ còn      = 10 - 9  = 1
```

Lan đủ điều kiện nhưng chỉ có thể cạnh tranh **1 suất chia sẻ**, không phải cả 3 ghế vật lý còn lại. Nếu Lan được xác nhận thì lớp có 38 người, gồm 28 chủ quản và 10 chia sẻ. Hai ghế còn lại vẫn được bảo lưu đến mốc giải phóng.

Trong nhánh không có thay đổi nào khác, đến 09:00 ngày 12/08/2026, hai ghế chưa dùng chuyển vào quỹ chung. Khi đó phải dùng dữ liệu mới nhất để cấp; không giữ con số 2 nếu trong thời gian chờ đã có thêm sinh viên chủ quản đăng ký hoặc có người rút.

### 6.5. Hồ sơ kết quả đầu-cuối và tiêu chí chấp nhận

Xét nhánh Lan nộp yêu cầu `REQ-LAN-001` lúc 09:05 ngày 10/08/2026. Dùng nguyên đầu vào ở mục 6.1–6.2; bổ sung rằng Lan đang học, đăng ký `CS220` lần đầu, không có yêu cầu hợp lệ đang chờ trước Lan, không có lần đăng ký `CS220` đang hiệu lực của Lan và không có thay đổi dữ liệu trong lần xử lý này. Các dòng Minh, Hương, Quân, Nam chỉ là ca kiểm tra độc lập, không làm tăng sĩ số. Hồ sơ sau là sản phẩm bàn giao nghiệp vụ, không phải mẫu dữ liệu cá nhân để công khai.

| Trường kết quả | Giá trị hoàn chỉnh cho yêu cầu của Lan |
|---|---|
| Định danh | Cơ sở `DA`; kỳ `HK1-2026-2027`; yêu cầu `REQ-LAN-001`; lần đăng ký `REG-LAN-261-01` |
| Đối tượng xét | Lan; hồ sơ `HTTT-K2025-v1`; lớp `CS220-261-01`; học phần `CS220`, đề cương `v2` |
| Căn cứ hiệu lực | Chính sách `DA-DKHP-2026.2`; xét tại 09:05 ngày 10/08/2026, UTC+07:00 |
| Phạm vi tiếp nhận | Đạt: `HTTT-K2025-v1` thuộc nhóm chia sẻ được nhận, đã qua mốc mở 09:00 cùng ngày |
| Tiên quyết | Đạt: quyết định `CN-017` đã phê duyệt, đáp ứng `CS120` cho đúng hồ sơ và mục đích tiên quyết |
| Tải, lịch và trạng thái | Đạt: 16 + 3 = 19 ≤ 20; đang học, học lần đầu; không trùng lịch bắt buộc/lịch thi đã công bố; không có chặn; chưa có đăng ký trùng |
| Quyền cấp suất | Có 1 suất chia sẻ: 10 − 9 = 1; Lan là yêu cầu hợp lệ được xét đầu tiên trong nhánh |
| Kết quả đăng ký | `XAC_NHAN`; cấp 1 suất nhóm chia sẻ cho `REG-LAN-261-01`; không tạo lần thi tại bước đăng ký |
| Sĩ số sau quyết định | Chủ quản 28; chia sẻ 10; tổng 38/40; 2 suất chủ quản chưa giải phóng |
| Nghĩa vụ tài chính | Phát sinh đúng 1 khoản phải thu liên kết lần đăng ký theo biểu phí của Lan trong kỳ; chưa đủ dữ liệu để ghi số tiền hoặc kết luận đã thanh toán |
| Dự kiến dùng kết quả | Tự chọn chuyên ngành của `HTTT-K2025-v1`, trong giới hạn nhóm sau khi có kết quả đạt đã chốt; chưa phải tín chỉ đã tích lũy |
| Bằng chứng và thông báo | Lưu từng điều kiện, phiên bản và mã suất; thông báo cho Lan đã xác nhận, tải mới 19, dự kiến nhóm tự chọn và khoản thu cần tra cứu |

**Bộ tiêu chí chấp nhận cho nhánh này:**

| Mã | Given – dữ kiện | When – hành động | Then – kết quả phải quan sát |
|---|---|---|---|
| AC-01 | Đầu vào Lan hợp lệ như trên, còn 1 suất chia sẻ | Xử lý `REQ-LAN-001` lần đầu | Chỉ tạo `REG-LAN-261-01`, tổng 38; 1 khoản phải thu; lưu căn cứ `CN-017` và chính sách |
| AC-02 | `REQ-LAN-001` đã xác nhận nhưng Lan mất phản hồi | Gửi lại cùng mã yêu cầu | Trả lại cùng lần đăng ký và kết quả đã lưu, sĩ số vẫn 38, không tạo thêm khoản thu |
| AC-03 | Trong nhánh riêng, Quân dùng `HTTT-K2024-v3`, chưa có phê duyệt mở rộng phạm vi | Quân xin học cùng lớp còn ghế | Không cấp suất; nêu ngoài phạm vi tiếp nhận và hướng xử lý học vụ, không tự đổi hồ sơ chương trình |
| AC-04 | Lan đã vào lớp nhưng chưa có điểm tổng kết | Yêu cầu xem tiến độ chương trình | Hiển thị đang học, chưa cộng 3 tín chỉ đạt; không dùng `CN-017` để thay học phần bắt buộc khác |

Ba lựa chọn thiết kế quan trọng:

1. **Gắn quyết định với hồ sơ chương trình và phiên bản:** cùng tên ngành không chứng minh cùng điều kiện. Nhờ vậy có thể giải thích vì sao Lan được xét còn Quân cần phê duyệt khác.
2. **Tách điều kiện khỏi suất và trạng thái đăng ký:** hồ sơ hợp lệ chỉ đi tới bước cấp suất; bản ghi suất và lần đăng ký được đối chiếu cùng nhau để không tăng sĩ số khi gửi lại.
3. **Tách dự kiến công nhận khỏi tín chỉ đã đạt và khoản thu:** nhận vào lớp chưa phải hoàn thành học phần, còn học phí phải theo biểu phí của Lan. Không tạo điểm, lần thi hay số tiền giả để làm hồ sơ trông đầy đủ.

Ngoại lệ AC-03 không có nghĩa Quân bị cấm vĩnh viễn. Nếu sau này có quyết định mở rộng phạm vi đúng lớp và kỳ, đó là căn cứ để xét lại; vẫn phải kiểm tra tiên quyết, tải, lịch, chặn đăng ký và suất tại thời điểm xét mới. Phê duyệt này không tự cấp suất bảo lưu cho Quân.

## 7. Tranh suất cuối và danh sách chờ

### 7.1. Hai yêu cầu không được cùng thắng

Xét riêng thời điểm còn đúng 1 suất chia sẻ ở mục 6.4. Giả sử Lan và Tú đều đủ điều kiện, đều chấp thuận tự động nhận suất từ danh sách chờ và gửi yêu cầu gần như đồng thời.

- Nếu yêu cầu của Lan là yêu cầu đầu tiên được hệ thống xác nhận cấp suất, Lan có một lần đăng ký ở trạng thái xác nhận.
- Yêu cầu của Tú không được xác nhận dựa trên số ghế cũ; nó phải nhận kết quả vào danh sách chờ hoặc hết suất theo lựa chọn và chính sách.
- Khi Lan gửi lại cùng yêu cầu vì không nhận được phản hồi, hệ thống trả về kết quả cũ, không cấp thêm suất và không tạo thêm khoản thu.

Quy tắc phân định thứ tự phải được công bố và lưu được bằng chứng. “Ai bấm nút trước” không đủ làm căn cứ nếu chỉ dựa vào đồng hồ trên thiết bị của sinh viên. Trong chính sách giả lập, thời điểm nhận yêu cầu hợp lệ và mã yêu cầu là căn cứ có thẩm quyền.

Các bất biến cần bảo toàn:

```text
Tổng suất đã cấp không vượt sức chứa được phê duyệt.
Trước mốc giải phóng: số đã cấp nhóm chia sẻ không vượt 10.
Một hồ sơ không có hai lần đăng ký CS220 cùng có hiệu lực trong kỳ.
Một yêu cầu gửi lại không tạo thêm lần đăng ký hoặc khoản phải thu.
```

Nếu hệ thống thực tế có giữ chỗ, bất biến về sức chứa phải tính cả phần giữ chỗ còn hiệu lực. Không áp công thức của tình huống không giữ chỗ sang mô hình có giữ chỗ.

### 7.2. Có tên trong danh sách chờ chưa phải được học

Một mục chờ cần biết: sinh viên chờ lớp nào, thuộc nhóm suất nào, thời điểm hợp lệ, trạng thái chấp thuận tự động nhận suất, lần xét gần nhất và lý do chưa được nhận. Nếu có người rút, suất được giải phóng theo đúng quy định; hành động rút không tự chuyển suất cho người quen của sinh viên đó.

Khi đến lượt Tú, hệ thống phải xét lại ít nhất các yếu tố có thể đã thay đổi:

- Hồ sơ chương trình và phạm vi nhóm tiếp nhận còn phù hợp không?
- Tiên quyết hoặc quyết định công nhận còn hiệu lực không?
- Tú đã đăng ký lớp khác, vượt tải hoặc bị trùng lịch mới chưa?
- Có phát sinh chặn học vụ/tài chính hoặc phê duyệt hết hiệu lực không?
- Thời hạn đăng ký và quy tắc suất hiện tại có còn cho phép tiếp nhận không?

Ví dụ, Tú đã vào danh sách chờ lúc đang đăng ký 16 tín chỉ, rồi xác nhận thêm một lớp 3 tín chỉ. Khi có suất `CS220`, tải dự kiến là 16 + 3 + 3 = 22. Theo chính sách giả lập, Tú không được tự động chuyển vào lớp dù đang đứng đầu; cần ghi nhận lý do vượt tải và xét người tiếp theo đủ điều kiện.

Khi một mục chờ tạm không đủ điều kiện trở lại hợp lệ, cơ chế giữ hay đặt lại thứ tự phải có căn cứ. Chính sách giả lập giữ lịch sử nhưng chưa cho quyền tự động lùi một đăng ký đã xác nhận của người khác. Nếu muốn thêm quy tắc ưu tiên hồi phục, cơ sở phải ban hành rõ trước khi áp dụng.

### 7.3. Chuyển quỹ suất phải xử lý cùng lúc với yêu cầu mới

Tại mốc chuyển quỹ chung, có thể đồng thời xảy ra việc giải phóng suất, sinh viên rút lớp và yêu cầu mới đến. Cần xác định điểm hiệu lực và thứ tự xử lý thống nhất để tránh:

- Yêu cầu mới vượt người đang chờ dù chính sách yêu cầu theo thứ tự.
- Một suất được giải phóng hai lần.
- Nhóm chia sẻ sử dụng suất bảo lưu trước mốc hoặc tiếp tục bị chặn sau mốc.
- Danh sách chờ hiển thị thứ tự không phản ánh quỹ suất sinh viên thực sự được dùng.

Theo tình huống, khi chuyển quỹ chung, các mục chờ hợp lệ được gộp theo thời điểm nhận yêu cầu và mã phá hòa. Không đặt lại thời điểm của toàn bộ nhóm chia sẻ về mốc chuyển quỹ.

## 8. Ngoại lệ, thay đổi và tác động sau khi đã nhận

### 8.1. Phê duyệt phải giải quyết đúng điều kiện bị vướng

Một quyết định cho Quân học lớp này cần ghi rõ việc mở rộng phạm vi nhận cho `HTTT-K2024-v3`, lớp và kỳ tương ứng, người có thẩm quyền, hiệu lực và các điều kiện vẫn phải kiểm tra. Quyết định đó không tự miễn tiên quyết, lịch học hoặc tạo thêm sức chứa.

Tương tự, miễn tiên quyết cho Minh không phải là cho vượt sĩ số. Tăng sức chứa cần phê duyệt riêng về tài nguyên giảng dạy, phòng học và nhóm thực hành. Nhân viên không nên sửa điểm hoặc đổi mã chương trình của sinh viên để lách một điều kiện đăng ký.

### 8.2. Đổi lịch, đổi lớp và hủy lớp

Khi lịch lớp thay đổi sau khi đã nhận sinh viên ngoài chương trình, cần kiểm tra lại các hồ sơ bị ảnh hưởng, kể cả sinh viên chủ quản. Cơ sở phải có quy tắc về thông báo, thời hạn lựa chọn, chuyển lớp và học phí nếu thay đổi làm sinh viên không thể tiếp tục.

Đổi từ lớp A sang lớp B cần xác định có giữ cùng lần đăng ký học phần hay phát sinh hồ sơ mới theo mô hình của cơ sở. Dù dùng mô hình nào, phải tránh tình trạng sinh viên mất suất cũ trong khi suất mới chưa được xác nhận, hoặc chiếm hai suất vô thời hạn. Hủy lớp cũng cần xử lý cả người đã xác nhận, người chờ, lịch, quyền dự thi và khoản thu theo đúng chính sách.

### 8.3. Điểm, phúc khảo và học lại

- Kết quả tiên quyết đang phúc khảo chỉ đổi hiệu lực khi có kết luận theo quy trình của cơ sở.
- Kết quả `CS220` sau phúc khảo phải gắn với đúng lần đánh giá/lần thi và lần đăng ký, không nhập như một lần học mới.
- Khi học lại, chính sách của cơ sở quyết định cách dùng điểm cũ, điểm mới và tín chỉ; không tự cộng hai lần 3 tín chỉ của cùng yêu cầu chương trình.
- Nếu quyết định công nhận tiên quyết bị thu hồi sau khi đã vào lớp, cần quy trình xử lý có thẩm quyền. Không tự xóa lịch sử đăng ký hoặc thu hồi điểm bằng một lần đồng bộ dữ liệu.

Các tình huống này làm rõ vì sao hồ sơ tiếp nhận phải lưu căn cứ đã dùng tại thời điểm quyết định, đồng thời có cơ chế phát hiện thay đổi cần xét lại.

### 8.4. Học phí và công nhận tín chỉ

Trong tình huống giả lập, mức thu được xác định theo hồ sơ và biểu phí của sinh viên trong kỳ, không mặc nhiên lấy mức của chương trình chủ quản lớp. Lần đăng ký được xác nhận mới tạo khoản phải thu; điều chỉnh/hủy/hoàn thu cần căn cứ riêng.

Một người có thể đã thanh toán nhưng vẫn không đáp ứng điều kiện tiên quyết. Ngược lại, người đủ điều kiện học thuật có thể bị chặn đăng ký bởi nghĩa vụ tài chính nếu chính sách có điều khoản đó. Thông báo phải nói đúng loại vướng mắc.

Khi xét tốt nghiệp, chương trình của Lan phải đánh giá lại việc hoàn thành nhóm tự chọn, giới hạn tín chỉ và các điều kiện còn lại bằng kết quả đã chốt. Việc đã cho Lan học chung lớp không thay thế bước xét hoàn thành chương trình.

## 9. Hồ sơ dữ liệu và trách nhiệm nghiệp vụ tối thiểu

| Hồ sơ | Dữ liệu cốt lõi | Bên chịu trách nhiệm nghiệp vụ điển hình, cần xác nhận tại từng cơ sở |
|---|---|---|
| Chương trình áp dụng của sinh viên | Khóa, phiên bản, lộ trình, quyết định chuyển đổi, nhóm yêu cầu | Đơn vị quản lý chương trình/học vụ |
| Quy tắc chia sẻ lớp | Chủ quản, nhóm được nhận, mốc mở, hạn mức, quy tắc giải phóng | Đơn vị mở lớp và phòng đào tạo |
| Điều kiện học thuật | Tiên quyết, học trước, song hành, bản đồ tương đương theo phạm vi | Đơn vị chuyên môn và cấp phê duyệt |
| Kết quả/công nhận | Điểm có hiệu lực, quyết định công nhận, mục đích và thời hạn | Đơn vị quản lý kết quả đào tạo |
| Phân bổ suất và lần đăng ký | Nhóm suất, trạng thái, thời điểm, lịch sử chuyển/rút | Bộ phận quản lý đăng ký |
| Danh sách chờ | Thứ tự có căn cứ, quyền nhận suất, lần xét, chấp thuận của sinh viên | Bộ phận quản lý đăng ký |
| Lịch học và thi | Phiên bản lịch, buổi bắt buộc, nhóm thực hành, thay đổi | Đơn vị xếp lịch/khảo thí theo phân công |
| Khoản phải thu | Lần đăng ký nguồn, biểu phí, điều chỉnh và trạng thái | Đơn vị tài chính |

Trách nhiệm trong bảng là gợi ý phân tích, không phải cơ cấu tổ chức bắt buộc. Cần chỉ rõ hồ sơ nào là nguồn có thẩm quyền. Ví dụ, nhân viên phụ trách suất không tự ban hành công nhận tiên quyết; bộ phận thu học phí không tự đổi trạng thái học phần đã đạt.

## 10. Bộ tình huống kiểm chứng yêu cầu

Các trường hợp dưới đây giúp kiểm tra đặc tả tiếp nhận, chưa phải vòng QA học thuật toàn module.

| Ca | Dữ kiện kích hoạt | Kết quả cần quan sát |
|---|---|---|
| Đúng nhóm, đúng phiên bản | Lan theo `HTTT-K2025-v1`, các điều kiện đạt | Được xét suất chia sẻ và hiển thị mục đích tự chọn |
| Cùng ngành, khác khóa | Quân theo `HTTT-K2024-v3` | Không tự nhận chỉ vì cùng ngành HTTT |
| Công nhận đúng phạm vi | `CN-017` có mục đích tiên quyết | Cho đáp ứng `CS120`, không tạo quyền thay học phần bất kỳ |
| Công nhận chưa duyệt | Hồ sơ tương đương đang chờ phê duyệt | Thiếu căn cứ tiên quyết, chưa cấp suất |
| Phúc khảo chưa có kết luận | Minh có điểm 4,8 đang phúc khảo | Dùng điểm có hiệu lực 4,8 |
| Trùng thực hành | Hương trùng tuần 5–10 và 14:00–15:00 | Chặn với đúng buổi và tuần bị trùng |
| Cùng giờ, khác tuần | Lớp khác học thứ Năm 13:00–15:00 nhưng chỉ tuần 13–15 | Không kết luận trùng với thực hành `CS220` tuần 3–12 chỉ từ thứ và giờ |
| Vượt tải khi học lại | Nam 18 tín chỉ, thêm 3 | Không nhận; lý do vượt tải, không phải cấm học lại |
| Ghế còn nhưng sai quỹ | Lớp 37 người, chia sẻ đã có 10, trước mốc giải phóng | Nhóm chia sẻ không lấy 3 ghế còn lại |
| Đúng mốc giải phóng | Yêu cầu được xét tại 09:00 ngày 12/08/2026 | Dùng quỹ chung và thứ tự chờ đã quy định |
| Tranh suất cuối | Hai yêu cầu đủ điều kiện cùng đến | Chỉ một yêu cầu được xác nhận; yêu cầu còn lại có kết quả rõ ràng |
| Gửi lại do mất phản hồi | Cùng mã yêu cầu đã được xử lý | Trả kết quả đã có, không tăng sĩ số và không thu trùng |
| Điều kiện đổi trong lúc chờ | Tú tăng tải lên 19 tín chỉ trước lúc có suất | Không tự nhận thêm 3 tín chỉ; lưu lý do bỏ qua |
| Lịch thi mới phát sinh | Lớp khác có thi trùng 15/12/2026 | Xét theo quy tắc lịch thi; không chỉ kiểm tra lịch học |
| Chỉ có thư cho phép chuyên môn | Có miễn tiên quyết nhưng lớp đã đủ 40 | Chưa được nhận nếu chưa có suất hợp lệ |
| Sau khi đã hoàn thành lớp | Lan đạt `CS220` nhưng nhóm tự chọn đã đủ hạn mức | Đánh giá theo giới hạn chương trình, không cộng mọi tín chỉ học thêm vào tốt nghiệp |

Khi kiểm chứng mốc thời gian, phải có ca ngay trước mốc, đúng mốc và ngay sau mốc. Khi kiểm chứng số lượng, cần ca bằng hạn mức và vượt một đơn vị. Không chỉ thử nhánh sinh viên đủ điều kiện và lớp còn nhiều chỗ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Cho mọi sinh viên HTTT vào lớp vì Lan được nhận | So khớp ngành thay vì khóa và phiên bản; Quân bị xét nhầm phạm vi | “HTTT đều được học” → đối chiếu `HTTT-K2025-v1` với danh sách áp dụng, hồ sơ `K2024-v3` cần căn cứ mở rộng riêng |
| Ghi nhận Minh đủ tiên quyết ngay khi nộp phúc khảo | Nhầm yêu cầu xem lại với kết quả có hiệu lực; có thể chiếm suất khi điểm vẫn 4,8 | “Có phúc khảo = đạt” → dùng điểm đã chốt; chỉ xét lại sau quyết định nâng lên 5,2 có hiệu lực, không tự hồi tố suất |
| Dùng `CN-017` để thay mọi học phần liên quan | Bỏ mục đích và phạm vi công nhận; xét tốt nghiệp thiếu yêu cầu bắt buộc | “Tương đương toàn cục” → lưu mục đích tiên quyết `CS120`; việc tính `CS220` vào tự chọn lấy căn cứ riêng từ chương trình |
| Cho nhóm chia sẻ dùng cả 3 ghế còn lại ở mục 6.4 | Nhìn số ghế vật lý mà quên quỹ bảo lưu; xâm phạm 2 suất chủ quản | “Còn 3, nhận 3” → chỉ cấp tối đa 1 suất chia sẻ trước mốc; sau mốc tính lại quỹ chung từ sĩ số mới nhất |
| Hai yêu cầu cùng thấy 1 ghế nên cùng xác nhận; gửi lại lại tạo thu | Kiểm tra suất và quyết định cấp tách rời, không nhận diện yêu cầu đã xử lý; vượt 40 hoặc thu trùng | “Mỗi phản hồi thành công là một suất mới” → một kết quả cấp suất duy nhất và một lần đăng ký cho mã yêu cầu; yêu cầu thua nhận chờ/hết suất rõ ràng |
| Chỉ so giờ lý thuyết hoặc chỉ so thứ và giờ | Bỏ buổi thực hành, tuần học và lịch thi; vừa lọt trùng lịch thật vừa chặn nhầm khác tuần | “Thứ Năm trùng giờ là cấm” → kiểm tra giao ngày, khoảng giờ và tập tuần; nêu đúng thực hành 14:00–15:00 tuần 5–10 của Hương |
| Tự nhận người đầu hàng chờ bằng dữ liệu lúc xếp hàng | Tải, lịch, chặn và quyết định công nhận có thể đổi; Tú được nhận khi tải lên 22 | “Đã đủ lúc chờ là đủ mãi” → xét lại trước mỗi lần cấp; tạm bỏ qua kèm lý do, giữ lịch sử và không thu hồi suất đã cấp cho người khác |

## Bài thực hành

Mỗi bài dưới đây là một nhánh độc lập tại cơ sở `DA`, dùng `DA-DKHP-2026.2` và lớp `CS220-261-01` ở mục 6.1, không cộng dồn sự kiện giữa các bài. Trong các bài thực hành, mọi hồ sơ đều ở trạng thái đang học; trừ dữ kiện nêu riêng, sinh viên đăng ký `CS220` lần đầu và chưa có lần đăng ký học phần này đang hiệu lực.

### Bài 1. Kiểm tra phạm vi theo khóa và chương trình

Lúc 09:10 ngày 10/08/2026, Khoa theo `HTTT-K2025-v1`, Duyên theo `HTTT-K2024-v3`. Cả hai đều có `CS120` đã chốt 6,0; đang học 15 tín chỉ; chưa đăng ký `CS220`; không có chặn hoặc trùng lịch. Chưa ai có quyết định ngoại lệ. Lớp đang có 28 chủ quản và 9 chia sẻ, không có người chờ trước Khoa.

Lập bảng cho từng người gồm: phạm vi tiếp nhận, tiên quyết, tải dự kiến, kết luận trước cấp suất và căn cứ. Với Khoa, ghi thêm quyền dự kiến sử dụng kết quả nếu sau này đạt `CS220`; không coi dự kiến đó là tín chỉ đã tích lũy.

### Bài 2. Phúc khảo và phạm vi công nhận

Lúc 10:00 ngày 10/08/2026, Bảo theo `HTTT-K2025-v1`, có `CS120` đã chốt 4,8 đang phúc khảo; có `DB101` đạt 7,0 nhưng hồ sơ công nhận làm tiên quyết còn chờ duyệt. Bảo có 14 tín chỉ, chưa đăng ký `CS220`, không có chặn hoặc trùng lịch. Nhánh này luôn còn suất phù hợp và không có người chờ trước Bảo. Lúc 11:00, quyết định công nhận được phê duyệt, đúng hồ sơ và có hiệu lực từ 11:00, chỉ dùng cho tiên quyết `CS120`; phúc khảo vẫn chưa kết luận. Giả định cả hai thời điểm đều trong hạn đăng ký.

Viết kết luận điều kiện lúc 10:00 và 11:00, hành động xét lại cần có, tải sau xác nhận nếu được cấp suất và cách giải thích vì sao không được dùng quyết định này để thay một học phần bắt buộc khác. Nêu căn cứ phải lưu để truy vết việc đổi kết luận, không sửa điểm 4,8 thành điểm giả.

### Bài 3. Một suất, hai yêu cầu hợp lệ

Lúc 10:00 ngày 10/08/2026, lớp có 28 chủ quản và 9 chia sẻ, không có người chờ. Hà và Sơn đều theo `HTTT-K2025-v1`, đạt tiên quyết, chưa đăng ký `CS220`, có 15 tín chỉ, không có chặn hoặc trùng lịch và đã chấp thuận tự động nhận suất. Hệ thống nhận yêu cầu hợp lệ `REQ-101` của Hà trước `REQ-102` của Sơn, rồi xử lý lần lượt theo thứ tự này; không có thay đổi khác. Hà gửi lại `REQ-101` do mất phản hồi. Sau đó Hà rút hợp lệ, suất trở lại quỹ chia sẻ; trước lần xét tiếp Sơn đã xác nhận thêm lớp 3 tín chỉ khác.

Lập bảng 4 thời điểm: hai yêu cầu ban đầu đã được xử lý; gửi lại; Hà rút; xét Sơn. Mỗi dòng phải có sĩ số lớp theo nhóm, trạng thái hai hồ sơ và tác động đến số khoản phải thu từ đăng ký `CS220` của Hà/Sơn. Phân biệt khoản thu đã tạo với điều chỉnh khi rút, không tự giả định mức hoàn tiền.

### Bài 4. Mốc giải phóng suất và điều kiện đổi trong lúc chờ

#### Đề bài

Dùng nguyên chính sách `DA-DKHP-2026.2` ở mục 6.1. Tại 08:59 ngày 12/08/2026:

- Lớp có 29 sinh viên chủ quản và 10 sinh viên nhóm chia sẻ đã được xác nhận, tổng 39.
- Tú thuộc `HTTT-K2025-v1`, có tiên quyết hợp lệ, không bị chặn và không trùng lịch. Tú vào danh sách chờ từ 11:00 ngày 10/08, đã chấp thuận tự động nhận suất. Hiện Tú có 19 tín chỉ đã xác nhận.
- Mai thuộc `CNPM-K2025-v2`, có tiên quyết hợp lệ, không bị chặn, không trùng lịch và có 15 tín chỉ. Yêu cầu hợp lệ của Mai được nhận lúc 08:58 ngày 12/08; chưa có yêu cầu khác được xử lý sau đó.
- Ngoài các dữ kiện nêu trên, không có ai rút, đổi lịch, thay điểm hoặc thay chính sách.

Trả lời:

1. Tại 08:59, Tú có được lấy ghế còn lại không? Vì sao?
2. Tại 08:59, Mai có được nhận không? Tổng sĩ số và tải của Mai sau đó là bao nhiêu?
3. Nếu Mai đã được nhận, mốc 09:00 có tạo thêm suất cho Tú không?
4. Xét một nhánh độc lập: Mai chưa nộp yêu cầu, ghế còn lại chuyển quỹ chung lúc 09:00. Tú có tự động được nhận không?
5. Trong nhánh câu 4, Tú rút hợp lệ một lớp 2 tín chỉ lúc 09:02, chưa có ai khác được cấp suất. Có thể kết luận Tú chắc chắn được nhận ngay không, hay còn phải kiểm tra điều gì?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Người | Phạm vi | Tiên quyết | Tải dự kiến | Kết luận và căn cứ |
|---|---|---|---|---|
| Khoa | Đạt, `HTTT-K2025-v1` thuộc danh sách nhận | Đạt, 6,0 ≥ 5,0 | 15 + 3 = 18 | Đủ điều kiện; còn 1 suất chia sẻ và không có người chờ trước nên có thể cấp khi kiểm tra/cấp suất cùng được xác nhận |
| Duyên | Chưa đạt phạm vi, `HTTT-K2024-v3` chưa được nhận | Đạt, 6,0 ≥ 5,0 | 18, không vượt 20 | Không cấp suất dù điểm và tải đạt; cần căn cứ mở rộng phạm vi chứ không đổi hồ sơ sang khóa khác |

Khoa có thể dùng kết quả đạt đã chốt cho nhóm tự chọn chuyên ngành trong giới hạn `HTTT-K2025-v1`; lúc đăng ký mới là dự kiến vì chưa hoàn thành học phần. Căn cứ là chương trình của Khoa, không phải chương trình chủ quản lớp.

**Bài 2.** Lúc 10:00 Bảo chưa đạt tiên quyết: điểm có hiệu lực 4,8 và hồ sơ công nhận chưa duyệt không tạo quyền cấp suất. Lúc 11:00 có thể xét lại và kết luận đạt tiên quyết bằng quyết định công nhận mới có hiệu lực, dù điểm vẫn 4,8. Khi yêu cầu được xét lại, các điều kiện khác còn đạt và suất được cấp, tải là 14 + 3 = 17, phát sinh một lần đăng ký và khoản phải thu theo chính sách. Không tự ghi nhận Bảo đã được nhận từ 10:00. Lưu mã quyết định, người phê duyệt, mục đích tiên quyết, chương trình/phạm vi, mốc hiệu lực, lần xét cũ/mới và lý do đổi kết luận. Quyết định chỉ thay căn cứ tiên quyết `CS120`, không tự thay yêu cầu bắt buộc khi xét tốt nghiệp.

**Bài 3.**

| Thời điểm | Sĩ số `CS220` | Hà | Sơn | Khoản phải thu từ `CS220` |
|---|---|---|---|---|
| Sau hai yêu cầu ban đầu | 28 chủ quản + 10 chia sẻ = 38 | Xác nhận, tải 18 | Chờ, tải đã xác nhận vẫn 15 | Hà: tạo 1; Sơn: chưa tạo |
| Sau gửi lại `REQ-101` | Vẫn 38 | Trả cùng lần đăng ký đã xác nhận | Vẫn chờ | Không tạo thêm khoản thu vì yêu cầu gửi lại không phải lần đăng ký mới |
| Hà rút, trước xét Sơn | 28 + 9 = 37 | Rút, giải phóng 1 suất chia sẻ | Vẫn chờ; tải hiện đã là 18 | Giữ lịch sử khoản thu Hà và xử lý điều chỉnh theo chính sách rút; chưa đủ dữ liệu để tính hoàn/miễn; Sơn chưa có khoản thu `CS220` |
| Xét Sơn | Vẫn 37 | Vẫn rút | Tạm bỏ qua với lý do 18 + 3 = 21 > 20 | Không tạo khoản thu `CS220` cho Sơn vì chưa xác nhận |

Quỹ chủ quản vẫn còn 2 suất bảo lưu; điều này không làm Sơn hết vượt tải. Thứ tự ban đầu giúp xác định Hà thắng suất cuối, còn lần xét sau phải dùng dữ liệu mới của Sơn.

**Bài 4.**

1. Không. Trước mốc giải phóng, 10 suất chia sẻ đã dùng hết; ghế còn lại thuộc phần bảo lưu chủ quản. Ngoài ra Tú hiện cũng không đạt tải dự kiến 19 + 3 = 22.
2. Mai đủ điều kiện và có thể dùng suất chủ quản còn lại. Sau xác nhận, lớp có 40 người; Mai có 15 + 3 = 18 tín chỉ.
3. Không. Chuyển quỹ không tăng sức chứa 40 và không thu hồi suất Mai đã được cấp hợp lệ.
4. Không. Dù ghế chuyển quỹ chung và Tú đứng trước, tải dự kiến vẫn là 22. Hệ thống ghi lý do chưa đạt và xét yêu cầu tiếp theo hợp lệ nếu có.
5. Tải sau rút là 17, dự kiến thêm `CS220` là 20 nên đạt giới hạn. Vẫn phải xét lại suất còn thực tế, thứ tự chờ, thời hạn, tiên quyết, lịch, trạng thái chặn và chấp thuận tự động tại thời điểm cấp. Cần có lần xét lại; việc rút lớp không tự tạo một xác nhận đăng ký `CS220`.

Hai nhánh của câu 3 và câu 4 độc lập, không cộng dồn sĩ số hoặc sự kiện giữa chúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải tách học phần, lớp học phần, lần đăng ký và lần thi khi quản lý người học ngoài chương trình chủ quản?
2. Một người đã được nhận vào lớp và đã thanh toán có chắc được tính tín chỉ vào chương trình đang học không?
3. Vì sao không được dùng phiên bản chương trình mới nhất cho mọi khóa, kể cả khi tên ngành giống nhau?
4. Nếu lịch thi chưa công bố tại lúc đăng ký, có nên hiển thị “không trùng lịch” mà không chú thích không? Cần làm gì khi lịch được công bố?
5. Phê duyệt miễn tiên quyết có thể đồng thời bỏ qua chặn tài chính và tăng sức chứa lớp không?
6. Vì sao danh sách chờ không được hiển thị điểm, khoản nợ hoặc lý do học vụ của người đứng trước cho sinh viên khác?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Học phần là nội dung, lớp là lần tổ chức trong kỳ; lần đăng ký gắn người học với việc học, lần thi là lượt đánh giá. Gộp các đối tượng sẽ làm thi lại/phúc khảo tăng nhầm sĩ số hoặc tạo khoản thu của lần đăng ký mới; học lại kỳ sau lại mất dấu lịch sử riêng.
2. Không. Quyền vào lớp và thanh toán không thay điều kiện hoàn thành học phần, phạm vi công nhận và giới hạn của chương trình. Phải có kết quả đạt đã chốt cùng căn cứ chương trình áp dụng mới kết luận được tín chỉ nào phục vụ yêu cầu nào.
3. Mỗi khóa có thể có yêu cầu, tiên quyết và quy tắc chuyển đổi khác nhau. Chọn bản mới nhất thay vì bản được gán có thể từ chối hoặc công nhận sai; chỉ đổi căn cứ khi có quyết định chuyển đổi hợp lệ.
4. Không. Cần ghi rõ lịch học đã kiểm tra nhưng lịch thi chưa có dữ liệu để kết luận. Khi lịch ban hành phải kiểm tra lại hồ sơ bị ảnh hưởng và xử lý thông báo/chuyển lớp/ngoại lệ theo chính sách của cơ sở, không tự xóa đăng ký.
5. Không. Quyết định chỉ miễn điều kiện trong phạm vi được phê duyệt. Chặn tài chính và sức chứa có căn cứ/thẩm quyền riêng; nếu vẫn vướng thì chưa được xác nhận dù đã được miễn tiên quyết.
6. Những dữ kiện đó không cần để người khác biết thứ tự hoặc trạng thái của chính mình. Chỉ cung cấp vị trí, trạng thái và lý do của người đang xem trong phạm vi được phép; nhân viên xử lý có thẩm quyền mới xem chi tiết cần thiết để xét lại, giảm lộ thông tin học tập và tài chính.

</details>

## Checklist nghiệm thu

Trước khi coi quy trình tiếp nhận đã đủ rõ để triển khai, đối chiếu từng điều kiện đạt/không đạt sau với đặc tả và ca kiểm chứng:

- [ ] Xác định chủ quản và danh sách chương trình/khóa/phiên bản được nhận; có ca đúng ngành nhưng sai khóa và ca sinh viên học hai chương trình chọn đúng hồ sơ.
- [ ] Mỗi kết luận truy về cơ sở đào tạo, chính sách, kỳ, chương trình và mốc hiệu lực; có hướng xử lý khi các văn bản chồng lấn chưa giải được.
- [ ] Kiểm tra riêng tiên quyết, công nhận và phúc khảo bằng căn cứ có hiệu lực; quyết định công nhận ghi rõ mục đích và không được dùng rộng hơn phạm vi.
- [ ] Phân biệt quyền học, trạng thái suất và quyền tính kết quả vào chương trình; chưa cộng tín chỉ đạt tại thời điểm chỉ mới xác nhận lớp.
- [ ] Nhận diện riêng học lần đầu/học lại/học cải thiện, lần đăng ký và lần thi; phúc khảo hoặc thi lại không làm tăng sĩ số.
- [ ] Tính được suất theo nhóm và tổng sức chứa, kể cả giữ chỗ nếu có; kiểm chứng ngay trước/đúng/sau mốc giải phóng bằng dữ liệu mới nhất.
- [ ] Kiểm chứng hai người tranh suất cuối chỉ một người xác nhận; gửi lại cùng yêu cầu không tăng sĩ số, số lần đăng ký hoặc khoản phải thu.
- [ ] Xét lại tải, lịch học theo tuần, lịch thi, chặn, công nhận và chấp thuận trước khi chuyển chờ sang xác nhận; ca không đủ điều kiện được ghi lý do và giữ lịch sử.
- [ ] Mỗi ngoại lệ có người phê duyệt đúng thẩm quyền, lớp/kỳ, hiệu lực và điều kiện được miễn; không tự vượt sĩ số khi chỉ được miễn tiên quyết.
- [ ] Xác định bên xử lý khi điểm, lịch, chính sách hoặc công nhận thay đổi; quy trình rút/hủy/đổi lớp và điều chỉnh học phí không xóa dấu vết quyết định cũ.
- [ ] Thông báo cho sinh viên nêu kết luận, căn cứ và bước tiếp theo của chính họ; phân quyền không làm lộ kết quả, khoản nợ hoặc lý do bị chặn của người khác.

Một quy tắc tiếp nhận tốt phải trả lời được không chỉ “sinh viên này có học được không”, mà còn “được xét theo căn cứ nào, được cấp suất nào, vào thời điểm nào và kết quả học tập sẽ được dùng ở đâu”.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung học vụ và đối chiếu thiết kế tiếp nhận. Quy định của trường nước ngoài không phải quy định áp dụng cho cơ sở `DA`; các con số, mốc và mã trong bài vẫn là giả lập. Khi làm thật phải lấy văn bản hiện hành và phiên bản chính sách được cơ sở phê duyệt, không suy ra quyền đăng ký chỉ từ tài liệu tham khảo.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** – [Cổng Bộ GDĐT](https://moet.gov.vn/). Tra cứu khung tổ chức đào tạo, đăng ký học tập và công nhận kết quả; kiểm tra văn bản sửa đổi/thay thế cùng quy chế cụ thể của cơ sở trước khi áp dụng.
2. **University of California, Berkeley, Office of the Registrar – Enrollment** – [Cổng Registrar Berkeley](https://registrar.berkeley.edu/). Tra cứu tài liệu đăng ký lớp, hạn chế tiếp nhận và danh sách chờ để đối chiếu cách phân biệt quyền nộp yêu cầu với việc được cấp chỗ; áp dụng theo quy định Berkeley tương ứng.
3. **University of Washington, Office of the University Registrar – Registration** – [Cổng Registrar UW](https://registrar.washington.edu/). Tra cứu điều kiện/hạn chế đăng ký và cách xử lý yêu cầu có phê duyệt, dùng làm đối chiếu khi mô tả các lớp điều kiện ngoài chương trình chủ quản.
4. **European Commission – ECTS Users’ Guide 2015** – [Cổng giáo dục European Commission](https://education.ec.europa.eu/). Tra cứu tích lũy, chuyển đổi và công nhận tín chỉ để phân biệt kết quả học tập, căn cứ công nhận và việc đáp ứng một yêu cầu chương trình; không lấy số ECTS thay trực tiếp tín chỉ của tình huống.
