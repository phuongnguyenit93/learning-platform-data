# Phòng thực hành chuyên dụng và giới hạn nhóm

> **Trọng tâm bài học:** Xác định sức chứa thực hành từ phòng, trạm tương thích, nhân sự hướng dẫn và chỉ tiêu của từng nhóm trong từng buổi, thay vì chỉ đếm ghế. **Nguyên tắc cốt lõi:** Chỉ xác nhận chỗ khi mọi ràng buộc bắt buộc đều đạt theo chương trình của khóa và phiên bản chính sách có hiệu lực; khi tài nguyên giảm, phải khắc phục lịch mà vẫn bảo toàn hồ sơ đăng ký và thời lượng học.

## Mục tiêu học tập

- Phân biệt lớp học phần, nhóm thực hành, nhóm thao tác, lần đăng ký và lần thi khi phân bổ chỗ.
- Tính số nhóm thao tác và giới hạn nhận người từ các chiều tài nguyên cùng đơn vị.
- Kiểm chứng toàn bộ buổi học, khoảng giữ phòng và lịch cá nhân trước khi duyệt phương án.
- Thiết kế quy tắc xác nhận suất cuối, giữ chỗ và danh sách chờ không vượt năng lực thực hành.
- Lập hồ sơ thay phòng hoặc chia buổi khi thiếu trạm, thiếu người hướng dẫn, gắn với thẩm quyền và quyền học.

## 1. Bài toán nghiệp vụ

Một phòng có 30 chỗ ngồi chưa chắc tổ chức được buổi thực hành cho 30 người. Buổi học có thể chỉ sử dụng được 10 trạm thiết bị, mỗi trạm tối đa hai người, trong khi nhân sự hướng dẫn chỉ đủ giám sát tám nhóm thao tác. Khi đó, số ghế không quyết định được số người nhận vào buổi học.

Trong quản lý đào tạo, xếp phòng thực hành phải bảo đảm đồng thời:

- Đúng loại phòng và năng lực thiết bị mà nội dung học yêu cầu.
- Đủ trạm hoạt động và đủ nhân sự có quyền hướng dẫn.
- Mỗi người học có chỗ trong nhóm thực hành phù hợp.
- Tất cả buổi học của nhóm đều khả thi, kể cả tuần ngoại lệ.
- Việc thay phòng, chia nhóm hoặc đổi lịch không làm mất thời lượng và yêu cầu thực hành của người học.

Bài này tập trung vào các quyết định nghiệp vụ đó, không trình bày lại kỹ thuật thu thập yêu cầu hoặc mô hình hóa BA cơ bản.

## 2. Phân biệt các đối tượng trước khi tính sức chứa

| Đối tượng | Ý nghĩa trong xếp thực hành |
| --- | --- |
| Học phần | Đơn vị trong chương trình đào tạo, xác định tín chỉ, nội dung, điều kiện học và yêu cầu thực hành |
| Lớp học phần | Một đợt tổ chức học phần trong kỳ học, có mã lớp, chỉ tiêu, danh sách đăng ký và lịch |
| Kỳ học | Khoảng tổ chức đào tạo, có tuần học, ngày nghỉ và các mốc đăng ký, điều chỉnh |
| Nhóm thực hành | Nhóm người học thuộc lớp học phần, được phân công vào một tập hợp buổi thực hành |
| Nhóm thao tác | Những người cùng sử dụng một trạm trong một buổi; một nhóm thực hành có nhiều nhóm thao tác |
| Buổi thực hành | Một lần diễn ra cụ thể, có ngày, giờ, phòng, nhân sự và năng lực tài nguyên tại thời điểm đó |
| Lần đăng ký | Hồ sơ người học đăng ký học phần trong một lần học; có thể gắn một nhóm thực hành đang hiệu lực |
| Lần thi | Một lần dự đánh giá theo quy định thi; không đồng nhất với lần đăng ký hoặc nhóm thực hành |

Ví dụ: học phần Mạng máy tính được mở thành lớp `MMT-01` trong kỳ `HK1-2027`. Lớp chia thành ba nhóm thực hành `N1`, `N2`, `N3`. Mỗi nhóm 16 người, tổ chức thành tám nhóm thao tác, mỗi nhóm hai người.

Đổi một sinh viên từ N1 sang N2 thường là đổi phân công nhóm trong cùng lần đăng ký. Không tạo thêm lần đăng ký chỉ vì đổi nhóm. Học lại ở kỳ khác là một lần đăng ký khác theo chính sách áp dụng. Thi lại hoặc phúc khảo phải đi qua hồ sơ đánh giá tương ứng, không tự động trở thành một lần học thực hành mới.

Nếu một cơ sở đào tạo tổ chức nhóm thực hành như một lớp thành phần riêng, vẫn cần lưu quan hệ với lớp học phần và lần đăng ký gốc. Không được đếm một người thành hai người học chỉ vì có cả thành phần lý thuyết và thực hành.

## 3. Đặt mọi con số trong bối cảnh chính sách

Các dữ liệu sau là **tình huống giả định của Cơ sở đào tạo Minh Sơn**, dùng để học phân tích nghiệp vụ; không phải quy định chung của các trường.

| Phạm vi | Dữ kiện áp dụng |
| --- | --- |
| Cơ sở đào tạo | Minh Sơn, mã `MS` |
| Chương trình của khóa | `CT-CNTT-K2027-v1`, áp dụng cho khóa K2027 |
| Kỳ học | `HK1-2027` |
| Chính sách xếp thực hành | `QD-XEPTH-MS-2027.1`, áp dụng cho kỳ HK1-2027 |
| Học phần, lớp học phần | Mạng máy tính, lớp `MMT-01`, chỉ tiêu 48 người |
| Phân nhóm công bố | N1, N2, N3; mỗi nhóm nhận tối đa 16 người |
| Yêu cầu thực hành | Mỗi người tham gia đủ 12 buổi, mỗi buổi 120 phút; không cho phép thay một phần bằng việc quan sát từ xa |
| Yêu cầu trạm | Trạm mạng đạt cấu hình phục vụ bài học; mỗi trạm tối đa hai người, cho phép một người khi lẻ |
| Định mức hướng dẫn | Một người hướng dẫn đủ điều kiện phụ trách tối đa năm nhóm thao tác cùng lúc |
| Nhân sự một buổi | Một giảng viên và một trợ giảng đã được phê duyệt quyền hướng dẫn; được phân công các nhóm thao tác độc lập |
| Khoảng giữ phòng | Giữ phòng trước buổi 15 phút và sau buổi 15 phút để chuẩn bị, bàn giao |
| Điều kiện đăng ký minh họa | Đạt học phần tiên quyết theo chương trình khóa hoặc có quyết định công nhận đáp ứng điều kiện tương ứng |
| Thẩm quyền | Bộ phận xếp lịch lập phương án; đơn vị phụ trách học phần xác nhận chuyên môn; người được phân quyền duyệt lịch trước công bố |

Không tự lấy chương trình mới nhất thay cho chương trình áp dụng cho khóa. Một sinh viên khóa khác học lại lớp này phải được kiểm tra theo chương trình và quy định áp dụng cho chính sinh viên đó, đồng thời đáp ứng yêu cầu thực hành của lớp được tiếp nhận.

Các dữ liệu chính sách nên có mã phiên bản, phạm vi cơ sở, khóa/chương trình, kỳ hiệu lực và quyết định phê duyệt. Khi chính sách thay đổi, cần xác định lớp đang học tiếp tục theo phiên bản cũ hay chuyển sang phiên bản mới bằng quyết định nào. Không sửa một định mức rồi âm thầm tính lại mọi lớp lịch sử.

## 4. Năng lực phòng là nhiều giới hạn cùng lúc

### 4.1. Bốn lớp giới hạn

**Giới hạn không gian:** số chỗ dành cho người học theo cấu hình đã được cơ sở phê duyệt. Không sử dụng tổng số người được vào phòng nếu con số đó còn bao gồm giảng viên, trợ giảng và nhân viên hỗ trợ.

