# Nghiệm thu sinh viên được bổ sung sau khi đã chốt danh sách thi

> **Trọng tâm bài học:** Nghiệm thu việc bổ sung sau chốt phải chứng minh sinh viên có đúng quyền dự thi, được phân đúng chỗ và xuất hiện trong đúng phiên bản danh sách có hiệu lực. **Nguyên tắc cốt lõi:** Chỉ kết luận đạt khi căn cứ học vụ, quyết định, lần đăng ký, lần thi và việc bàn giao đều đối soát được; thêm tên vào một bản in chưa đủ tạo quyền dự thi.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi xác định hồ sơ bổ sung.
- Xây dựng tiêu chí chấp nhận dựa trên chương trình của khóa, phiên bản chính sách, thẩm quyền và hạn phát hành.
- Kiểm chứng chống trùng, trùng lịch và tranh chỗ thi cuối cùng bằng kết quả nghiệp vụ quan sát được.
- Đối soát danh sách gốc, bản bổ sung, phân phòng và liên kết lần thi để phát hiện sai lệch dù tổng số người vẫn đúng.
- Phân loại lỗi phát hành và lỗi bàn giao, đề xuất xử lý không làm mất lịch sử hoặc nhân đôi quyền dự thi.

## 1. Bài toán cần nghiệm thu

Chốt danh sách thi tạo ra một mốc có trách nhiệm: nhà trường biết ai được dự thi, ở phòng nào, trong ca nào và theo căn cứ nào. Tuy nhiên, sau mốc chốt có thể xuất hiện hồ sơ hợp lệ chưa có trong danh sách, chẳng hạn điểm chuyên cần được sửa đúng sau đối soát hoặc một quyết định xử lý học vụ được ban hành muộn.

Nghiệm thu chức năng bổ sung không chỉ kiểm tra rằng “thêm được một dòng sinh viên”. Cần chứng minh đồng thời:

- Sinh viên thực sự có quyền dự đúng lần thi của đúng lần đăng ký.
- Quyết định bổ sung đúng thẩm quyền, trong thời hạn và đúng phiên bản chính sách.
- Việc thêm người không gây trùng lịch, trùng lượt dự thi hoặc vượt sức chứa.
- Danh sách đã chốt còn được truy nguyên; phòng thi, giám thị và nơi nhập điểm nhận được bản có hiệu lực.
- Một yêu cầu gửi lại hoặc hai yêu cầu tranh suất cuối không tạo hai kết quả có hiệu lực trái nhau.

Đây là nội dung nghiệp vụ của **Kế hoạch thi** trong quản lý đào tạo. Bài tập tập trung vào quyền dự thi và sự nhất quán của danh sách, không trình bày lại quy trình BA cơ bản.

> Mọi mốc thời gian, điều kiện và thẩm quyền dưới đây là quy định giả lập của một cơ sở đào tạo. Không sử dụng chúng như quy định chung cho các trường hoặc như văn bản pháp luật.

## 2. Xác định đúng các đối tượng trước khi kiểm thử

| Đối tượng | Ý nghĩa trong tình huống bổ sung |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ CSDL101. Mã học phần không đủ để xác định quyền dự thi. |
| Lớp học phần | Lần mở giảng dạy cụ thể của học phần trong một kỳ, ví dụ CSDL101-261-01. |
| Kỳ học | Bối cảnh quản lý đào tạo, ví dụ HK1-2026-2027. Một học phần có thể mở trong nhiều kỳ. |
| Lần đăng ký | Hồ sơ một sinh viên đăng ký một lớp học phần, có mã, trạng thái và lịch sử riêng. Học lại tạo lần đăng ký khác, không ghi đè lần cũ. |
| Lần thi | Một lượt đánh giá gắn với lần đăng ký và cấu phần đánh giá cụ thể. Thi chính, thi bổ sung hoặc thi lại không được suy ra chỉ từ số lần sinh viên từng học môn đó. |
| Ca thi | Khoảng thời gian tổ chức một hoặc nhiều nhóm dự thi, có ngày, giờ bắt đầu, giờ kết thúc và địa điểm. |
| Danh sách thi | Tập các dòng được phép dự một lần thi trong phạm vi tổ chức xác định, kèm phân phòng và phiên bản phát hành. |
| Yêu cầu bổ sung | Hồ sơ xin thay đổi danh sách sau chốt, chưa tự tạo quyền dự thi. |
| Quyết định bổ sung | Kết quả phê duyệt có người chịu trách nhiệm, căn cứ và phạm vi; chưa đồng nghĩa đã bố trí được phòng. |

Một danh sách có thể gộp nhiều lớp học phần nếu kế hoạch thi cho phép, nhưng từng dòng vẫn phải chỉ rõ nguồn lần đăng ký. Không được ghép sinh viên vào một lớp khác chỉ vì hai lớp học cùng học phần.

Khóa chống trùng nghiệp vụ có thể được diễn đạt như sau:

```text
(cơ sở đào tạo, lần đăng ký, cấu phần đánh giá, lượt thi theo chính sách)
```

Khóa này ngăn một sinh viên được thêm hai lần vào cùng quyền dự thi, kể cả hai yêu cầu có mã khác nhau. Nó không có nghĩa cấm sinh viên có các lần thi khác hợp lệ ở các kỳ hoặc lần đăng ký khác.

## 3. Hồ sơ chính sách phải rõ trước khi nghiệm thu

Đối với một ca thi, người nghiệm thu cần xác định ít nhất:

1. Cơ sở đào tạo quản lý và đơn vị có quyền phê duyệt bổ sung.
2. Chương trình áp dụng cho khóa của sinh viên và các quyết định chuyển tiếp, nếu có.
3. Chính sách xét quyền dự thi, chính sách xử lý thay đổi sau chốt và quy tắc phân phòng.
4. Thời điểm có hiệu lực của từng phiên bản; căn cứ chọn phiên bản cho hồ sơ đang xử lý.
5. Thời hạn tiếp nhận, hạn phát hành bổ sung và cách xử lý sau hạn.
6. Các nơi bắt buộc nhận bản mới: bộ phận khảo thí, cán bộ coi thi, nơi quản lý điểm và các đầu mối liên quan.

Một bộ hồ sơ kiểm thử không nên chỉ lưu “đã đủ điều kiện”. Nó cần lưu căn cứ, thời điểm xét và mã phiên bản để giải thích kết quả sau này.

### Chính sách minh họa dùng trong bài

**Học viện Minh Giang** là cơ sở giả lập. Nhóm thi sử dụng:

| Hạng mục | Quy ước của tình huống |
|---|---|
| Chương trình | CT-CNTT-2025.1, áp dụng cho khóa 2025 |
| Học phần | CSDL101; chương trình này yêu cầu LT101 làm điều kiện tiên quyết khi đăng ký |
| Chính sách quyền dự thi | HV-MG/QT-DUTHI/2026.2 |
| Chính sách thay đổi sau chốt | HV-MG/QT-BOSUNG/2026.1 |
| Cách chọn chính sách | Nhóm thi được gán các phiên bản trên khi lập kế hoạch; thay thế phiên bản phải có quyết định chuyển tiếp được phê duyệt |
| Điều kiện hồ sơ | Lần đăng ký đã được chấp nhận hợp lệ, còn hiệu lực; đạt điều kiện đánh giá quá trình theo chính sách; không có quyết định đình chỉ dự thi đang hiệu lực |
| Thẩm quyền | Phòng đào tạo xác minh hồ sơ; trưởng bộ phận khảo thí hoặc người được ủy quyền hợp lệ duyệt bổ sung |
| Chốt danh sách gốc | 17:00 ngày 10/12/2026 |
| Hạn phát hành bổ sung thông thường | Trước 16:00 ngày 19/12/2026; đúng 16:00 trở đi không được phát hành theo luồng này |
| Ca thi | 08:00–09:30 ngày 20/12/2026 |
| Múi giờ | Asia/Ho_Chi_Minh cho toàn bộ các mốc trong bài |
| Trùng lịch | Cấm giao nhau về khoảng thời gian với lượt dự thi đang hiệu lực khác của cùng sinh viên; có thể nối tiếp tại cùng thời điểm kết thúc/bắt đầu trong bài tập này |
| Sức chứa | Tính theo số chỗ thi thực sự được phép sử dụng, không theo số ghế vật lý |
| Công bố | Sau khi danh sách mới có hiệu lực, phải phát hành bản bổ sung và lấy xác nhận từ các đầu mối bắt buộc trước khi bàn giao ca thi |

Chính sách giả lập này không có điều kiện nợ học phí độc lập. Không được tự thêm điều kiện “chưa nộp tiền thì không được thi”. Nếu cơ sở khác có điều kiện tài chính, phải đưa đúng căn cứ, phiên bản và ngoại lệ đã được duyệt vào bộ kiểm thử của cơ sở đó.

## 4. Luồng nghiệp vụ cần được nghiệm thu

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu bổ sung"] --> B["Xác minh đăng ký và chương trình của khóa"]
    B --> C{"Đủ căn cứ dự thi?"}
    C -->|Không| X["Từ chối hoặc chờ xác minh, lưu lý do"]
    C -->|Có| D["Người đúng thẩm quyền phê duyệt"]
    D --> E["Kiểm tra lại hạn, điều kiện, trùng lịch và chỗ"]
    E --> F{"Tất cả điều kiện còn đạt?"}
    F -->|Hết chỗ| W["Đã duyệt, chờ bố trí; chưa có hiệu lực"]
    F -->|Điều kiện khác không đạt| X
    F -->|Có| G["Xác lập quyền dự thi, chỗ và phiên bản mới nhất quán"]
    G --> H["Phân phối bản mới và theo dõi xác nhận"]
    H --> I{"Đầu mối bắt buộc đã xác nhận?"}
    I -->|Chưa| J["Cảnh báo và gửi lại, không thêm sinh viên lần nữa"]
    J --> H
    I -->|Rồi| K["Đủ bằng chứng bàn giao tổ chức thi"]