**Giới hạn thiết bị:** số trạm đủ điều kiện cho nội dung của buổi. Trạm đang sửa, đang được đặt cho nhóm khác hoặc thiếu thành phần bắt buộc không được tính là trạm khả dụng.

**Giới hạn hướng dẫn:** số nhóm thao tác mà nhân sự được phân công có thể phụ trách. Nhân viên trực phòng không mặc nhiên có quyền hướng dẫn. Hai người có mặt cũng không tự động được cộng định mức nếu chỉ một người đủ điều kiện.

**Giới hạn học vụ và tổ chức:** chỉ tiêu nhóm đã công bố, giới hạn của đề cương, yêu cầu đối với một hoạt động hoặc giới hạn đặc thù do cơ sở ban hành.

Chọn giá trị nhỏ nhất chỉ có ý nghĩa sau khi các giới hạn đã được đưa về cùng đơn vị. Không so sánh trực tiếp “10 trạm” với “24 sinh viên”.

### 4.2. Cách tính cho cấu hình đồng nhất

Giả sử một buổi chỉ dùng một loại trạm, mỗi nhóm thao tác sử dụng độc quyền một trạm trong cả buổi. Gọi:

- `N`: số người học cần bố trí.
- `k`: số người tối đa trên một trạm.
- `B`: số trạm tương thích, hoạt động và dành riêng cho buổi đó.
- `H`: số nhóm thao tác tối đa mà nhân sự đủ điều kiện có thể hướng dẫn đồng thời.
- `C_space`: giới hạn chỗ học đã được phê duyệt cho cấu hình phòng.
- `C_policy`: giới hạn người học theo chính sách/đề cương của hoạt động.
- `C_published`: chỉ tiêu nhóm đã được công bố.

Khi cho phép nhóm lẻ, số nhóm thao tác tối thiểu là:

```text
G_required = ceil(N / k)

N <= C_space
G_required <= B
G_required <= H
N <= C_policy
N <= C_published
```

Với các giả định này, giới hạn người học phục vụ đăng ký là:

```text
C_effective = min(C_space, k × B, k × H, C_policy, C_published)
```

Đây là công thức của tình huống đã nêu, không phải công thức áp dụng cho mọi phòng thực hành. Nếu một trạm cần đúng một người, hoạt động yêu cầu nhiều loại thiết bị, hoặc các nhóm dùng tài nguyên theo vòng, phải mô hình hóa những ràng buộc đó riêng.

### 4.3. Ví dụ tính đúng đơn vị

Phòng `LAB-M1` có dữ liệu cho một buổi:

| Chiều giới hạn | Dữ kiện | Quy đổi thành giới hạn người học |
| --- | --- | --- |
| Không gian | 24 chỗ học trong cấu hình đang sử dụng | 24 |
| Thiết bị | 12 trạm, hai trạm không hoạt động, còn 10 trạm phù hợp | 10 × 2 = 20 |
| Hướng dẫn | Hai người đủ điều kiện, mỗi người phụ trách tối đa năm nhóm thao tác | 10 × 2 = 20 |
| Chính sách hoạt động | Tối đa 24 người trong một nhóm thực hành | 24 |
| Chỉ tiêu công bố | Nhóm N1 nhận tối đa 16 người | 16 |

Giới hạn nhận đăng ký của N1 là `min(24, 20, 20, 24, 16) = 16`.

Phòng có thể đáp ứng 20 người theo cấu hình tài nguyên này, nhưng nhóm chỉ được nhận 16 theo phương án công bố. Muốn nâng chỉ tiêu nhóm cần xét lại chỉ tiêu lớp, phân bổ nhóm, tất cả buổi học và thẩm quyền duyệt. Người xếp phòng không tự ý nâng chỉ tiêu vì thấy còn trạm trống.

Nếu có 19 người trong một phương án nhóm được duyệt chỉ tiêu phù hợp, cần 10 nhóm thao tác: chín nhóm hai người và một nhóm một người. Không làm tròn xuống thành chín trạm.

### 4.4. Không chỉ kiểm tra thiết bị vào ngày đầu

Khả năng đáp ứng có thể khác nhau giữa các buổi:

- Một tuần có thiết bị bảo trì.
- Một bài yêu cầu tính năng mà chỉ một số trạm có.
- Trợ giảng vắng một buổi.
- Một phòng được chuyển sang cấu hình khác.
- Tài nguyên dùng chung bị lớp khác đặt trong một phần thời gian.

Nếu 11 buổi đáp ứng 16 người nhưng buổi còn lại chỉ đáp ứng 14 người, lịch của nhóm 16 người vẫn chưa khả thi. Không lấy trung bình sức chứa của 12 buổi để kết luận đủ chỗ.

## 5. Tương thích chuyên môn và tài nguyên dùng chung

### 5.1. Phòng thay thế phải đáp ứng hoạt động

“Cùng là phòng máy” chưa chứng minh được có thể thay thế. Hồ sơ yêu cầu của buổi cần mô tả những khả năng bắt buộc, chẳng hạn:

- Loại trạm và cấu hình phục vụ bài học.
- Phần mềm hoặc quyền sử dụng cần có trong thời gian tổ chức.
- Kết nối, thiết bị trình chiếu hoặc khả năng làm việc theo nhóm.
- Điều kiện tiếp cận phù hợp với người học đã được xác nhận cần hỗ trợ.
- Nhân sự được phép vận hành, hướng dẫn hoạt động đó.

Tách điều kiện bắt buộc khỏi ưu tiên. “Có cấu hình phục vụ bài học” là điều kiện bắt buộc; “cùng tòa nhà với buổi lý thuyết” có thể chỉ là ưu tiên, trừ khi khoảng di chuyển biến nó thành một ràng buộc bắt buộc theo chính sách.

Đơn vị phụ trách học phần xác nhận tính tương đương chuyên môn của phòng thay thế. Bộ phận xếp lịch xác nhận khả dụng về thời gian, tài nguyên và chỉ tiêu. Cả hai kết quả đều cần thiết.

### 5.2. Có nhiều tài nguyên thì không thu gọn vào số trạm

Một buổi có thể cần đồng thời một trạm cho mỗi nhóm thao tác và một bộ thiết bị dùng chung cho mỗi hai nhóm. Khi đó cần kiểm tra cả hai loại tài nguyên.

Ví dụ độc lập: có tám nhóm thao tác, tám trạm nhưng chỉ ba bộ thiết bị dùng chung; mỗi bộ phục vụ tối đa hai nhóm trong cả buổi. Phòng chỉ đáp ứng sáu nhóm thao tác theo cách tổ chức này. Số trạm đủ không làm cho toàn bộ buổi trở nên khả thi.

Có thể tổ chức luân phiên chỉ khi đề cương và phương án được phê duyệt cho phép. Phải chứng minh:

1. Mỗi nhóm có đủ thời gian thao tác yêu cầu.
2. Mọi chặng đều đủ trạm, thiết bị và người hướng dẫn.
3. Thời gian chuyển chặng, thiết lập và bàn giao được tính.
4. Không có nhóm bị tính là đã thực hành trong thời gian chỉ chờ thiết bị.

Không nhân sức chứa lên theo số “ca nhỏ” khi chưa xác định đủ thời lượng cho từng người.

### 5.3. Hai nhóm cùng phòng

Chỉ cho hai nhóm thực hành dùng chung phòng khi cơ sở cho phép và xác định được:

- Phần tài nguyên dành cho từng nhóm.
- Tổng số người trong phòng.
- Năng lực hướng dẫn dành cho từng nhóm.
- Khả năng các hoạt động diễn ra đồng thời mà không cản trở nhau.
- Người chịu trách nhiệm buổi học và phương án điểm danh.

Nếu chính sách giữ phòng độc quyền theo buổi, hai nhóm không được trùng phòng dù tổng số người nhỏ hơn số ghế. Nếu cho phép chia sẻ, việc đặt trạm phải ngăn hai nhóm cùng sử dụng một trạm vào cùng thời điểm.

## 6. Một lịch nhóm phải đầy đủ đến từng buổi

### 6.1. Ví dụ phân lịch cho 48 người

Theo bối cảnh Minh Sơn, lớp MMT-01 có ba nhóm, mỗi nhóm 16 người. Giả định hai người hướng dẫn đều khả dụng cho các khung giờ dưới đây; các nhóm đã qua kiểm tra lịch cá nhân.

| Nhóm | Lịch học mẫu | Thời gian giữ LAB-M1 | Số người / số nhóm thao tác |
| --- | --- | --- | --- |
| N1 | Thứ Hai, 08:00–10:00 | 07:45–10:15 | 16 / 8 |
| N2 | Thứ Hai, 10:30–12:30 | 10:15–12:45 | 16 / 8 |
| N3 | Thứ Ba, 08:00–10:00 | 07:45–10:15 | 16 / 8 |

Trong ví dụ này, thời gian giữ phòng dùng khoảng nửa mở: bắt đầu được tính, thời điểm kết thúc không thuộc khoảng. Vì vậy hai khoảng chạm nhau tại 10:15 không bị coi là chồng lấn. Quy ước này phải nhất quán trong chính sách và cách kiểm tra lịch.

Nếu N2 học từ 10:15, khoảng giữ phòng của N2 bắt đầu lúc 10:00 và chồng lên N1 đến 10:15. Kiểm tra riêng giờ đứng lớp sẽ bỏ sót xung đột này.

Thời gian giữ phòng không mặc nhiên là toàn bộ thời gian phải khóa lịch giảng viên. Cần xác định theo phân công ai thực hiện chuẩn bị, bàn giao và trong khoảng nào; lịch nhân sự phải bao gồm đúng nhiệm vụ của người đó.

### 6.2. Mẫu tuần chưa phải lịch hoàn chỉnh

Từ mẫu tuần cần tạo hoặc xác định rõ từng buổi thực tế:

- Ngày diễn ra và khung giờ.
- Chủ đề/bài thực hành và yêu cầu tài nguyên tương ứng.
- Phòng, trạm, nhân sự được phân công.
- Trạng thái buổi: dự kiến, đã duyệt, đã công bố, hoãn, thay thế hoặc đã tổ chức.
- Ngoại lệ ngày nghỉ, lịch bù, bảo trì và thay đổi phòng.

Nếu kỳ có một ngày nghỉ, một mẫu lặp bị bỏ ngày đó chỉ tạo ra 11 buổi. Trong tình huống yêu cầu 12 buổi, phải có phương án bù để mỗi người vẫn nhận đủ 1.440 phút thực hành. Một buổi hoãn và buổi thay thế liên quan phải có liên kết để không tính hai lần hoặc bỏ sót.

Kiểm tra trùng lịch cần xét:

- Phòng và tài nguyên độc quyền.
- Nhân sự hướng dẫn cùng các nhiệm vụ bắt buộc.
- Tất cả nhóm thực hành của cùng người học.
- Các buổi học phần khác trong lần đăng ký còn hiệu lực.
- Khoảng di chuyển bắt buộc nếu cơ sở có quy định, đặc biệt khi đổi địa điểm.

Một nhóm trống giờ không đồng nghĩa mọi sinh viên của nhóm đều trống giờ.

## 7. Từ nhu cầu mở lớp đến nhận đăng ký

### Bước 1: Chốt yêu cầu thực hành theo chương trình áp dụng

Xác định phần thực hành bắt buộc, số buổi, thời lượng, loại trạm, số người trên trạm và yêu cầu hướng dẫn. Lưu nguồn yêu cầu và phiên bản.

Kiểm tra người học theo chương trình của khóa khi xét điều kiện tiên quyết hoặc công nhận tín chỉ. Không để bộ phận xếp lịch tự quyết định một học phần khác “tương đương” chỉ để đủ danh sách nhóm.

### Bước 2: Lập phương án nhóm

Chọn số nhóm, chỉ tiêu mỗi nhóm, lịch dự kiến và tài nguyên. Chứng minh rằng tổng các chỗ thực hành có thể phân bổ đủ cho số người được nhận vào lớp học phần.

Tổng chỉ tiêu nhóm là điều kiện cần, chưa đủ: nhóm có chỗ nhưng xung đột lịch của người học vẫn không phải lựa chọn hợp lệ cho người đó.

### Bước 3: Kiểm tra từng buổi

Đối chiếu lịch cụ thể với trạng thái thiết bị, phân công hướng dẫn, lịch phòng và lịch người học. Không coi một ghi chú “phòng dự kiến sẵn sàng” là xác nhận tài nguyên đã đủ.

Nếu dữ liệu thiết bị chưa xác nhận, phương án có thể ở trạng thái chờ xác nhận, chưa được công bố như một nhóm chắc chắn có chỗ.

### Bước 4: Duyệt và công bố phiên bản lịch

Ghi nhận ai duyệt chuyên môn, ai duyệt lịch, phiên bản chính sách và phiên bản cấu hình đã kiểm tra. Công bố cùng thông tin nhóm mà người học cần để lựa chọn.

Một lớp không nên mở đăng ký với lời hứa thực hành bắt buộc nếu chưa có phương án cung ứng đã được duyệt, trừ khi chính sách cơ sở có một quy trình đăng ký tạm riêng được thông báo rõ.

### Bước 5: Phân nhóm gắn với lần đăng ký

Khi xác nhận đăng ký, phải có chỗ cho các thành phần bắt buộc. Với lớp có một nhóm thực hành bắt buộc, xác nhận lớp và xác nhận chỗ nhóm là một kết quả nghiệp vụ thống nhất.

Nếu cho phép đăng ký lớp trước rồi xếp nhóm sau, cơ sở cần quy định rõ thời hạn, ai chịu trách nhiệm phân bổ và cách bảo đảm mỗi người có một nhóm khả thi. Không trình bày trạng thái “chờ phân nhóm” như đã có chỗ thực hành cụ thể.

### Bước 6: Theo dõi thay đổi trước và trong kỳ

Cập nhật thiết bị, nhân sự, số người và lịch thay thế. Mỗi thay đổi có thể làm phương án từng hợp lệ trở nên không khả thi. Cần kiểm tra lại phần bị ảnh hưởng và báo đúng nhóm, đúng lớp, đúng người học.

### Sơ đồ kiểm tra và duy trì phương án thực hành

```mermaid
flowchart TD
    A["Chốt chương trình khóa và chính sách hiệu lực"] --> B["Lập nhóm và tập buổi thực tế"]
    B --> C["Kiểm tra phòng, trạm, hướng dẫn và lịch từng buổi"]
    C --> D{"Mọi buổi đều khả thi?"}
    D -->|Không| E["Ghi nguyên nhân và điều chỉnh phương án"]
    E --> B
    D -->|Có| F["Duyệt và công bố phiên bản lịch"]
    F --> G["Kiểm tra người học và chỗ ngay lúc xác nhận"]
    G --> H{"Còn chỗ và đủ điều kiện?"}
    H -->|Có| I["Xác nhận lớp và nhóm gắn với lần đăng ký"]
    H -->|Không| J["Trả lý do hoặc tiếp nhận vào danh sách chờ"]
    I --> K["Theo dõi thay đổi tài nguyên và lịch"]
    K -->|Có thay đổi| C
    J -->|Có chỗ được giải phóng| G
```

Nhánh kiểm tra lại không tự xóa lần đăng ký đã xác nhận. Nếu thay đổi làm nhóm đang học thiếu năng lực, chuyển sang quy trình khắc phục ở mục 9; chỉ tiếp tục nhận người khi phương án đã được kiểm chứng lại.

## 8. Tranh suất cuối, giữ chỗ và danh sách chờ

Giả sử lớp MMT-01 đang có 47 lần đăng ký được xác nhận: N1 có 15 người, N2 và N3 đều có 16 người. Cả chỉ tiêu lớp và N1 chỉ còn một chỗ.

Hai sinh viên A và B đồng thời chọn N1:

1. Cả hai có thể nhìn thấy một chỗ trên màn hình.
2. Mỗi yêu cầu được kiểm tra điều kiện học, lịch và chỗ khả dụng.
3. Tại lúc xác nhận, hệ thống phải bảo đảm chỉ một yêu cầu chiếm được chỗ còn lại của cả lớp và nhóm.
4. Người còn lại nhận kết quả hết chỗ hoặc vào danh sách chờ, không được tạo lần đăng ký hoạt động thứ 49.