```

Nhánh hết chỗ chỉ áp dụng khi các điều kiện khác vẫn đạt; nếu đồng thời mất quyền dự thi thì phải xử lý theo căn cứ đó. Sơ đồ tách rõ việc xác lập danh sách với phân phối để lỗi nhận bản mới không làm phát sinh một lần bổ sung khác.

### 4.1. Tiếp nhận và xác minh

Người tiếp nhận phải chỉ rõ sinh viên, lần đăng ký, lần thi cần dự, nhóm thi, lý do bỏ sót và bằng chứng. Một đơn ghi “xin thi CSDL101” là chưa đủ để ra quyết định.

Các bước xác minh gồm:

- Đúng sinh viên và đúng cơ sở quản lý.
- Lần đăng ký thuộc lớp được nhóm thi tiếp nhận, đúng kỳ học.
- Hồ sơ đăng ký được chấp nhận theo chương trình của khóa hoặc theo ngoại lệ hợp lệ.
- Điều kiện dự thi đã đạt theo phiên bản chính sách được gán.
- Chưa có dòng dự thi đang hiệu lực cho cùng quyền dự thi.
- Không có quyết định thay thế, hủy đăng ký hoặc đình chỉ làm mất căn cứ.

Nếu điểm quá trình được sửa sau chốt, cần xem quyết định sửa và kết quả đã có hiệu lực. Ảnh chụp màn hình, lời xác nhận chưa được duyệt hoặc dữ liệu đang chờ xử lý không thay thế được căn cứ chính thức.

### 4.2. Phê duyệt không đồng nghĩa có chỗ thi

Một hồ sơ đủ điều kiện và đã được duyệt vẫn có thể chưa bố trí được chỗ. Trạng thái cần thể hiện rõ:

| Trạng thái yêu cầu | Ý nghĩa | Được xuất hiện trong danh sách dự thi có hiệu lực? |
|---|---|---|
| Tiếp nhận / chờ xác minh | Chưa có kết luận về điều kiện | Không |
| Chờ phê duyệt | Đã đủ hồ sơ, còn thiếu quyết định của người có thẩm quyền | Không |
| Đã duyệt, chờ bố trí | Có quyết định cho phép bổ sung nhưng chưa hoàn tất kiểm tra và phân phòng | Không |
| Có hiệu lực | Đã hoàn tất điều kiện tại thời điểm phát hành và ghi nhận vào phiên bản danh sách mới | Có |
| Từ chối | Không đáp ứng điều kiện hoặc quyết định không chấp thuận | Không |
| Hủy yêu cầu | Người có quyền rút/hủy hồ sơ trước khi có hiệu lực | Không |

Trạng thái gửi thông báo hoặc xác nhận nhận danh sách là một chiều theo dõi riêng. “Có hiệu lực” không tự chứng minh rằng mọi giám thị đã đọc bản mới.

### 4.3. Phát hành bổ sung là điểm quyết định

Ngay trước khi phát hành, hệ thống phải kiểm tra lại các dữ kiện có thể đã thay đổi:

- Còn trong hạn, quyền phê duyệt vẫn hợp lệ và quyết định chưa bị thu hồi.
- Lần đăng ký còn hiệu lực, điều kiện dự thi còn đạt.
- Không xuất hiện lịch thi xung đột mới.
- Vẫn còn chỗ thi hợp lệ.
- Chưa có kết quả bổ sung khác cho cùng quyền dự thi.

Trong một lần xác lập kết quả nghiệp vụ, phải bảo đảm cùng thành công hoặc cùng không thành công đối với:

1. Dòng dự thi có hiệu lực của sinh viên.
2. Chỗ được phân cho dòng đó.
3. Liên kết tới đúng lần thi; tạo mới hoặc dùng lại bản nháp phù hợp, không tạo trùng.
4. Phiên bản danh sách và bản thay đổi đi kèm.
5. Dấu vết quyết định, người thực hiện và bản ghi cần gửi tới các đầu mối liên quan.

Nếu không giữ được chỗ vì một yêu cầu khác đã lấy suất cuối, hồ sơ không được hiện “Có hiệu lực” trong khi không có phòng. Nó tiếp tục chờ bố trí hoặc được xử lý theo quyết định khác có thẩm quyền.

Không bắt buộc một giải pháp kỹ thuật cụ thể. Điều phải nghiệm thu là không thể quan sát một kết quả thành công chỉ có một phần các thành phần nghiệp vụ trên.

### 4.4. Giữ nguyên lịch sử sau chốt

Danh sách gốc đã chốt là một bằng chứng, không phải bản nháp để sửa âm thầm.

Ví dụ:

```text
EX-261-CSDL-A / v1: 39 sinh viên, chốt lúc 17:00 ngày 10/12/2026.
Quyết định QD-BS-011: duyệt thêm SV01 theo REG-011.
EX-261-CSDL-A / v2: 40 sinh viên, bổ sung SV01 vào P202/S20.
Bản thay đổi v1 -> v2: +1 dòng, không đổi 39 dòng còn lại.
```

Cơ sở có thể dùng phiên bản mới đầy đủ hoặc bản phụ lục bổ sung gắn với danh sách gốc. Dù chọn cách nào, người coi thi phải xác định được **một bộ danh sách có hiệu lực duy nhất**, không cộng tùy ý các bản in không rõ quan hệ.

Nếu phải loại sinh viên đã được bổ sung, cần quyết định và bản thay đổi tiếp theo. Không xóa lịch sử để làm như hồ sơ chưa từng tồn tại.

## 5. Những tiêu chí chấp nhận cốt lõi

| Mã | Tiêu chí nghiệp vụ có thể quan sát |
|---|---|
| AC01 | Yêu cầu xác định được đầy đủ sinh viên, kỳ học, lớp học phần, lần đăng ký, lần thi, nhóm thi và lý do bổ sung. |
| AC02 | Kết quả xét điều kiện dẫn được tới chương trình theo khóa, phiên bản chính sách và bằng chứng có hiệu lực; không dùng mặc định chương trình mới nhất. |
| AC03 | Chỉ người đúng thẩm quyền hoặc được ủy quyền đúng phạm vi/thời hạn mới duyệt; thao tác không đủ quyền không làm thay đổi kết quả. |
| AC04 | Hồ sơ mới chỉ được phát hành trước hạn theo chính sách giả lập; phê duyệt trước hạn không cho phép phát hành muộn. |
| AC05 | Cùng quyền dự thi chỉ có một dòng đang hiệu lực, kể cả yêu cầu gửi lại hoặc được gửi từ hai nguồn khác nhau. |
| AC06 | Kiểm tra lịch dùng khoảng thời gian đầy đủ và các lượt thi đang hiệu lực, không chỉ so mã ca hoặc giờ bắt đầu. |
| AC07 | Bổ sung không vượt sức chứa và không chiếm cùng một chỗ cho hai người; hai yêu cầu tranh suất cuối không cùng thành công. |
| AC08 | Khi phát hành thành công, dòng dự thi, phân phòng, liên kết lần thi và phiên bản danh sách nhất quán; khi thất bại không có quyền dự thi “mồ côi”. |
| AC09 | Danh sách gốc còn truy nguyên; bản mới chỉ rõ ai được thêm, ai quyết định, khi nào và vì căn cứ nào. |
| AC10 | Thông báo/gửi danh sách lỗi được nhận diện và gửi lại có kiểm soát; gửi lại không bổ sung sinh viên lần nữa. |
| AC11 | Nơi coi thi và nơi nhập điểm sử dụng đúng phiên bản; không từ chối nhập điểm chỉ vì sinh viên vắng ở v1 nhưng hợp lệ ở v2. |
| AC12 | Học lại, phúc khảo, công nhận tín chỉ và danh sách chờ không bị quy đổi sai thành một quyền dự thi mới. |
| AC13 | Thay đổi căn cứ giữa lúc duyệt và phát hành được phát hiện; kết quả và lý do xử lý được lưu để đối soát. |
| AC14 | Hủy hoặc điều chỉnh sau phát hành tạo lịch sử mới và thông tin thay thế; không âm thầm sửa danh sách đã bàn giao. |

Bằng chứng nghiệm thu không chỉ là thông báo “Thành công”. Cần đối chiếu được hồ sơ đăng ký, trạng thái yêu cầu, phòng/chỗ, lần thi, phiên bản danh sách, dấu vết phê duyệt và tình trạng phân phối.

## 6. Bộ dữ liệu thực hành

### 6.1. Trạng thái gốc

- Nhóm thi: **EX-261-CSDL-A**, học phần CSDL101.
- Kỳ học: **HK1-2026-2027**.
- Lớp được tiếp nhận: **CSDL101-261-01** và **CSDL101-261-02**.
- Mọi sinh viên trong bảng dưới thuộc khóa 2025 và dùng CT-CNTT-2025.1.
- Ca thi và các chính sách đúng như mục 3.
- Danh sách v1 có **39 dòng đang hiệu lực**. Các sinh viên SV01–SV06 dưới đây chưa có trong 39 dòng đó.
- P201 có sức chứa thi 20, đã phân đủ 20 chỗ.
- P202 có sức chứa thi 20, đã phân 19 chỗ; **P202/S20 là chỗ trống duy nhất**.
- Không có phòng dự phòng hoặc quyền tự tăng sức chứa trong bộ dữ liệu.
- Trừ khi ca kiểm thử nói khác, mọi quyết định cần thiết đã được ký đúng thẩm quyền và thao tác diễn ra lúc 10:00 ngày 18/12/2026.

### 6.2. Hồ sơ sinh viên

| Sinh viên | Hồ sơ trong kỳ hiện tại | Dữ kiện liên quan |
|---|---|---|
| SV01 | REG-011, lớp CSDL101-261-01, đang hiệu lực | Đã đạt LT101; điều kiện quá trình từng bị nhập thiếu, đã được sửa bằng quyết định có hiệu lực ngày 17/12; đủ điều kiện thi chính, không trùng lịch. |
| SV02 | REG-012, lớp CSDL101-261-02, đang hiệu lực | Đủ điều kiện thi chính, không trùng lịch; có quyết định cho phép bổ sung riêng. |
| SV03 | WAIT-013 trong danh sách chờ lớp CSDL101-261-01 | Chưa được nhận vào lớp và không có lần đăng ký đang hiệu lực; hồ sơ chưa được phép chuyển từ chờ sang đăng ký. |
| SV04 | REG-014, lớp CSDL101-261-02, đang hiệu lực | Học lại sau lần đăng ký REG-014-OLD đã kết thúc không đạt ở kỳ trước; đủ điều kiện thi chính cho REG-014, không trùng lịch. |
| SV05 | REG-015, lớp CSDL101-261-01, đang hiệu lực | Đủ điều kiện học vụ nhưng có lượt thi khác đang hiệu lực ngày 20/12, 08:45–10:15. |
| SV06 | REG-016 trước đây thuộc lớp CSDL101-261-01 | Quyết định công nhận tín chỉ tương đương đã có hiệu lực và quyết định hủy REG-016 đã hoàn tất ngày 17/12; tại thời điểm xét không còn lần đăng ký có hiệu lực cho nhóm thi. |

LT101 đã được kiểm tra đúng theo chương trình áp dụng khi chấp nhận REG-011, REG-012, REG-014 và REG-015; các lần đăng ký này không có tranh chấp tiên quyết chưa xử lý. Không suy từ dữ kiện đó rằng mọi khóa đều phải học LT101.

**Cách sử dụng dữ liệu:** mỗi ca độc lập bắt đầu lại từ v1 có 39 người, trừ ca ghi rõ bước tiếp theo. Không cộng kết quả của SV01, SV02 và SV04 thành 42 người trong một ca. Ca tranh suất cuối chủ động gửi hai yêu cầu trên cùng một trạng thái gốc.

## Sản phẩm mẫu: Biên bản nghiệm thu một hồ sơ từ tiếp nhận đến bàn giao

**Bối cảnh và đầu vào:** Học viện Minh Giang xử lý riêng SV01 lúc 10:00 ngày 18/12/2026 từ trạng thái v1 ở mục 6. Hồ sơ yêu cầu tham chiếu REG-011, lớp CSDL101-261-01, HK1-2026-2027, thi chính thuộc EX-261-CSDL-A; kèm quyết định sửa điều kiện quá trình đã có hiệu lực ngày 17/12. Chương trình CT-CNTT-2025.1 và hai phiên bản chính sách ở mục 3 là căn cứ xét. Không có yêu cầu khác giữ P202/S20 trong ca mẫu này.

**Trình tự:** phòng đào tạo xác minh hồ sơ nguồn, người có thẩm quyền duyệt QD-BS-011, hệ thống kiểm tra lại tại phát hành, xác lập v2 rồi phân phối cho khảo thí, coi thi và quản lý điểm. Người nghiệm thu thu bằng chứng của từng bước thay vì chỉ chụp thông báo thành công.

### Bộ đầu ra hoàn chỉnh cần bàn giao

| Thành phần biên bản | Kết quả đạt và bằng chứng phải đối chiếu |
|---|---|
| Phạm vi quyền dự thi | SV01 / REG-011 / đánh giá kết thúc học phần / lượt thi chính của REG-011; thuộc EX-261-CSDL-A, không liên kết sang đăng ký kỳ khác. |
| Căn cứ và phê duyệt | Lưu tham chiếu CT-CNTT-2025.1, HV-MG/QT-DUTHI/2026.2, HV-MG/QT-BOSUNG/2026.1, quyết định sửa điều kiện và QD-BS-011; có danh tính, thẩm quyền, thời điểm kiểm tra/phê duyệt. |
| Kiểm tra tại phát hành | REG-011 còn hiệu lực, đủ điều kiện, không đình chỉ, không xung đột, chưa có quyền dự thi trùng; trước hạn và P202/S20 còn trống. |
| Kết quả danh sách | v1 vẫn truy nguyên được với 39 dòng; v2 có 40 dòng, thêm đúng SV01, giữ nguyên định danh và phân chỗ của 39 dòng cũ. Bản thay đổi ghi v1 → v2, +1, thu hồi 0. |
| Kết quả phân phòng | P201 giữ 20/20; P202 từ 19/20 thành 20/20, SV01 ở S20. Có đúng một liên kết tới lượt thi chính tương ứng và một dòng dự thi đang hiệu lực. |
| Bàn giao tổ chức thi | Mỗi đầu mối bắt buộc nhận bản mang mã EX-261-CSDL-A/v2 hoặc phụ lục hợp lệ gắn v1; lưu trạng thái xác nhận. Bản cũ có chỉ dẫn đối chiếu bản thay thế. |
| Kết luận | Chấp nhận bổ sung có hiệu lực khi các dữ liệu chính thức nhất quán; chỉ xác nhận sẵn sàng bàn giao khi đủ xác nhận của đầu mối bắt buộc. Việc sinh viên có dự thi hoặc đạt điểm là kết quả nghiệp vụ sau đó. |

**Tiêu chí Given–When–Then cho bộ đầu ra:**

1. **Given** v1 có 39 dòng, SV01 đủ điều kiện và QD-BS-011 hợp lệ; **When** phát hành trước hạn sau kiểm tra lại; **Then** xuất hiện đúng một dòng SV01/REG-011 trong v2, đúng P202/S20, tổng 40 và 39 dòng cũ không bị thay thế.
2. **Given** v2 đã được xác lập; **When** gửi lại cùng yêu cầu hoặc tạo yêu cầu khác mã cho cùng quyền dự thi; **Then** trả kết quả đã tồn tại hoặc liên kết hồ sơ theo quy trình, không cấp thêm chỗ hay lượt thi.
3. **Given** v2 đã có hiệu lực nhưng coi thi chưa xác nhận nhận bản; **When** đánh giá sẵn sàng bàn giao; **Then** kết luận “bổ sung có hiệu lực, bàn giao chưa hoàn tất”, cảnh báo và gửi lại đúng v2, không tạo v3 chỉ vì gửi lại.

**Ba điểm phân tích thiết kế:**

- Giữ v1 và bản thay đổi giúp chứng minh không bỏ mất người cũ khi thêm người mới; đối chiếu riêng tổng số 40 không chứng minh được điều đó.
- Gắn dòng thi với REG-011 và lượt thi chính ngăn nhập nhầm điểm sang một lần học lại hoặc quyền dự thi khác; mã CSDL101 một mình không đủ định danh.
- Ghi nhận chỗ, quyền dự thi và phiên bản cùng một kết quả nhất quán ngăn trạng thái “thành công nhưng chưa có phòng”; theo dõi phân phối riêng giúp gửi lại an toàn.

**Nhánh ngoại lệ:** nếu SV02 được xử lý đồng thời và giành P202/S20 trước, hồ sơ SV01 đã duyệt vẫn chưa được phát hành. Biên bản phải ghi “chờ bố trí”, không có dòng SV01 trong bản dự thi hiện hành; không hủy chỗ người thắng hoặc vượt sức chứa để giữ kết quả mẫu. Nếu điều kiện SV01 mất hiệu lực trước phát hành, lưu lý do dừng và quyết định duyệt cũ để truy nguyên thay vì chuyển sang chờ chỗ sai nguyên nhân.

## 7. Các ca nghiệm thu và kết quả mong đợi

### TC01. Bổ sung hợp lệ sau khi sửa điều kiện dự thi

**Đầu vào:** SV01, REG-011, thi chính CSDL101, đúng nhóm EX-261-CSDL-A; bằng chứng sửa điều kiện có hiệu lực; được duyệt đúng thẩm quyền.

**Thực hiện:** xác minh, duyệt và phát hành bổ sung trước hạn.

**Mong đợi:**

- Có đúng một dòng của SV01, liên kết REG-011 và lượt thi chính tương ứng.
- Phân vào P202/S20; P201 vẫn 20 người, P202 thành 20 người.
- Danh sách mới có 40 người. Có thể truy từ v2 về v1 và quyết định bổ sung.
- Các dòng cũ không bị thay mã, mất chỗ hoặc chuyển sang lần đăng ký khác.
- Gói thông tin gửi cho coi thi và quản lý điểm có mã phiên bản mới.

**Không đạt nếu:** chỉ có tên SV01 trong tệp xuất nhưng chưa có quyền dự thi ở dữ liệu chính thức, hoặc hệ thống tự sửa v1 mà không có dấu vết.

### TC02. Gửi lại cùng yêu cầu và gửi yêu cầu mới cho cùng quyền dự thi

Bắt đầu sau khi TC01 đã thành công.

1. Gửi lại chính yêu cầu đã phát hành do người dùng không nhận được phản hồi.
2. Gửi một yêu cầu mới khác mã nhưng vẫn là SV01, REG-011 và cùng lượt thi chính.

**Mong đợi:** lần gửi lại nhận diện được kết quả đã có; yêu cầu khác mã được liên kết hoặc từ chối vì đã tồn tại quyền dự thi. Không phát sinh dòng thứ hai, chỗ thứ hai hay lượt thi thứ hai. Tổng vẫn là 40.

Cần phân biệt mã chống gửi lặp của một yêu cầu với quy tắc chống trùng nghiệp vụ. Chỉ kiểm tra mã yêu cầu không ngăn được bước 2.

### TC03. Hai hồ sơ tranh chỗ trống cuối cùng

Bắt đầu lại v1. Cả SV01 và SV02 đã được duyệt, chưa ai có hiệu lực. Cho hai thao tác phát hành diễn ra đồng thời.

**Mong đợi:**

- Chỉ một trong hai sinh viên trở thành có hiệu lực với P202/S20.
- Người còn lại có kết quả rõ ràng “chưa bố trí được chỗ” hoặc tương đương theo luồng được duyệt.
- Tổng dòng có hiệu lực không quá 40; P202/S20 không có hai người.
- Hồ sơ chưa bố trí không xuất hiện như người được phép dự thi trong bản gửi giám thị.
- Không bắt buộc SV01 luôn thắng; chỉ được kỳ vọng thứ tự ưu tiên nếu chính sách có quy định và dữ liệu đủ để kiểm tra.

Nếu sau đó bổ sung phòng, phải có thay đổi kế hoạch hợp lệ rồi xét lại hồ sơ đang chờ. Không tăng sức chứa chỉ để làm ca kiểm thử thành công.

### TC04. Người ở danh sách chờ lớp học phần

**Đầu vào:** SV03 với WAIT-013.

**Mong đợi:** không tạo dòng dự thi vì chưa có lần đăng ký được chấp nhận. Chỗ thi còn trống không chuyển người ở danh sách chờ thành sinh viên đã đăng ký.

Thông báo cần hướng tới nguyên nhân: chưa có lần đăng ký hợp lệ. Không báo nhầm “hết chỗ” vì trạng thái gốc còn một chỗ.

### TC05. Học lại không dùng nhầm lần đăng ký cũ

**Đầu vào:** SV04, REG-014, thi chính của kỳ hiện tại.

**Mong đợi:** được bổ sung nếu các bước còn lại hợp lệ, gắn với REG-014. REG-014-OLD và kết quả không đạt cũ giữ nguyên.

Lượt thi chính đầu tiên của REG-014 không tự trở thành “lần thi thứ hai” chỉ vì SV04 đã học môn này ở kỳ trước. Việc gọi tên, đánh số và giới hạn lượt thi phải theo chính sách cụ thể, không đếm số bản ghi điểm theo mã học phần.

**Biến thể:** gửi hồ sơ ghi REG-014-OLD nhưng nhóm thi hiện tại. Hệ thống phải phát hiện không đúng phạm vi, không tự đổi sang REG-014 mà không xác minh lại yêu cầu.

### TC06. Trùng lịch một phần

**Đầu vào:** SV05 có lịch 08:45–10:15, trong khi nhóm cần bổ sung thi 08:00–09:30 cùng ngày.

**Mong đợi:** phát hiện giao nhau 08:45–09:30; không phát hành vào ca hiện tại.

Không được chỉ so giờ bắt đầu hoặc chỉ xem hai ca có cùng mã hay không. Nếu cần chuyển một ca, phải đi theo luồng đổi lịch có thẩm quyền và kiểm tra tác động, không bỏ qua xung đột ngay trên yêu cầu bổ sung.

**Biến thể biên:** lịch khác là 09:30–10:30. Theo chính sách giả lập không có thời gian đệm, hai khoảng nối tiếp không giao nhau. Với cơ sở yêu cầu thời gian di chuyển, phải đổi dữ liệu và kỳ vọng theo chính sách của cơ sở đó.

### TC07. Công nhận tín chỉ đã làm chấm dứt căn cứ dự thi

**Đầu vào:** SV06, hồ sơ xin dự thi bằng REG-016.

**Mong đợi:** từ chối bổ sung vì REG-016 đã bị hủy có hiệu lực; không tạo thêm cơ hội thi để “lấy điểm cao hơn” nếu không có chính sách và lần đăng ký hợp lệ cho việc đó.

Không kết luận rằng mọi quyết định công nhận tín chỉ đều tự động hủy đăng ký. Kết quả ở đây dựa trên việc **cả quyết định công nhận và quyết định hủy REG-016 đều đã có hiệu lực**.

### TC08. Điều kiện thay đổi sau khi duyệt, trước khi phát hành

Dùng SV01 nhưng thêm dữ kiện: sau phê duyệt, một quyết định đình chỉ dự thi có hiệu lực được ghi nhận trước thao tác phát hành.

**Mong đợi:** kiểm tra lại phát hiện mất điều kiện; yêu cầu không chuyển thành có hiệu lực. Giữ lại lịch sử đã duyệt và lý do không phát hành, chuyển xử lý đúng thẩm quyền.

Biến thể khác: một phòng bị giảm sức chứa hợp lệ hoặc xuất hiện lịch thi xung đột mới trước khi phát hành. Không được dùng kết quả kiểm tra cũ để vượt qua dữ kiện hiện tại.

### TC09. Mốc thời gian và quyền phê duyệt

Kiểm tra các ca độc lập:

| Trường hợp | Kỳ vọng theo chính sách giả lập |
|---|---|
| Phát hành lúc 15:59:59 ngày 19/12, đủ các điều kiện khác | Được xem xét thành công |
| Phát hành đúng 16:00:00 ngày 19/12 | Không được phát hành bằng luồng bổ sung thông thường |
| Duyệt lúc 15:30 nhưng phát hành lúc 16:01 | Không được phát hành bằng luồng thông thường |
| Người duyệt có tài khoản hoạt động nhưng không có thẩm quyền | Không ghi nhận phê duyệt hợp lệ |
| Người được ủy quyền duyệt sau khi ủy quyền hết hiệu lực | Không ghi nhận phê duyệt hợp lệ |

Sau hạn không có nghĩa phải sửa đồng hồ, mở khóa trái phép hoặc sửa danh sách bằng tay. Có thể cần quy trình ngoại lệ riêng của cơ sở. Nếu chưa có quy trình đó trong phạm vi nghiệm thu, ghi nhận ngoài phạm vi và không giả lập thành công.

### TC10. Lỗi trước khi xác lập kết quả và lỗi gửi thông báo

Hai loại lỗi này cần kỳ vọng khác nhau.

**Lỗi trước khi phát hành hoàn tất:** giả lập không ghi được một thành phần bắt buộc, ví dụ liên kết lần thi. Kết quả không được báo thành công; không còn chỗ bị chiếm hoặc dòng dự thi có hiệu lực một phần. Người dùng được biết cần thử lại hoặc xử lý hồ sơ lỗi.

**Lỗi sau khi đã phát hành hoàn tất:** v2 đã có hiệu lực nhưng đầu mối coi thi chưa nhận được thông tin. Quyền dự thi và chỗ không bị nhân đôi hoặc âm thầm thu hồi. Trạng thái phân phối phải thể hiện thiếu xác nhận, có cơ chế gửi lại và cảnh báo cho bộ phận phụ trách.

Trong tình huống này, hồ sơ bổ sung đã có hiệu lực nhưng **bàn giao tổ chức thi chưa hoàn tất**. Không được kết luận cả quy trình sẵn sàng chỉ vì gửi thư đã được đưa vào hàng đợi.

### TC11. Bản in cũ và nhập điểm sau buổi thi

Bắt đầu sau khi SV01 đã ở v2.

- Giám thị mở bản v1: có dấu hiệu đây không phải bộ danh sách hiện hành hoặc có hướng dẫn đối chiếu phụ lục v2.
- Bản v2/phụ lục hợp lệ thể hiện đúng SV01, REG-011 và P202/S20.
- Quy trình điểm danh nhận diện được quyền dự thi từ v2.
- Nơi nhập điểm cho phép nhập vào đúng lượt thi của REG-011 sau khi hoàn tất nghiệp vụ dự thi theo quy định.
- Không tạo một “sinh viên ngoài danh sách” độc lập chỉ để nhập được điểm.

Nếu sinh viên vắng thi, xử lý vắng theo chính sách; việc bổ sung thành công không đồng nghĩa sinh viên đã dự thi hoặc có điểm đạt.

### TC12. Phúc khảo không phải giấy phép thêm lần thi

Dữ kiện độc lập: một sinh viên có đơn phúc khảo của lần thi đã kết thúc ở kỳ trước, chưa có quyết định thay đổi điểm, và không có lần đăng ký hợp lệ cho nhóm hiện tại.

**Mong đợi:** đơn phúc khảo không tạo quyền dự thi mới. Nếu sau này có quyết định sửa điểm ảnh hưởng điều kiện tiên quyết hoặc kết quả học tập, cập nhật các hồ sơ liên quan theo quy trình tương ứng, rồi đánh giá yêu cầu bổ sung dựa trên căn cứ hợp lệ lúc xử lý.

Không biến mọi phúc khảo thành thi lại; không ghi đè lần thi cũ bằng một lần thi mới để né việc giải quyết điểm.

## 8. Kiểm soát các thay đổi liên quan chương trình và học vụ

### 8.1. Chương trình của khóa là căn cứ, không phải “bản mới nhất”

Giả sử chương trình cho khóa sau thêm một học phần tiên quyết khác của CSDL101. Không được dùng thay đổi đó để tự loại SV01 vốn đăng ký hợp lệ theo CT-CNTT-2025.1.

Ngược lại, nếu phát hiện lần đăng ký ban đầu được chấp nhận sai điều kiện của chính chương trình áp dụng, không nên tiếp tục chỉ vì đã qua mốc chốt. Cần quyết định xử lý của đơn vị có quyền, chỉ rõ hồ sơ có còn được dự thi hay không. Kết quả đang tranh chấp phải được xử lý theo trạng thái được chính sách cho phép, không tự suy diễn thành đủ điều kiện.

### 8.2. Tách ba dạng chờ

- **Chờ đăng ký lớp học phần:** chưa có quyền học và chưa tự có quyền thi.
- **Chờ xác minh quyền dự thi:** đã có đăng ký nhưng chưa đủ căn cứ kết luận.
- **Đã được duyệt bổ sung, chờ bố trí thi:** có quyết định nhưng chưa có danh sách dự thi có hiệu lực.

Ba loại chờ có người xử lý và điều kiện thoát khác nhau. Một nhãn chung “waiting” dễ khiến bộ phận coi thi hiểu sai.

### 8.3. Không gộp các thay đổi độc lập

Bổ sung một sinh viên không tự cho phép:

- Đổi ngày hoặc giờ thi của cả nhóm.
- Tăng số chỗ thi vượt điều kiện phòng.
- Hủy một đăng ký học phần để nhường chỗ.
- Công nhận tín chỉ, sửa điểm hoặc sửa quyết định phúc khảo.
- Tạo lượt thi lại ngoài số cơ hội được chính sách cho phép.

Khi cần một thay đổi như vậy, phải có căn cứ và luồng phê duyệt tương ứng. Sau thay đổi, đánh giá lại hồ sơ bổ sung và ảnh hưởng tới các người dự thi đã có.

## 9. Đối soát và bằng chứng bàn giao

Sau một ca bổ sung thành công từ trạng thái gốc, các số liệu phải khớp:

```text
Dòng có hiệu lực trước bổ sung:             39
Dòng mới có hiệu lực:                      +1
Dòng bị thu hồi trong cùng thay đổi:         0
Dòng có hiệu lực sau bổ sung:               40