Kiểm tra trước khi xác nhận không đủ nếu sau đó tài nguyên bị đổi hoặc yêu cầu khác đã lấy chỗ. Kết quả xác nhận phải bảo vệ đồng thời các điều kiện liên quan, kể cả khi có yêu cầu lặp do người học bấm lại.

### Quy tắc giữ chỗ

Nếu chính sách cho giữ chỗ tạm, cần quy định:

- Trạng thái nào tính vào chỗ đã dùng: xác nhận, giữ chỗ còn hạn, hay trạng thái khác.
- Thời hạn giữ và điều kiện kết thúc.
- Một người có được giữ nhiều nhóm cùng học phần hay không.
- Hết hạn thì trả chỗ một lần, kể cả có yêu cầu xử lý lặp.
- Trước khi chuyển sang xác nhận, có phải kiểm tra lại điều kiện và phiên bản lịch hay không.

Ví dụ công thức “chỉ tiêu trừ số đăng ký xác nhận” sẽ sai nếu một chỗ đang được giữ hợp lệ nhưng không được trừ.

### Quy tắc danh sách chờ

Danh sách chờ không phải danh sách người đã có quyền vào phòng. Cần tách trạng thái chờ lớp và chờ một nhóm cụ thể.

Khi có chỗ:

- Chọn người theo tiêu chí ưu tiên của phiên bản chính sách áp dụng.
- Kiểm tra lại điều kiện tiên quyết, lịch và khả năng tham gia nhóm.
- Nếu cần người học nhận lời, đặt hạn phản hồi và xác định chỗ có được giữ trong thời gian đó.
- Chỉ cập nhật thành đăng ký/phân nhóm được xác nhận khi hoàn tất điều kiện.

Không tự chọn “ai bấm trước” nếu cơ sở quy định ưu tiên theo khóa, nhu cầu tốt nghiệp hoặc tiêu chí khác. Việc ưu tiên cũng không cho phép vượt giới hạn tài nguyên của buổi.

## 9. Xử lý thay đổi mà không làm mất quyền học

### 9.1. Thiết bị hỏng sau khi đã chốt nhóm

Giả sử trước tuần 7, LAB-M1 có thêm ba trạm không hoạt động. Từ 10 trạm khả dụng còn bảy trạm, giới hạn thiết bị còn `7 × 2 = 14` người.

N1 đã có 16 người, cần tám trạm. Kết luận đúng là **buổi học của N1 đang thiếu năng lực phục vụ hai người**, không phải danh sách đăng ký tự động mất hai người.

Các phương án có thể trình duyệt:

| Phương án | Điều phải chứng minh trước khi chọn |
| --- | --- |
| Chuyển phòng tương đương | Đủ cấu hình, trạm, nhân sự, lịch và điều kiện tiếp cận |
| Bổ sung trạm đạt yêu cầu | Đã xác nhận hoạt động, đủ không gian cho cấu hình mới và được phép sử dụng |
| Dời buổi | Không gây trùng lịch mới; bảo đảm thời lượng và mốc học vụ |
| Chia buổi thành hai nhóm nhỏ | Mỗi người vẫn nhận đủ 120 phút; có thêm thời gian phòng và hướng dẫn phù hợp |

Không giải quyết bằng cách ghép ba người vào trạm tối đa hai người, tăng định mức người hướng dẫn, hoặc cho hai sinh viên “chỉ xem buổi này” khi yêu cầu bắt buộc mỗi người thực hành đầy đủ.

Trong khi chưa có phương án được duyệt, đánh dấu buổi có vấn đề và chặn các xác nhận mới làm tăng thiếu hụt. Nếu sắp đến buổi mà chưa khắc phục, dùng quy trình hoãn/đổi lịch của cơ sở thay vì tiếp tục coi lịch là khả thi.

### 9.2. Vắng trợ giảng

Nếu chỉ còn một người đủ điều kiện, định mức là năm nhóm thao tác, tương đương tối đa 10 người trong cấu hình hai người/trạm. Còn nhiều thiết bị cũng không bù được thiếu hướng dẫn.

Một người thay thế chỉ được tính khi đáp ứng điều kiện hướng dẫn và đã được phân công cho buổi đó. Tên có trong danh bạ nhân sự không đồng nghĩa đã sẵn sàng nhận buổi.

### 9.3. Chuyển nhóm sau công bố

Chuyển từ N1 sang N2 phải kiểm tra:

- N2 còn chỗ thực sự và mọi buổi còn lại đều đáp ứng.
- Không xung đột lịch của người học.
- Người học đã hoàn thành những buổi nào; N1 và N2 đang ở cùng tiến độ hay không.
- Ngày bắt đầu hiệu lực và cách bảo toàn điểm danh/kết quả thực hành đã có.

Giữ lịch sử phân nhóm. Không xóa điểm danh đã diễn ra ở N1 chỉ vì nhóm hiện tại đổi thành N2.

Nếu hai sinh viên đổi chéo nhóm đang đủ chỉ tiêu, cần xử lý như một lần đổi phối hợp: cả hai hoàn tất hoặc cả hai giữ nguyên. Không để người đầu mất chỗ còn người thứ hai đổi thất bại.

## 10. Liên hệ với học lại, phúc khảo và công nhận tín chỉ

Những nghiệp vụ này có thể thay đổi nhu cầu thực hành, nhưng không được gộp vào việc tăng giảm chỗ một cách tự động.

| Sự kiện | Cách xử lý liên quan đến thực hành |
| --- | --- |
| Đăng ký học lại | Tạo/xác nhận lần đăng ký theo chính sách; kiểm tra chương trình áp dụng và chỗ nhóm phù hợp, không tái dùng chỗ của lần học trước |
| Có quyết định công nhận tín chỉ | Đọc đúng phạm vi được công nhận: toàn học phần hay một thành phần; chỉ bỏ nhu cầu nhóm khi quyết định và chính sách cho phép |
| Có kết quả phúc khảo | Cập nhật kết quả theo thẩm quyền; đánh giá lại điều kiện học nếu liên quan, không tự tạo lần thi hoặc hủy chỗ thực hành |
| Chuyển từ chưa đạt sang đạt tiên quyết | Có thể làm người học đủ điều kiện đăng ký, nhưng vẫn phải có chỗ và không trùng lịch |
| Thi lại theo quy định | Là nghiệp vụ của lần thi; chỉ phát sinh nhu cầu học thực hành lại nếu có quy định/quyết định tương ứng |
| Rút/hủy đăng ký | Giải phóng các chỗ theo trạng thái và thời điểm có hiệu lực; giữ lịch sử học đã diễn ra |

Một thông báo điểm dự kiến hoặc yêu cầu phúc khảo đang chờ xử lý không tương đương quyết định đã có hiệu lực. Không giải phóng hoặc chiếm chỗ chỉ dựa trên giả định về kết quả tương lai.

Lịch thi thực hành có thể dùng cùng phòng và thiết bị nhưng có định mức, quyền tham dự và nhân sự riêng. Khi đặt phòng vẫn kiểm tra xung đột tài nguyên với lịch học; không sao chép máy móc sức chứa nhóm học thành sức chứa ca thi.

## 11. Dữ liệu cần lưu để giải thích được quyết định

| Nhóm dữ liệu | Nội dung nghiệp vụ tối thiểu |
| --- | --- |
| Định danh học vụ | Cơ sở, chương trình áp dụng cho khóa, học phần, lớp học phần, kỳ học |
| Yêu cầu hoạt động | Phiên bản đề cương, thời lượng, số buổi, khả năng thiết bị bắt buộc, giới hạn người/trạm |
| Chính sách áp dụng | Mã/phiên bản, kỳ hiệu lực, định mức hướng dẫn, quy tắc giữ phòng, duyệt và ngoại lệ |
| Nhóm thực hành | Mã nhóm, lớp cha, chỉ tiêu công bố, trạng thái, tập buổi cần tham gia |
| Phân nhóm người học | Lần đăng ký, nhóm, ngày hiệu lực, ngày kết thúc, lịch sử chuyển, quyết định miễn/công nhận nếu có |
| Buổi thực tế | Ngày, giờ học, khoảng giữ tài nguyên, phòng, nội dung, phiên bản lịch, trạng thái |
| Năng lực phòng | Cấu hình theo thời điểm, chỗ học, trạm tương thích khả dụng, các tài nguyên chia sẻ |
| Hướng dẫn | Người, quyền chuyên môn, phân công buổi, số nhóm thao tác được phụ trách, khả dụng |
| Kiểm tra khả thi | Giới hạn theo từng chiều, giới hạn thấp nhất, số người đã phân, lý do đạt/không đạt |
| Chỗ và danh sách chờ | Trạng thái giữ/xác nhận, hạn giữ, tiêu chí ưu tiên, lần kiểm tra lại, kết quả mời nhận chỗ |
| Thay đổi | Lý do, phạm vi ảnh hưởng, người duyệt, lịch cũ/mới, thông báo và phản hồi cần thiết |

Sức chứa không nên là một số cố định duy nhất trên hồ sơ phòng. Cần biết cấu hình và khoảng thời gian mà con số có hiệu lực.

Ví dụ kết quả giải thích được:

> Buổi N1 tuần 7 có 16 người, cần tám trạm. LAB-M1 còn bảy trạm phù hợp trong khung giờ đã đặt nên giới hạn thiết bị là 14 người. Chưa đủ điều kiện duyệt lại buổi; đang chờ phương án thay phòng.

Thông báo này có thể dùng để quyết định xử lý. Thông báo “phòng không hợp lệ” không cho biết thiếu thiết bị, nhân sự, thời gian hay chỉ tiêu.

Hồ sơ lịch sử cần giữ được dữ liệu đã dùng khi duyệt. Khi thiết bị hỏng hôm nay, không sửa lịch sử để mọi buổi đã học trước đó đều có vẻ thiếu trạm.

## 12. Bộ tình huống nghiệm thu nghiệp vụ

Các kết quả dưới đây áp dụng cho dữ kiện Minh Sơn đã khai báo, không phải quy định mặc định cho cơ sở khác.

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| N1 có 16 người, 10 trạm phù hợp, hai người hướng dẫn đủ điều kiện | Đủ giới hạn tài nguyên của buổi; vẫn phải qua các kiểm tra lịch và phê duyệt khác |
| Một phương án nhóm 19 người được duyệt chỉ tiêu, có chín trạm hai người/trạm | Từ chối phương án: cần 10 trạm, không làm tròn xuống |
| Còn 10 trạm nhưng chỉ một người hướng dẫn đủ điều kiện cho nhóm 16 người | Không đạt giới hạn hướng dẫn: cần tám nhóm thao tác, chỉ phụ trách được năm |
| Phòng thay thế nhiều ghế hơn nhưng không có cấu hình bắt buộc | Không chấp nhận là phòng tương đương |
| N2 bắt đầu 10:15 trong lịch mẫu | Phát hiện khoảng giữ phòng chồng lên N1, dù giờ học hai nhóm không chồng |
| Một buổi trong chuỗi 12 buổi chỉ còn bảy trạm cho nhóm 16 người | Không đánh dấu toàn lịch khả thi; ghi đúng buổi cần xử lý |
| Ngày nghỉ làm mẫu lặp chỉ còn 11 buổi | Yêu cầu phương án bù đủ số buổi/thời lượng của từng người |
| Một người học còn chỗ N2 nhưng trùng học phần khác | Không xác nhận phân nhóm đó chỉ vì N2 còn chỗ |
| Hai yêu cầu cùng lấy suất cuối của lớp và N1 | Chỉ một kết quả xác nhận; kết quả còn lại không chiếm thêm chỗ |
| Gửi lại cùng yêu cầu xác nhận đã thành công | Không tạo thêm lần đăng ký hoặc chiếm chỗ nhóm lần thứ hai |
| Chỗ đang giữ còn hạn, chưa chuyển xác nhận | Đếm theo quy tắc giữ chỗ; không chào cùng chỗ cho người khác nếu đang được bảo vệ |
| Người đầu danh sách chờ không còn đáp ứng lịch sau một lần đổi phòng | Kiểm tra lại, xử lý theo chính sách chờ; không tự xác nhận bất chấp xung đột |
| Hỏng trạm sau khi nhóm đã đủ 16 người | Giữ hồ sơ đăng ký, ghi thiếu năng lực, chặn tăng thiếu hụt và lập phương án khắc phục |
| Chuyển nhóm giữa kỳ | Bảo toàn điểm danh đã có, kiểm tra tiến độ và ghi ngày hiệu lực nhóm mới |
| Phúc khảo làm đủ điều kiện tiên quyết nhưng lớp hết chỗ | Không vượt chỉ tiêu; xử lý đăng ký/danh sách chờ theo chính sách |
| Có công nhận tín chỉ nhưng chưa rõ miễn phần thực hành hay toàn học phần | Không tự loại nhu cầu thực hành; chờ xác định đúng phạm vi quyết định |
| Nhóm đã có lịch học và một ca thi muốn dùng cùng phòng cùng giờ | Kiểm tra xung đột đặt tài nguyên; không bỏ qua vì hai loại lịch thuộc hai phân hệ |

Các điều kiện về năng lực bắt buộc không được vượt chỉ bằng một thao tác “bỏ qua cảnh báo”. Nếu cơ sở cho phép ngoại lệ đối với một quy tắc tổ chức, ngoại lệ phải có phạm vi, thẩm quyền, lý do và hiệu lực; vẫn phải chứng minh đáp ứng các điều kiện không được phép miễn.

## Sản phẩm mẫu: Hồ sơ đổi phòng cho N1 tuần 7

Đây là phần tiếp nối có bổ sung dữ kiện giả định của lớp `MMT-01` tại Minh Sơn, không phải một lớp mới. Áp dụng `CT-CNTT-K2027-v1`, kỳ `HK1-2027`, chính sách `QD-XEPTH-MS-2027.1`. N1 có 16 người đã xác nhận, đã học đủ sáu buổi; buổi tuần 7 yêu cầu 120 phút cùng cấu hình trạm mạng như mục 3. Trước buổi, LAB-M1 chỉ còn bảy trạm phù hợp nên không thể phục vụ đủ N1.

**Đầu vào bổ sung đã xác nhận:** Phòng LAB-M2 có 20 chỗ học, tám trạm tương thích hoạt động, cho phép tối đa hai người/trạm; khả năng bắt buộc và điều kiện tiếp cận đã được đơn vị học phần xác nhận tương đương. Hai người hướng dẫn cũ vẫn được phân công đủ điều kiện. LAB-M2 trống Thứ Hai tuần 7 trong khoảng 07:45–10:15, không có đặt chỗ ca thi hay lớp khác; việc đổi địa điểm đã được kiểm tra với lịch và khoảng di chuyển bắt buộc của cả 16 người. Các buổi tuần 8–12 đã được xác nhận vẫn khả thi tại LAB-M1 theo kế hoạch sửa thiết bị; nếu chưa có xác nhận này, hồ sơ chưa đủ để kết luận phần lịch còn lại đạt.

### Hồ sơ đầu ra hoàn chỉnh