P201: 20/20
P202: 20/20
Tổng chỗ đã phân: 40
Số quyền dự thi hiện hành của SV được thêm: 1
```

Chỉ đối chiếu tổng số người là chưa đủ: một trường hợp vừa trùng một sinh viên vừa bỏ sót người khác vẫn có thể giữ nguyên tổng. Phải so khóa nghiệp vụ, mã lần đăng ký, lần thi và chỗ được phân.

Bộ bằng chứng nên gồm:

- Mã yêu cầu và lý do bổ sung.
- Bản chụp dữ kiện nghiệp vụ đã dùng để xét, cùng tham chiếu đến hồ sơ nguồn.
- Chương trình, phiên bản chính sách và thời điểm kiểm tra.
- Người xác minh, người phê duyệt, căn cứ ủy quyền nếu có.
- Mốc phát hành, phiên bản cũ/mới và danh sách thay đổi.
- Kết quả kiểm tra xung đột, sức chứa và chống trùng.
- Tình trạng nhận bản mới của từng đầu mối bắt buộc.
- Kết quả đối soát với điểm danh và nơi nhập điểm sau buổi thi, nếu thuộc phạm vi nghiệm thu.

Chỉ cung cấp dữ liệu cần thiết theo vai trò. Giám thị cần xác minh thí sinh và quyền dự thi; không nhất thiết được xem toàn bộ hồ sơ học vụ hoặc tài liệu giải trình nhạy cảm. Nhật ký phải đủ truy nguyên nhưng không phát tán dư thừa dữ liệu sinh viên.

### Điều kiện kết luận

Có thể chấp nhận chức năng bổ sung khi các tiêu chí nghiệp vụ quan trọng đã đạt, bằng chứng đối soát khớp và không còn lỗi làm sai quyền dự thi, sai phòng, trùng lượt hoặc vượt sức chứa.

Cần phân biệt hai kết luận:

1. **Bổ sung đã có hiệu lực:** hồ sơ, quyền dự thi, chỗ và phiên bản đã nhất quán.
2. **Sẵn sàng bàn giao tổ chức thi:** các đầu mối bắt buộc đã nhận, xác nhận và dùng đúng bộ danh sách.

Trong chính sách giả lập của bài, kết luận thứ hai chưa đạt nếu coi thi chưa nhận bản mới, dù kết luận thứ nhất đã đúng. Không che lỗi bàn giao bằng việc đánh dấu yêu cầu bổ sung là thất bại hoặc tạo yêu cầu mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thêm SV03 vì còn P202/S20, dùng WAIT-013 như mã đăng ký. | Đánh đồng chờ vào lớp với chờ chỗ thi; tạo quyền thi khi chưa có đăng ký hợp lệ. | Chặn ở bước xác minh lần đăng ký. Sai: “còn ghế nên cho thi” → Đúng: chưa có đăng ký được chấp nhận thì không phát hành, dù còn ghế. |
| Chỉ chống lặp theo mã yêu cầu bổ sung. | Yêu cầu khác mã vẫn có thể cấp hai dòng cho cùng REG-011 và cùng lượt thi. | Kiểm tra cả mã gửi lặp và khóa nghiệp vụ của quyền dự thi; thử lại bằng một mã yêu cầu mới để chứng minh không tạo trùng. |
| Hai người cùng thấy P202/S20 trống và đều được báo thành công. | Kiểm tra sức chứa tách rời lúc xác lập kết quả; hai hồ sơ chiếm một chỗ. | Nghiệm thu bằng phát hành đồng thời; chỉ một kết quả có hiệu lực, người còn lại chờ bố trí, không tồn tại chỗ hoặc quyền thi một phần. |
| Cho SV05 thi vì giờ bắt đầu hai ca khác nhau. | So sánh mốc bắt đầu thay vì khoảng thời gian nên bỏ sót giao nhau 08:45–09:30. | Kiểm tra toàn khoảng thi và chính sách thời gian đệm; trong bài, ca bắt đầu đúng 09:30 không giao ca kết thúc 09:30. |
| Dùng REG-014-OLD cho SV04 hoặc loại SV01 theo chương trình khóa 2026. | Không giữ phạm vi lần đăng ký và phiên bản chương trình; sai kết quả học lại hoặc điều kiện tiên quyết. | Dùng REG-014 cho lượt thi kỳ hiện tại, giữ kết quả cũ; chọn CT-CNTT-2025.1 cho khóa 2025 và kiểm tra quyết định chuyển tiếp nếu có. |
| Cho phát hành lúc 16:00 vì hồ sơ đã duyệt lúc 15:30. | Nhầm thời điểm phê duyệt với mốc hạn phát hành; vượt phạm vi luồng thông thường. | Kiểm tra hạn ngay khi phát hành theo cùng múi giờ; đúng 16:00 không đạt, ghi nhận luồng ngoại lệ riêng nếu được cơ sở quy định. |
| Gửi lại danh sách bị lỗi bằng cách tạo yêu cầu bổ sung mới; coi gửi thư vào hàng đợi là đã bàn giao. | Trộn trạng thái quyền thi với trạng thái phân phối, dễ nhân đôi dòng hoặc bỏ sót đầu mối coi thi. | Gửi lại đúng phiên bản đang có hiệu lực, theo dõi xác nhận từng đầu mối; giữ kết luận bàn giao chưa hoàn tất khi còn thiếu xác nhận. |

## Bài thực hành

Mỗi bài bắt đầu độc lập từ dữ kiện mục 6, trừ khi nêu trạng thái sau phát hành. Không thêm phòng, không tăng sức chứa và không cộng các ca độc lập thành một danh sách.

### Bài 1. Lập bảng kết quả xét hồ sơ

**Đầu vào:** xét riêng từng SV01, SV03, SV04, SV05, SV06 lúc 10:00 ngày 18/12/2026, mỗi ca từ v1 có 39 dòng. Các điều kiện ngoài dữ kiện riêng của hồ sơ đều như mục 3 và mục 6.

**Đầu ra:** bảng 5 dòng gồm sinh viên, lần đăng ký dùng để xét, kết quả có được phát hành hay không, lý do quyết định, tổng dòng sau xử lý; chỉ ra cách bảo toàn kết quả cũ của SV04.

### Bài 2. Kiểm tra ranh giới hạn phát hành

**Đầu vào:** ba ca độc lập cho SV01 đều được duyệt lúc 15:30 ngày 19/12/2026, còn đủ điều kiện và chỗ. Thời điểm phát hành lần lượt là 15:59:59, 16:00:00 và 16:01:00 cùng ngày, múi giờ Asia/Ho_Chi_Minh. Chính sách thông thường yêu cầu phát hành trước 16:00.

**Đầu ra:** bảng ba kết quả và tổng số dòng sau mỗi ca; ghi bằng chứng thời điểm cần lấy và cách xử lý hai ca không đạt điều kiện thời hạn, không tự mở luồng ngoại lệ.

### Bài 3. Chứng minh xử lý tranh suất cuối

**Đầu vào:** v1 còn duy nhất P202/S20; SV01 và SV02 đủ điều kiện, được duyệt đúng thẩm quyền và đồng thời phát hành trước hạn.

**Đầu ra:** mô tả hai kết quả cuối hợp lệ tùy người thắng; nêu ít nhất ba bất biến phải kiểm tra và bộ bằng chứng cho người chưa được bố trí. Không đặt kỳ vọng “SV01 luôn thắng” khi chưa có quy tắc ưu tiên.

### Bài 4. Thiết kế đối soát và kết luận nghiệm thu

**Đầu vào:** hai biến thể độc lập sau thao tác bổ sung SV01:

- A: dữ liệu chính thức v2 có 40 dòng nhưng chỉ còn 38 trong 39 dòng cũ và có hai dòng cùng quyền dự thi SV01/REG-011, cùng chiếm P202/S20.
- B: dữ liệu chính thức v2 đúng như TC01, nhưng máy in phòng thi vẫn dùng v1 và coi thi chưa xác nhận nhận bản mới.

**Đầu ra:** với từng biến thể, viết kết luận “bổ sung có hiệu lực đạt/chưa đạt” và “bàn giao đạt/chưa đạt”, đề xuất ít nhất ba phép đối soát cụ thể, rồi mô tả hướng khắc phục không xóa lịch sử và không tạo thêm quyền dự thi.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

**Bài 1:**

| Sinh viên | Căn cứ đăng ký | Phát hành | Lý do | Tổng sau ca độc lập |
|---|---|---|---|---:|
| SV01 | REG-011 | Có, nếu hoàn tất đúng luồng | Điều kiện quá trình đã được sửa có hiệu lực; đủ quyền, không trùng lịch, còn chỗ. | 40 |
| SV03 | Không có; WAIT-013 chỉ là chờ | Không | Chưa có lần đăng ký được chấp nhận; chỗ thi không thay thế điều kiện đăng ký. | 39 |
| SV04 | REG-014 | Có, nếu hoàn tất đúng luồng | Học lại tạo đăng ký hợp lệ hiện tại, không dùng đăng ký đã kết thúc. | 40 |
| SV05 | REG-015 | Không | Có giao nhau 08:45–09:30 với lượt thi khác đang hiệu lực. | 39 |
| SV06 | REG-016 đã hủy | Không | Căn cứ đăng ký đã chấm dứt theo quyết định có hiệu lực; không chỉ dựa riêng vào việc đã công nhận tín chỉ. | 39 |

REG-014-OLD và điểm không đạt cũ của SV04 phải giữ nguyên; dòng mới gắn lượt thi chính của REG-014. Mỗi ca thành công phân đúng P202/S20, không phải cả SV01 và SV04 cùng vào một trạng thái gốc.

**Bài 2:** 15:59:59 có thể phát hành, tổng 40; 16:00:00 và 16:01:00 không được phát hành theo luồng này, tổng giữ 39. Bằng chứng là thời điểm xác lập phát hành do hệ thống ghi nhận, múi giờ và phiên bản chính sách, không chỉ giờ bấm nút hay giờ duyệt. Giữ hồ sơ và lý do hết hạn; chuyển đầu mối có thẩm quyền xem xét theo quy trình sau hạn nếu cơ sở có quy định, không tự gắn “Có hiệu lực”. Duyệt trước hạn không tạo quyền phát hành sau hạn.

**Bài 3:** có hai kết quả hợp lệ: SV01 có hiệu lực/SV02 chờ bố trí, hoặc ngược lại. Trong cả hai, tổng là 40, P202/S20 chỉ có một người, mỗi quyền dự thi chỉ có một dòng, 39 dòng cũ không đổi và người thua không xuất hiện trong bản thi có hiệu lực. Kiểm tra bản danh sách mới, bảng phân chỗ, liên kết lần thi, lịch sử hai yêu cầu và trạng thái chờ của người thua. Giữ quyết định duyệt và lý do chưa bố trí để xử lý tiếp; không coi “đã duyệt” là đã có chỗ.

**Bài 4:**

- A: bổ sung chưa đạt; bàn giao cũng chưa đạt vì bộ danh sách hiện hành sai, dù tổng 40. Đối soát tập định danh 39 dòng cũ để tìm dòng mất, khóa quyền dự thi để tìm trùng SV01, tính duy nhất của P202/S20 và liên kết lượt thi để tìm chỗ/lượt bị cấp trùng. Cô lập bản sai, giữ dấu vết, xác minh phạm vi ảnh hưởng và thực hiện điều chỉnh có thẩm quyền bằng bản thay đổi tiếp theo; không xóa v2 hoặc sửa tay bản in như thể dữ liệu đã đúng.
- B: bổ sung có hiệu lực đạt nếu đủ bằng chứng TC01; bàn giao chưa đạt. Đối chiếu v1→v2 và 39 dòng cũ, đối chiếu SV01/REG-011/lượt thi/chỗ với dữ liệu chính thức, kiểm tra mã bản in và xác nhận từng đầu mối. Gửi lại đúng v2/phụ lục, đánh dấu bản cũ cần thay thế, lấy xác nhận trước bàn giao. Không bổ sung SV01 lần nữa hoặc thu hồi quyền dự thi chỉ để sửa lỗi gửi bản.

Hai biến thể không được gộp: việc v2 đã tồn tại không chứng minh v2 đúng, còn lỗi bản in ở B không tự làm dữ liệu quyền thi mất hiệu lực.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã học phần CSDL101 không đủ để xác định dòng dự thi cần bổ sung? Nêu các đối tượng phải phân biệt.
2. Mã chống gửi lặp của yêu cầu và khóa chống trùng quyền dự thi bảo vệ hai tình huống nào khác nhau?
3. Vì sao phải kiểm tra lại điều kiện ngay trước phát hành dù hồ sơ đã được phê duyệt?
4. Một chương trình của khóa 2026 thêm điều kiện tiên quyết mới. Có tự dùng điều kiện đó để loại SV01 khóa 2025 không?
5. Quyết định công nhận tín chỉ có luôn đồng nghĩa hủy đăng ký và mất quyền thi không? Điều gì quyết định kết quả của SV06 trong bài?
6. Một đơn phúc khảo lần thi kỳ trước có tự tạo quyền thi chính ở kỳ hiện tại không? Vì sao phải giữ riêng hai hồ sơ?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Không đủ vì một học phần có thể có nhiều lớp, kỳ học, lần đăng ký và lượt thi. Phải phân biệt học phần với lớp mở theo kỳ, đăng ký cụ thể của sinh viên và lượt thi/cấu phần đánh giá thuộc đăng ký đó; dòng bổ sung phải chỉ rõ cơ sở và nhóm tổ chức thi liên quan để tránh cấp quyền sai phạm vi.
2. Mã chống gửi lặp nhận diện việc gửi lại cùng thao tác, còn khóa nghiệp vụ chặn hai yêu cầu khác mã xin cùng một quyền dự thi. Chỉ có một trong hai kiểm soát không phủ được cả hai tình huống.
3. Vì sau duyệt có thể phát sinh đình chỉ, hủy đăng ký, lịch xung đột hoặc mất chỗ. Phê duyệt là căn cứ cần nhưng chưa bảo đảm trạng thái hiện tại; kiểm tra lại ngăn phát hành dựa trên điều kiện không còn đúng.
4. Không. SV01 dùng CT-CNTT-2025.1 và quyết định chuyển tiếp hợp lệ nếu có, không mặc định dùng bản mới nhất. Áp điều kiện của khóa khác có thể làm sai quyền học vụ đã được chấp nhận.
5. Không tự động. Phải đọc hiệu lực và phạm vi của các quyết định theo chính sách cơ sở. SV06 bị từ chối vì bài đã xác định cả công nhận tín chỉ và hủy REG-016 đều có hiệu lực; khi xét không còn đăng ký hợp lệ làm căn cứ dự thi.
6. Không. Phúc khảo xem xét kết quả của lần thi đã có, còn quyền thi hiện tại đòi hỏi đăng ký và điều kiện theo chính sách tương ứng. Giữ riêng hồ sơ để không biến thay đổi điểm cũ thành lượt thi mới hoặc ghi đè lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng cơ sở, chương trình theo khóa, hai phiên bản chính sách và căn cứ chuyển tiếp nếu có.
- [ ] Mỗi yêu cầu chỉ rõ sinh viên, kỳ học, lớp học phần, lần đăng ký và lượt thi/cấu phần đánh giá; không dùng mã học phần thay khóa nghiệp vụ.
- [ ] Kiểm tra hiệu lực đăng ký, điều kiện dự thi, thẩm quyền/ủy quyền và hạn phát hành tại thời điểm quyết định.
- [ ] Thử danh sách chờ, học lại, hủy đăng ký do quyết định liên quan công nhận tín chỉ và đơn phúc khảo mà không tạo quyền thi ngoài căn cứ.
- [ ] Kiểm tra xung đột trên toàn khoảng thời gian, cả ca giao nhau một phần và ca nối tiếp theo chính sách thời gian đệm của cơ sở.
- [ ] Chạy ca phát hành đồng thời tranh P202/S20; chỉ một người có hiệu lực, không vượt 40 người hoặc cấp trùng chỗ.
- [ ] Gửi lại cùng yêu cầu và gửi yêu cầu khác mã cho cùng quyền dự thi; tổng, chỗ và liên kết lượt thi không tăng lần nữa.
- [ ] Đối soát định danh toàn bộ 39 dòng cũ, bản thay đổi, dòng bổ sung và liên kết lượt thi, không chỉ so tổng số người.
- [ ] Thử lỗi trước khi xác lập kết quả; không báo thành công một phần, không còn chỗ bị giữ hoặc quyền thi mồ côi.
- [ ] Thử lỗi phân phối sau phát hành; gửi lại đúng phiên bản, kiểm tra bản in hiện hành và xác nhận đủ đầu mối trước kết luận bàn giao.
- [ ] Lưu dấu vết quyết định và thay đổi sau phát hành; giới hạn dữ liệu sinh viên trong từng gói bàn giao theo vai trò người nhận.

## 11. Điểm cần nhớ

Một sinh viên được bổ sung sau chốt chỉ thực sự sẵn sàng dự thi khi có **đúng căn cứ, đúng lần đăng ký, đúng lần thi, đúng quyết định, đúng chỗ và đúng bản danh sách được bàn giao**.

Nghiệm thu tốt phải thử cả trường hợp được thêm và trường hợp phải dừng: không đủ quyền, hết hạn, danh sách chờ, sai lần đăng ký, trùng lịch, mất điều kiện giữa chừng, tranh suất cuối, gửi lặp và gửi bản mới thất bại. Giữ nguyên lịch sử chốt giúp nhà trường giải thích được không chỉ ai có tên, mà còn vì sao người đó được dự thi.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung đào tạo và đối chiếu bài toán; không thay thế quy chế của cơ sở. CT-CNTT-2025.1, các mã HV-MG và toàn bộ hạn/thẩm quyền trong bài là dữ liệu giả lập, không phải quy định được trích từ các nguồn này.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu nội dung đánh giá kết quả học tập, công nhận kết quả học tập và trách nhiệm cụ thể hóa quy chế tại cơ sở; khi áp dụng thực tế phải kiểm tra văn bản sửa đổi/thay thế cùng quy chế trường có hiệu lực. Cổng chính thức để tra theo số văn bản: [Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission, ECTS Users’ Guide (2015)**. Đối chiếu cách phân biệt đánh giá, cấp tín chỉ và công nhận tín chỉ để tránh suy diễn công nhận tín chỉ thành một lượt dự thi mới; đây là tài liệu tham chiếu của ECTS, không phải quy định học vụ bắt buộc cho cơ sở Việt Nam. Tra tên tài liệu tại [European Education Area](https://education.ec.europa.eu/).
3. **UniTime, Examination Timetabling và tài liệu trợ giúp chính thức về xếp lịch thi**. Tra các khái niệm xung đột lịch của sinh viên, ràng buộc phòng thi và dữ liệu tổ chức thi để xây dựng ca nghiệm thu; công cụ xếp lịch không tự quyết định điều kiện học vụ hay thẩm quyền bổ sung sau chốt. Trang chính thức: [UniTime](https://www.unitime.org/).