| Thành phần | Nội dung chốt của hồ sơ `DC-N1-T7-01` |
| --- | --- |
| Phạm vi | Chỉ đổi phòng buổi N1 tuần 7; giữ lớp MMT-01, kỳ học và 16 lần đăng ký hiện tại |
| Lý do và đánh giá cũ | LAB-M1 còn bảy trạm; cần `ceil(16/2) = 8`, thiếu một trạm, tương đương năng lực phục vụ hai người |
| Phương án mới | LAB-M2; học 08:00–10:00, giữ phòng theo khoảng nửa mở 07:45–10:15; tám nhóm thao tác, mỗi nhóm hai người |
| Kiểm chứng sức chứa | `min(20, 2×8, 2×10, 24, 16) = 16`; đủ chỗ, trạm, hướng dẫn, giới hạn chính sách và chỉ tiêu N1 |
| Kiểm chứng lịch | Không trùng phòng/trạm, nhân sự, ca thi; cả 16 người đáp ứng lịch và di chuyển; tuần 8–12 đã kiểm chứng riêng |
| Thời lượng và lịch sử | Sáu buổi đã học giữ nguyên; buổi tuần 7 đủ 120 phút; năm buổi còn lại đủ 600 phút; tổng mỗi người vẫn là `720 + 120 + 600 = 1.440` phút |
| Duyệt và phiên bản | Đơn vị học phần xác nhận tương đương, bộ phận xếp lịch xác nhận khả dụng, người được phân quyền duyệt; phát hành phiên bản lịch minh họa `LICH-MMT01-v2` |
| Công bố và theo dõi | Thông báo đổi địa điểm cho N1 và người hướng dẫn; xác nhận thông báo đã được phát hành, theo dõi trường hợp cần hỗ trợ; buổi chuyển trạng thái từ chờ khắc phục sang đã duyệt/công bố theo quy trình của cơ sở |
| Liên kết dữ liệu | Giữ mã buổi tuần 7 và lịch sử phòng cũ/mới, liên kết hồ sơ điều chỉnh; giữ sáu buổi điểm danh và mọi phân nhóm còn hiệu lực, không tạo lần học/lần thi mới |

Trong ví dụ, hồ sơ chỉ đạt đầu ra “đã duyệt và công bố” sau khi các xác nhận đầu vào và ba vai trò duyệt đã hoàn tất; một đề xuất đang chờ duyệt chưa được coi là lịch mới có hiệu lực.

Hồ sơ này chỉ kết luận cho N1. Vì LAB-M1 còn phục vụ N2/N3, sự cố cũng phải được kiểm tra đối với từng buổi tuần 7 của hai nhóm đó và lập phương án riêng nếu thiếu trạm; công bố điều chỉnh N1 không có nghĩa toàn bộ lớp MMT-01 đã hết vấn đề.

### Ba lựa chọn thiết kế cần giải thích

1. **Kiểm tra theo buổi, không sửa sức chứa lịch sử của cả phòng:** Hỏng trạm chỉ được áp vào thời điểm bị ảnh hưởng; sáu buổi đã học vẫn giữ dữ kiện khi tổ chức.
2. **Giữ chỉ tiêu N1 là 16:** M2 đủ trạm cho 16 người, nhưng không vì đổi phòng mà được thêm người hoặc nâng chỉ tiêu MMT-01. Chỉ tiêu là một ràng buộc độc lập với thiết bị.
3. **Đổi tài nguyên, giữ quan hệ học vụ:** Người học vẫn thuộc cùng lớp, nhóm và lần đăng ký. Nhờ vậy điểm danh, thời lượng và kết quả thực hành không bị đứt lịch sử khi thay phòng.

### Nhánh ngoại lệ và tiêu chí chấp nhận

| Given – Dữ kiện | When – Sự kiện | Then – Kết quả nghiệp vụ |
| --- | --- | --- |
| Đủ toàn bộ dữ kiện M2 và xác nhận ở trên | Duyệt hồ sơ DC-N1-T7-01 | Công bố v2, 16 người vẫn có đủ buổi 120 phút; phiên bản trước được giữ để truy vết |
| M2 phát sinh đặt ca thi 09:00–11:00 trước lúc duyệt | Kiểm tra lại tài nguyên | Không duyệt v2 vì chồng khoảng giữ phòng; quay về chờ khắc phục, tìm phòng/khung giờ khác, không xóa hai người khỏi N1 |
| M2 chỉ còn bảy trạm trước buổi | Đánh giá lại khả thi | Đánh dấu thiếu năng lực và xử lý hoãn/đổi theo thẩm quyền; không ghép ba người/trạm hoặc giảm giờ của một phần danh sách |
| M2 trống đúng từ 07:45 và kết thúc trống đúng 10:15 | Kiểm tra khoảng nửa mở | Đạt về biên thời gian của phòng nếu các đặt chỗ liền kề không giao nhau; vẫn phải qua các điều kiện chuyên môn và lịch cá nhân |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Lấy 24 ghế làm chỉ tiêu nhóm dù chỉ có bảy trạm | Bỏ qua năng lực chuyên dụng; nhóm 16 người thiếu một trạm hai người | Quy đổi từng chiều; với bảy trạm thì giới hạn thiết bị là 14 người, lập phương án khắc phục thay vì nhận thêm |
| Tính 19 người chỉ cần chín trạm hai người | Làm tròn xuống khiến một người không có trạm | Dùng `ceil(19/2) = 10`; ghi rõ cho phép nhóm lẻ theo chính sách |
| Cộng trợ giảng vắng vào định mức hướng dẫn | Dùng danh sách nhân sự thay phân công khả dụng; buổi 16 người vượt năm nhóm thao tác mà một người có thể phụ trách | Chỉ đếm người đủ điều kiện và được phân công thực tế; cần người thay được xác nhận hoặc đổi phương án |
| Kiểm tra giờ học nhưng bỏ khoảng chuẩn bị và bàn giao | Hai nhóm không trùng giờ đứng lớp vẫn cùng giữ phòng | Sai: N2 học 10:15 là hợp lệ. Đúng: khoảng giữ N2 từ 10:00 chồng N1; khung 10:30 chỉ đạt nếu các điều kiện khác cũng đạt |
| Chốt chỉ tiêu theo buổi đầu hoặc lấy sức chứa trung bình | Một tuần bảo trì có thể không phục vụ đủ nhóm đã nhận | Duyệt từng buổi thực tế, chỉ rõ buổi thiếu và không công bố toàn lịch khả thi khi còn buổi chưa giải quyết |
| Tách 19 người thành hai lượt 60 phút để “đủ phòng” | Nhầm thời gian chiếm phòng với thời lượng được học của từng người | Bố trí mỗi lượt đủ 120 phút và kiểm tra thêm phòng, nhân sự, lịch cá nhân; không tính thời gian chờ là giờ thực hành |
| Kiểm tra còn một chỗ rồi xác nhận độc lập hai yêu cầu | Kết quả kiểm tra đã cũ lúc ghi nhận; lớp hoặc nhóm vượt chỉ tiêu | Xác nhận chỗ lớp và nhóm như một kết quả thống nhất, kiểm tra lại tại điểm xác nhận và trả cùng kết quả khi gửi lặp |
| Tự hủy chỗ vì đang phúc khảo hoặc có tin sẽ được công nhận tín chỉ | Đồng nhất dự kiến với quyết định có hiệu lực; có thể làm người học mất chỗ hợp lệ | Chỉ điều chỉnh nhu cầu khi quyết định được phê duyệt, rõ phạm vi miễn và thời điểm hiệu lực; giữ lịch sử lần đăng ký |

## Bài thực hành

Trừ quy tắc được bổ sung riêng trong từng đề, các bài dùng bối cảnh Minh Sơn, kỳ `HK1-2027`, chương trình `CT-CNTT-K2027-v1` và chính sách `QD-XEPTH-MS-2027.1` của mục 3. Người học khác khóa phải xét chương trình áp dụng của chính mình như dữ kiện Bài 3; các tình huống không cộng dồn số người hoặc sự cố.

### Bài 1. Kiểm tra năng lực và thời lượng

Đây là tình huống độc lập, không cộng số người với lớp 48 người ở các phần trên.

Cơ sở Minh Sơn mở lớp `MMT-02` cho 37 người trong cùng kỳ, áp dụng cùng chương trình và chính sách minh họa. Phương án đã được duyệt chỉ tiêu là:

- Nhóm P có 19 người, nhóm Q có 18 người.
- Mỗi người phải học một buổi 120 phút đang xét.
- Mỗi trạm tối đa hai người, được phép nhóm lẻ.
- Phòng có 24 chỗ học, 10 trạm phù hợp và hai người hướng dẫn đủ điều kiện.
- Chỉ tiêu công bố lần lượt là 19 và 18.

Xét từng nhánh độc lập:

1. Một trạm hỏng trước buổi, còn chín trạm.
2. Không hỏng trạm, nhưng trợ giảng vắng và chưa có người thay.
3. Có phòng khác với 20 chỗ và 10 trạm, nhưng thiếu một khả năng thiết bị bắt buộc của bài học.
4. Với nhánh 1, đề xuất chia nhóm P thành hai lượt 60 phút, mỗi lượt một phần danh sách, để giữ nguyên tổng thời gian đặt phòng 120 phút.

Hãy xác định:

- Nhóm nào còn đáp ứng tài nguyên trong từng nhánh?
- Cần bao nhiêu nhóm thao tác cho P và Q?
- Phương án ở nhánh 4 có bảo đảm quyền học không?
- Dữ liệu và phê duyệt nào cần có để chuyển sang một phương án khác?

### Bài 2. Kiểm tra biên lịch phòng

Tình huống độc lập tại Minh Sơn, cùng chính sách giữ phòng 15 phút trước/sau và khoảng nửa mở. Nhóm R có 16 người, học LAB-M1 Thứ Tư 08:00–10:00; nhóm S có 16 người đề xuất học 10:15–12:15 cùng phòng. Mỗi nhóm có đủ trạm, nhân sự độc lập đủ điều kiện; không có xung đột khác. Phòng có một ca thi đã giữ từ 13:00–15:00, không cộng thêm thời gian đệm cho đặt chỗ ca thi này.

**Yêu cầu đầu ra:** Lập bảng khoảng giữ của R, S theo đề xuất và sau điều chỉnh; chỉ ra phần giao nhau. Chọn giờ bắt đầu sớm nhất cho S với thời lượng 120 phút, đồng thời kết luận có xung đột với đặt chỗ ca thi hay không.

### Bài 3. Xác nhận suất cuối và danh sách chờ

Tình huống độc lập của `MMT-01`: đã xác nhận 47 người, N1 có 15, N2/N3 có 16; không có giữ chỗ tạm. Minh Sơn bổ sung quy tắc minh họa cho ca này: thứ tự xử lý xác nhận do hệ thống ghi nhận; danh sách chờ nhóm theo thời điểm vào chờ, không bảo đảm chỗ; khi mời phải kiểm tra lại điều kiện và lịch. A và B thuộc K2027, đều đạt tiên quyết của `CT-CNTT-K2027-v1`, không trùng lịch. Yêu cầu A được xử lý xác nhận trước B; A gửi lại cùng yêu cầu sau khi đã thành công. C học lại theo chương trình của khóa mình, chưa có kết quả tiên quyết hợp lệ, đang chờ phúc khảo nên chưa được xác nhận đủ điều kiện. C hỏi có thể nhận chỗ thay A nếu A rút không.

**Yêu cầu đầu ra:** Lập bảng kết quả cho A, B, yêu cầu lặp của A và C; ghi số người của lớp/N1 sau hai yêu cầu đầu. Nêu chuỗi xử lý khi A rút có hiệu lực, B đã vào chờ nhưng phát sinh trùng lịch trước lúc được mời. Không tự đặt kết quả phúc khảo của C.

### Bài 4. Thiết kế phương án khắc phục giữa kỳ

Tình huống độc lập: nhóm T có 16 người đã xác nhận, cần học một buổi 120 phút tuần 9 tại Minh Sơn; đã hoàn thành các buổi trước. Phòng cũ chỉ còn bảy trạm. Có hai lựa chọn:

- Phòng U: 20 chỗ, tám trạm tương đương đã xác nhận, hai người hướng dẫn đủ điều kiện; trống 07:45–10:15, nhưng hai người học bị trùng lịch bắt buộc nếu học 08:00–10:00 tại U, nên phương án này không phục vụ trọn nhóm.
- Phòng V: 16 chỗ, năm trạm tương đương, hai người hướng dẫn đủ điều kiện trống từ 07:45–12:45; được cơ sở cho chia T thành T-a/T-b, mỗi nhóm tám người, học lần lượt 08:00–10:00 và 10:30–12:30. Cả 16 người được xác nhận phù hợp lịch/di chuyển ở phân bổ này, không có tài nguyên khác đặt trùng. Chỉ tiêu mới của từng nhóm con là tám, giới hạn chính sách vẫn tối đa 24.
- Một người có đơn xin công nhận tín chỉ đang chờ quyết định, vẫn có nghĩa vụ học; một người khác chỉ đăng ký lần thi lại, không có yêu cầu học lại thực hành theo chính sách được áp dụng cho người đó.

**Yêu cầu đầu ra:** Chọn hoặc từ chối từng phương án và tính năng lực của V cho từng lượt. Lập hồ sơ điều chỉnh ngắn gồm nhóm/người, khung giữ, thời lượng từng người, dữ liệu phải giữ, vai trò duyệt và công bố. Nêu cách xử lý hai hồ sơ học vụ mà không tự đổi số người đã xác nhận của T.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

- P cần `ceil(19/2) = 10` nhóm thao tác; Q cần `ceil(18/2) = 9`.
- Nhánh 1: chín trạm đáp ứng tối đa 18 người. P không đạt; Q đạt về thiết bị. Q vẫn cần kiểm tra các điều kiện khác, không mặc nhiên được duyệt toàn bộ.
- Nhánh 2: một người hướng dẫn phụ trách tối đa năm nhóm thao tác, tương đương 10 người. Cả P và Q không đạt dù đủ trạm.
- Nhánh 3: phòng không đáp ứng năng lực bắt buộc nên chưa thể thay thế, dù số chỗ và số trạm đủ.
- Nhánh 4: mỗi người chỉ có 60 phút, thiếu 60 phút so với yêu cầu 120 phút. Tổng thời gian phòng bằng 120 phút không đồng nghĩa mỗi người được học đủ.
- Nếu chia P thành hai lượt 120 phút, cần bố trí đủ hai khung phòng, tài nguyên và hướng dẫn, kiểm tra lịch của từng người, tiến độ nội dung và phê duyệt thay đổi. Nếu dùng phòng khác, phải có xác nhận tương đương chuyên môn và khả dụng theo thời gian.

**Bài 2.** R giữ `[07:45, 10:15)`. S đề xuất giữ `[10:00, 12:30)`, giao R tại `[10:00, 10:15)` nên không đạt. S sớm nhất học 10:30–12:30, giữ `[10:15, 12:45)`; chạm R tại 10:15 nhưng không giao. Khoảng này kết thúc trước đặt ca thi `[13:00, 15:00)` nên không xung đột ca thi. Đây là kết luận theo các giả định nhân sự/lịch cá nhân đã cho, không chỉ theo giờ học.

**Bài 3.**

| Yêu cầu | Kết quả và lý do |
| --- | --- |
| A | Xác nhận chỗ lớp và N1 cùng một lần đăng ký; sau đó lớp 48, N1 16 |
| B | Hết chỗ, không xác nhận; nếu chấp nhận vào chờ thì chỉ tạo trạng thái chờ theo quy tắc đã cho, lớp vẫn 48, N1 vẫn 16 |
| A gửi lại cùng yêu cầu | Trả kết quả đã thành công, không tăng số người hay tạo thêm lần đăng ký vì không phải nhu cầu mới |
| C | Chưa đủ điều kiện để xác nhận; tra chương trình khóa của C và kết quả có hiệu lực, không lấy chương trình K2027 hoặc kết quả phúc khảo tương lai làm căn cứ thay thế |

Khi A rút có hiệu lực, giải phóng chỗ một lần theo chính sách: lớp còn 47, N1 15. Kiểm tra lại B trước khi mời/xác nhận; B đang trùng lịch nên không được tự động nhận chỗ. Áp dụng quy tắc chờ của cơ sở để xử lý B và xét người tiếp theo đủ điều kiện; đề chưa cho quy tắc bỏ qua hay giữ thứ tự nên phải yêu cầu làm rõ trước khi quyết định tình trạng hàng chờ của B. Không nhường thẳng cho C nếu C chưa có kết quả hợp lệ. Có chỗ và đạt tiên quyết là hai điều kiện riêng.

**Bài 4.** U đủ thiết bị nhưng bị loại với phương án cho cả T vì hai người trùng lịch. V đáp ứng từng lượt: tám người cần bốn trạm; giới hạn nhận của mỗi nhóm con là `min(16, 2×5, 2×10, 24, 8) = 8`. T-a giữ `[07:45, 10:15)`, T-b giữ `[10:15, 12:45)`, không giao và nằm trọn khoảng phòng/nhân sự khả dụng. Mỗi người chỉ thuộc một lượt đủ 120 phút; tổng dùng phòng dài hơn không phải lý do tăng thời lượng học của mỗi người.

Hồ sơ phải có danh sách tám người/lượt gắn lần đăng ký cũ, buổi tuần 9 và nội dung tương đương, ngày hiệu lực, phân công hướng dẫn, xác nhận lịch cá nhân, mã chính sách và phiên bản lịch. Đơn vị học phần duyệt tương đương/chia nhóm, bộ phận xếp lịch xác nhận tài nguyên, người được phân quyền duyệt trước khi công bố; thông báo cho đúng người học và nhân sự. Bảo toàn điểm danh/kết quả các buổi trước và lịch sử T sang nhóm con, không tạo lần đăng ký mới. Đơn công nhận đang chờ chưa miễn nghĩa vụ nên vẫn tính người đó trong 16; người chỉ thi lại không tự phát sinh chỗ thực hành, không cộng thành người thứ 17. Chỉ điều chỉnh sau khi có quyết định đúng phạm vi và hiệu lực.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “phòng đủ trạm” chưa chứng minh “nhóm được nhận thêm người”?
2. Nhóm thực hành và nhóm thao tác khác nhau thế nào khi ghi chỉ tiêu và định mức hướng dẫn?
3. Vì sao không dùng trung bình sức chứa các buổi để duyệt một nhóm cố định?
4. Khi chuyển người học giữa hai nhóm cùng lớp, có phải tạo lần đăng ký mới hoặc lần thi mới không? Vì sao?
5. Một người đứng đầu danh sách chờ có quyền vào phòng ngay khi thấy số chỗ trống tăng không?
6. Quyết định công nhận toàn học phần và quyết định chỉ công nhận một thành phần khác nhau thế nào đối với nhu cầu thực hành?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Còn các ràng buộc khác như chỉ tiêu công bố, giới hạn lớp, hướng dẫn, chính sách, lịch cá nhân và các buổi còn lại. Chỉ một chiều còn dư không cho phép tự nâng chỉ tiêu.
2. Nhóm thực hành là tập người được phân vào các buổi, còn nhóm thao tác cùng dùng một trạm trong buổi. Định mức năm nhóm thao tác/người hướng dẫn không có nghĩa một người hướng dẫn được phụ trách năm nhóm thực hành 16 người.
3. Mỗi người cần được phục vụ tại từng buổi bắt buộc. Dư trạm tuần trước không bù được thiếu trạm tuần sau nếu chưa có phương án học bù/luân phiên hợp lệ và đủ thời lượng.
4. Thông thường chỉ đổi phân công nhóm gắn cùng lần đăng ký, ghi hiệu lực và giữ điểm danh. Lần thi là hồ sơ đánh giá riêng; việc đổi nhóm không tự sinh lần học hay lần thi, trừ trường hợp có quy định nghiệp vụ riêng được xác định rõ.
5. Không. Danh sách chờ chưa cấp chỗ; phải được chọn theo chính sách, kiểm tra lại điều kiện/lịch và hoàn tất xác nhận hoặc nhận lời theo quy trình áp dụng.
6. Phải đọc phạm vi quyết định cùng chính sách của người học. Công nhận toàn học phần có thể làm không còn nghĩa vụ tham gia nhóm theo quyết định hiệu lực; công nhận một thành phần không mặc nhiên miễn phần thực hành còn lại. Không giải phóng chỗ khi hồ sơ chỉ đang chờ quyết định.

</details>

## Checklist nghiệm thu

- [ ] Ghi đủ cơ sở đào tạo, chương trình áp dụng cho khóa, kỳ học và phiên bản chính sách có hiệu lực của phương án.
- [ ] Tách rõ chỉ tiêu lớp, nhóm thực hành, nhóm thao tác, lần đăng ký và lần thi; không đếm trùng người ở các thành phần.
- [ ] Xác nhận loại trạm và khả năng bắt buộc, loại trừ trạm hỏng/không tương thích hoặc đang được dùng bởi nhóm khác.
- [ ] Tính số nhóm thao tác bằng quy tắc làm tròn đúng và đối chiếu đủ không gian, thiết bị, hướng dẫn, chính sách, chỉ tiêu.
- [ ] Kiểm chứng mọi buổi thực tế, bao gồm ngày nghỉ/buổi bù; không duyệt chỉ từ lịch mẫu hoặc sức chứa trung bình.
- [ ] Kiểm tra khoảng giữ tài nguyên có thời gian chuẩn bị/bàn giao và quy ước biên; xét cả ca thi cùng dùng phòng.
- [ ] Kiểm tra phân công và quyền hướng dẫn thực tế, lịch từng người học và khoảng di chuyển bắt buộc khi đổi địa điểm.
- [ ] Bảo vệ suất cuối đồng thời ở lớp và nhóm, đếm giữ chỗ còn hạn đúng chính sách và không chiếm chỗ lần hai khi gửi lặp.
- [ ] Kiểm tra lại người trong danh sách chờ trước xác nhận, không coi trạng thái chờ là quyền tham dự buổi.
- [ ] Với phương án chia/đổi buổi, chứng minh từng người đủ thời lượng; lưu duyệt, phiên bản, phạm vi thay đổi và việc công bố.
- [ ] Giữ lịch sử đăng ký, phân nhóm, điểm danh khi giảm năng lực; chỉ điều chỉnh nghĩa vụ do học lại/phúc khảo/công nhận khi có căn cứ đúng phạm vi, hiệu lực.

## 14. Điểm cần nhớ

Một phương án thực hành đạt yêu cầu khi **đúng người, đúng nhóm, đủ năng lực chuyên dụng và đủ thời lượng trong từng buổi**.

Khi phân tích, luôn hỏi:

1. Con số đang nói về người học, nhóm thực hành, nhóm thao tác hay trạm?
2. Giới hạn nào đang chi phối: phòng, thiết bị, hướng dẫn, chính sách hay chỉ tiêu công bố?
3. Kết luận đúng cho mọi buổi hay mới đúng cho mẫu lịch?
4. Quyết định dựa trên chương trình của khóa và phiên bản chính sách nào?
5. Nếu tài nguyên thay đổi, phương án nào bảo toàn quyền học mà không tự ý xóa đăng ký hoặc vượt giới hạn?

Trả lời được năm câu hỏi này sẽ tránh những lịch có vẻ đủ ghế nhưng không thể tổ chức đào tạo thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khung tổ chức đào tạo và bảo đảm nguồn lực; không nguồn nào được dùng để suy ra rằng mọi cơ sở có cùng định mức hai người/trạm hay năm nhóm thao tác/người hướng dẫn. Khi triển khai, phải kiểm tra văn bản áp dụng tại cơ sở và phiên bản hiệu lực, cùng đề cương và hồ sơ thiết bị được phê duyệt.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**. Tra phần kế hoạch và tổ chức giảng dạy, tổ chức đăng ký học tập để đặt lịch thực hành và quyền đăng ký trong đúng khung học vụ; tìm văn bản và sửa đổi áp dụng tại [cổng Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo trình độ giáo dục đại học**. Tra yêu cầu về điều kiện thực hiện chương trình, cơ sở vật chất và công nghệ để xác định nguồn lực phục vụ hoạt động thực hành, thay vì chỉ căn cứ số ghế; tra cứu tại [cổng Bộ GDĐT](https://moet.gov.vn/).
3. **ASEAN University Network, Guide to AUN-QA Assessment at Programme Level, Version 4.0, Criterion 7: Facilities and Infrastructure**. Tra tiêu chí về phòng thí nghiệm, thiết bị, khả năng đáp ứng và quản lý nguồn lực hỗ trợ dạy học; tìm bản hướng dẫn chính thức tại [AUN Secretariat](https://www.aunsec.org/).

