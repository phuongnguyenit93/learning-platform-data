# Phân công chấm phúc khảo và tách trách nhiệm

> **Trọng tâm bài học:** Thiết kế phân công chấm phúc khảo để chứng minh đúng người đủ chuyên môn, đúng lần thi và đúng quyền xem tài liệu. **Nguyên tắc cốt lõi:** Tách người đề xuất, người duyệt, người chấm và người cập nhật theo chính sách có phiên bản của cơ sở; một bản chấm mới không tự trở thành điểm chính thức hay tự thay đổi kết quả học vụ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và phiên bản kết quả khi xác định đích của nhiệm vụ phúc khảo.
- Lập ma trận trách nhiệm để chặn các cặp vai trò không tương thích theo danh tính cá nhân trên cùng hồ sơ.
- Kiểm chứng điều kiện chuyên môn, tính độc lập và khai báo xung đột trước khi duyệt phân công và cấp gói bài.
- Xử lý thay người, nộp muộn hoặc chênh lệch bản chấm mà vẫn bảo toàn lịch sử và số đầu ra có hiệu lực.
- Thiết kế tiêu chí nghiệm thu để chuyển kết quả đã duyệt sang cập nhật đúng phiên bản, không tự thay đổi lần học lại hoặc quyết định công nhận tín chỉ.

## 1. Vì sao phân công chấm là một nghiệp vụ kiểm soát?

Một hồ sơ phúc khảo hợp lệ chưa đồng nghĩa với việc có thể gửi bài ngay cho bất kỳ giảng viên nào. Cơ sở đào tạo cần trả lời được: ai có chuyên môn để chấm, ai từng tham gia lần chấm đang bị xem xét, ai có quyền chỉ định người chấm, ai được quyết định kết quả và ai được cập nhật điểm chính thức.

Nếu một người vừa chọn chính mình, vừa chấm, vừa duyệt và sửa điểm, hệ thống có thể ghi đầy đủ thao tác nhưng vẫn không có kiểm soát độc lập. Ngược lại, chia nhiều vai trò trên màn hình mà một tài khoản thực hiện tất cả cũng không tạo ra sự tách trách nhiệm.

Mục tiêu của phân công là đưa **đúng bằng chứng, của đúng lần thi, cho đúng người đủ điều kiện**, đồng thời giữ ranh giới giữa nhận xét chuyên môn và quyết định thay đổi kết quả học tập. Bài này tập trung vào nghiệp vụ đó, không trình bày lại kiến thức BA nền tảng hay toàn bộ quy trình tiếp nhận phúc khảo.

> Các tên trường, mã và quy tắc dưới đây là **tình huống học tập giả định**. Không được coi số người chấm, cách xử lý chênh lệch hay điều kiện độc lập trong ví dụ là quy định chung cho mọi cơ sở đào tạo. Khi triển khai thực tế, phải đối chiếu quy chế nội bộ, quy định áp dụng và phiên bản có hiệu lực của cơ sở đó.

## 2. Chốt đúng đối tượng trước khi chọn người chấm

### 2.1. Các đối tượng không được dùng thay nhau

| Đối tượng | Ý nghĩa trong phúc khảo | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học | CSDL201-26A thuộc kỳ HK1-2026 |
| Kỳ học | Khoảng học vụ tổ chức lớp, đăng ký và đánh giá | HK1-2026 |
| Lần đăng ký | Một lần người học đăng ký học phần; lần học lại là bản ghi khác | DK-041 là lần đầu, DK-118 là lần học lại |
| Lần thi | Một lần tham gia đánh giá cụ thể thuộc lần đăng ký | THI-041-CK là thi cuối kỳ của DK-041 |
| Thành phần điểm | Phần đánh giá có điểm và trọng số riêng | Cuối kỳ viết, trọng số 60% |
| Kết quả điểm | Kết quả của đối tượng đánh giá ở một phiên bản | DIEM-041-CK phiên bản 1 |
| Hồ sơ phúc khảo | Yêu cầu xem xét một kết quả cụ thể | PK-005 yêu cầu xem lại DIEM-041-CK/v1 |
| Phân công chấm | Quyết định giao một nhiệm vụ chuyên môn trong hồ sơ | PC-005-R1 giao người chấm vòng 1 |

Một lần thi lại trong cùng lần đăng ký, nếu cơ sở có cơ chế này, vẫn phải được phân biệt với lần đăng ký học lại. Không suy ra lần thi từ mã học phần cộng mã sinh viên.

Phúc khảo có thể thay đổi phiên bản kết quả của lần thi được chỉ định; **không tự tạo lần thi mới và không tự biến thành một lần học lại**. Trong khi đó, phân công chấm chỉ tạo nhiệm vụ, không tự thay đổi điểm. Đây là hai ranh giới dữ liệu quan trọng.

### 2.2. Khóa liên kết tối thiểu của một nhiệm vụ

Trước khi duyệt phân công, phải xác định được chuỗi:

**Cơ sở đào tạo → chương trình áp dụng cho khóa → lần đăng ký → lớp học phần và kỳ học → lần thi → thành phần điểm → phiên bản kết quả bị phúc khảo → hồ sơ phúc khảo → lượt phân công.**

Mã sinh viên, tên môn và một con số điểm không đủ để định danh. Một người học có thể có hai lần đăng ký cùng học phần, nhiều lần thi và nhiều thành phần điểm.

Bài làm, đề thi, đáp án và hướng dẫn chấm cũng phải khớp lần thi, mã đề và phiên bản. Người chấm đủ chuyên môn nhưng nhận đáp án của đợt thi khác vẫn tạo ra kết quả không đáng tin cậy.

### 2.3. Hồ sơ phúc khảo khác hồ sơ sửa sai hành chính

Cơ sở có thể có các luồng khác nhau:

- **Phúc khảo chuyên môn:** xem lại nội dung bài và việc áp dụng hướng dẫn chấm.
- **Kiểm tra kỹ thuật điểm:** kiểm tra cộng điểm, ghép phách hoặc ánh xạ kết quả nếu thuộc phạm vi được cho phép.
- **Sửa sai nhập liệu:** sửa khác biệt giữa bảng điểm đã được duyệt và dữ liệu nhập vào hệ thống.
- **Xem xét vi phạm đánh giá:** xử lý theo thẩm quyền riêng, không giao cho người chấm phúc khảo tự quyết định.

Việc phân loại phụ thuộc chính sách. Phát hiện lỗi nhập điểm trong lúc chấm không cho phép người chấm tự chuyển hồ sơ sang sửa điểm và ghi đè dữ liệu. Cần ghi nhận phát hiện, chuyển người có thẩm quyền xác định luồng xử lý, giữ liên kết giữa các hồ sơ và ngăn hai luồng cùng cập nhật một kết quả.

## 3. Chọn đúng phiên bản chính sách và chương trình

### 3.1. Bộ bối cảnh giả định

Bài học sử dụng bối cảnh của **Cơ sở đào tạo An Minh**, với các dữ kiện:

| Thuộc tính | Giá trị dùng trong tình huống |
|---|---|
| Chương trình | CNTT-K2024/v1.2, áp dụng cho người học khóa 2024 |
| Học phần | CSDL201, 3 tín chỉ |
| Cấu trúc đánh giá theo chương trình áp dụng | Quá trình 40%, cuối kỳ viết 60% |
| Lần đăng ký | DK-041, lớp CSDL201-26A, kỳ HK1-2026 |
| Lần thi | THI-041-CK, cuối kỳ viết, mã đề D02 |
| Điểm bị yêu cầu xem lại | DIEM-041-CK/v1, điểm cuối kỳ 6,0 |
| Chính sách xử lý | AM-PK/2026.2, phạm vi đại học chính quy, bài thi viết |
| Điều kiện áp dụng phiên bản | Quyết định giả định áp dụng AM-PK/2026.2 cho các hồ sơ được tiếp nhận hợp lệ từ 01/09/2026; PK-005 thuộc phạm vi này |

Theo **AM-PK/2026.2 trong ví dụ**:

1. Vòng chấm phúc khảo độc lập đầu tiên cần hai người chấm độc lập, đều đủ chuyên môn cho CSDL201 và chưa tham gia chấm ban đầu của đúng bài thi.
2. Người đề xuất phân công và người duyệt phân công phải là hai người khác nhau. Hai người này không được là người chấm của chính hồ sơ đó.
3. Người duyệt kết quả không đồng thời là người chấm hoặc người cập nhật điểm chính thức của hồ sơ.
4. Hai người chấm không được xem điểm và nhận xét của nhau trước khi cùng nộp kết quả độc lập.
5. Nếu chênh lệch điểm giữa hai bản chấm **lớn hơn 0,5 điểm**, hồ sơ chuyển sang bước xem xét chuyên môn bổ sung và phải giao người thứ ba theo thẩm quyền. Chênh lệch đúng 0,5 không kích hoạt bước này.
6. Hai bản chấm có chênh lệch không vượt ngưỡng vẫn chỉ là đầu vào cho người có thẩm quyền duyệt kết quả. Không tự lấy trung bình hoặc tự giữ điểm cao hơn.
7. Thiếu người đủ điều kiện thì báo ngoại lệ để tìm nguồn chuyên môn khác được cho phép, không tự hạ điều kiện độc lập.

Đây là **cấu hình minh họa**, không phải khuyến nghị áp dụng nguyên trạng. Cơ sở khác có thể quy định hội đồng, một người chấm, nhiều vòng xem xét hoặc cách xử lý chênh lệch khác.

### 3.2. Phiên bản nào chi phối điều gì?

Cần phân biệt:

- **Chương trình áp dụng cho khóa:** giúp kiểm chứng học phần, cấu trúc đánh giá và cách dùng kết quả trong tiến trình học tập.
- **Chính sách phúc khảo:** quyết định điều kiện người chấm, thẩm quyền, mức độ độc lập, phạm vi tài liệu được xem và cách xử lý ngoại lệ.
- **Hướng dẫn chấm của lần thi:** quyết định cách đánh giá nội dung bài làm.
- **Chính sách tính điểm và công nhận kết quả:** chi phối tổng hợp điểm, học lại, điều kiện học tiếp hoặc kết quả dùng để xét tốt nghiệp, khi có quyết định sửa điểm.

Không lấy chương trình mới nhất để thay chương trình đang áp dụng cho khóa 2024. Cũng không mặc định ngày nộp yêu cầu luôn quyết định phiên bản chính sách; phải có quy tắc hiệu lực và chuyển tiếp của cơ sở.

Một hồ sơ đang xử lý khi chính sách thay đổi cần được xác định rõ: tiếp tục theo bản cũ, áp dụng bản mới hay chuyển tiếp có phê duyệt. Hệ thống lưu mã phiên bản đã chọn, căn cứ áp dụng và người xác nhận, không âm thầm thay theo cấu hình hiện tại.

## 4. Tách trách nhiệm theo quyết định, không chỉ theo chức danh

### 4.1. Ma trận trách nhiệm cho một hồ sơ

| Vai trò nghiệp vụ | Được làm trong phạm vi được giao | Không được tự làm |
|---|---|---|
| Cán bộ tiếp nhận | Kiểm tra điều kiện tiếp nhận, xác định đúng lần thi và đối tượng điểm | Tự kết luận chuyên môn hoặc tự chọn kết quả điểm mới |
| Người đề xuất phân công | Tìm ứng viên đủ điều kiện, đề xuất người chấm và thời hạn | Tự duyệt đề xuất của mình |
| Người duyệt phân công | Kiểm tra điều kiện, xung đột và đủ số lượng; duyệt hoặc trả lại | Vừa duyệt vừa tham gia chấm nếu chính sách cấm |
| Người chấm phúc khảo | Tiếp cận gói bài được cấp, chấm và nộp nhận xét độc lập | Chọn người chấm cùng mình, xem bản chấm chưa được phép hoặc sửa điểm chính thức |
| Người xem xét chuyên môn bổ sung | Thực hiện nhiệm vụ giải quyết chênh lệch theo quyết định hợp lệ | Tự mở rộng phạm vi sang lần thi khác hoặc tự quyết hậu quả học vụ |
| Người duyệt kết quả | Xem đủ hồ sơ, quyết định kết quả trong thẩm quyền | Duyệt thiếu bản chấm bắt buộc hoặc tự sửa bản chấm của giảng viên |
| Cán bộ cập nhật điểm | Áp dụng quyết định đã duyệt lên đúng kết quả và phiên bản | Tự chọn một điểm khác với quyết định |
| Cán bộ giám sát/kiểm tra | Đọc lịch sử theo phạm vi được cấp, kiểm tra dấu vết | Sửa ngược hồ sơ để làm lịch sử trông hợp lệ |

Bảng này là thiết kế cho tình huống An Minh. Cơ sở thực tế có thể cho phép một người đảm nhiệm một số vai trò tương thích, nhưng phải nêu rõ các cặp được phép và các cặp bị cấm **trên cùng hồ sơ**.

### 4.2. Hai chiều độc lập cần kiểm tra riêng

**Độc lập với kết quả cũ:** người chấm phúc khảo có tham gia lần chấm đang bị xem xét không? Có quyền lợi hoặc quan hệ làm ảnh hưởng tính khách quan không?

**Độc lập trong quá trình xử lý mới:** người đề xuất, người duyệt, người chấm, người duyệt kết quả và người cập nhật có bị gom vào các cặp trách nhiệm không tương thích không?

Một người chưa từng chấm ban đầu vẫn không hợp lệ nếu tự duyệt phân công cho chính mình. Ngược lại, người có chức danh quản lý không tự động đủ chuyên môn để chấm.

### 4.3. Tài khoản khác nhau chưa chắc là hai người khác nhau

Kiểm tra tách trách nhiệm dựa trên **danh tính cá nhân được xác minh**, không chỉ tên tài khoản hoặc tên vai trò. Một giảng viên dùng tài khoản giảng dạy và tài khoản quản lý vẫn là cùng một người.

Ủy quyền phải có người ủy quyền, người được ủy quyền, phạm vi hồ sơ, thời gian hiệu lực và các giới hạn. Người được ủy quyền không được vượt qua kiểm tra xung đột chỉ vì đang thao tác thay một chức danh khác. Khi thay đổi người duyệt hoặc bổ nhiệm người thay thế, cần kiểm tra lại các cặp trách nhiệm của hồ sơ.

## 5. Điều kiện chọn người chấm

### 5.1. Cổng điều kiện bắt buộc và tiêu chí phân bổ

Nên tách hai nhóm để tránh một lỗi thường gặp: chọn người ít việc nhưng không đủ điều kiện.

| Nhóm | Ví dụ kiểm tra | Hệ quả |
|---|---|---|
| Bắt buộc về phạm vi | Được cơ sở công nhận đủ chuyên môn cho học phần hoặc nhóm chuyên môn phù hợp | Không đạt thì loại khỏi danh sách được phân công |
| Bắt buộc về độc lập | Không thuộc nhóm người bị cấm theo chính sách; không có xung đột chưa giải quyết | Không đạt thì không được duyệt |
| Bắt buộc về hiệu lực | Đang có tư cách thực hiện nhiệm vụ, thẩm quyền mời hợp lệ nếu là người ngoài đơn vị | Không đạt thì chặn giao nhiệm vụ |
| Bắt buộc về bảo mật | Được phép tiếp cận loại bài làm, có cam kết hoặc điều kiện bắt buộc theo cơ sở | Thiếu thì chưa cấp bài |
| Khả năng thực hiện | Có thể hoàn thành trước hạn, không vượt giới hạn tải bắt buộc nếu chính sách có | Chờ xác nhận hoặc chọn người khác |
| Ưu tiên phân bổ | Cân bằng khối lượng, liên tục chuyên môn, thuận tiện phối hợp | Dùng để xếp hạng trong số người đã đạt điều kiện |

Hệ thống gợi ý ứng viên không đồng nghĩa với phê duyệt. Kết quả kiểm tra nên chỉ ra từng điều kiện, dữ liệu dùng để kiểm tra và thời điểm kiểm tra. “Không có dữ liệu về người chấm cũ” không được diễn giải thành “không tham gia chấm cũ”.

### 5.2. Xác định nhóm người chấm ban đầu

Nếu ban đầu chấm theo tổ hoặc có người điều chỉnh điểm, dữ liệu cần phản ánh ai thực sự tham gia, không chỉ người ký bảng tổng hợp.

Theo tình huống giả định, danh sách kiểm tra có thể gồm người chấm độc lập ban đầu, người đối chiếu/thống nhất kết quả và người tham gia quyết định điều chỉnh chuyên môn của đúng bài thi. Người chỉ nhập điểm từ bảng đã duyệt được xem xét theo quy tắc vai trò riêng, không tự động bị gán là người chấm chuyên môn.

Cơ sở phải định nghĩa rõ ai thuộc nhóm không được chấm lại. Không mở rộng lệnh cấm cho toàn bộ khoa theo suy đoán, cũng không thu hẹp còn duy nhất một tài khoản trên bảng điểm.

### 5.3. Khai báo xung đột lợi ích

Một số thông tin chỉ người được giao mới biết, chẳng hạn quan hệ cá nhân trực tiếp với người học hoặc một tranh chấp liên quan đến bài thi. Vì vậy cần hai lớp:

1. Kiểm tra từ dữ liệu sẵn có: tham gia chấm cũ, quan hệ vai trò, các nhiệm vụ không tương thích.
2. Người chấm tự khai báo và xác nhận trước khi nhận gói bài; có cơ chế khai báo bổ sung khi phát hiện sau đó.

Không bắt người chấm ghi chi tiết nhạy cảm vào ô ghi chú mà mọi cán bộ đều xem được. Có thể ghi mã lý do và chuyển nội dung chi tiết cho người có thẩm quyền xử lý. Chỉ cần đủ thông tin để quyết định có được tham gia hay không và lưu căn cứ kiểm tra.

Nếu cơ sở áp dụng ẩn danh bài làm, việc xử lý xung đột có thể cần một cán bộ độc lập kiểm tra danh tính người học. Không giải quyết mâu thuẫn bằng cách gửi danh tính cho mọi ứng viên.

## 6. Luồng phân công và thời điểm cấp bài

### 6.1. Chuỗi quyết định

1. **Khóa phạm vi hồ sơ:** xác nhận đúng kết quả, bằng chứng, chính sách và chương trình áp dụng.
2. **Đề xuất người chấm:** ghi vai trò, vòng chấm, điều kiện chuyên môn, lịch sử tham gia và thời hạn.
3. **Kiểm tra độc lập:** kiểm tra các cặp trách nhiệm, người chấm cũ và xung đột đã biết.
4. **Duyệt phân công:** một người khác có thẩm quyền duyệt toàn bộ đội hình hoặc trả lại có lý do.
5. **Mời xác nhận nhiệm vụ:** ứng viên nhận thông tin tối thiểu để xác nhận khả năng làm và khai báo xung đột.
6. **Cấp quyền và gói bài:** chỉ sau khi đủ điều kiện bắt đầu chấm; ghi nhận phiên bản tài liệu được giao.
7. **Chấm và nộp độc lập:** mỗi người nộp bản chấm của mình; không tự thay bản chấm của người khác.
8. **Kiểm tra đủ đầu ra:** đủ số lượng bản chấm có hiệu lực, đủ biểu mẫu và điều kiện xem xét kết quả.
9. **Chuyển bước chuyên môn hoặc duyệt kết quả:** phân công bổ sung khi có căn cứ; chưa cập nhật điểm ở bước phân công.

Mời xác nhận không nhất thiết phải tiết lộ toàn bộ bài làm. Nếu ứng viên từ chối, hệ thống phải ghi được lý do, thu hồi quyền đã cấp và chuyển lại bước tìm người, thay vì giả định việc gửi lời mời là đã có người chấm.

```mermaid
flowchart TD
    A["Khóa phạm vi PK-005 và chính sách áp dụng"] --> B["E đề xuất hai người chấm"]
    B --> C{"Đủ chuyên môn và độc lập?"}
    C -->|Không hoặc thiếu bằng chứng| D["Trả lại có lý do hoặc xử lý thiếu người"]
    D --> B
    C -->|Có| E["F kiểm tra lại và duyệt phân công"]
    E --> F{"Người chấm nhận và khai báo hợp lệ?"}
    F -->|Từ chối hoặc có xung đột| G["Giữ nhiệm vụ cũ và đề xuất người thay"]
    G --> B
    F -->|Có| H["Cấp đúng gói bài và chấm độc lập"]
    H --> I{"Đủ hai bản chấm hiệu lực?"}
    I -->|Chưa| J["Theo dõi hạn hoặc thay người theo thẩm quyền"]
    J --> I
    I -->|Đủ| K{"Chênh lệch lớn hơn 0,5?"}
    K -->|Có| L["Phân công xem xét chuyên môn bổ sung"]
    K -->|Không| M["Người có thẩm quyền duyệt kết quả"]
    L --> M
    M --> N["Bộ phận riêng áp dụng quyết định đúng phiên bản"]
```

Sơ đồ thể hiện luồng của An Minh, không phải một công thức chọn điểm. Nhánh chờ đủ bản chấm không cho phép người giám sát tự nộp thay; nếu phải thay người thì quay lại kiểm tra, duyệt và cấp bài bằng nhiệm vụ mới như nhánh G.

### 6.2. Trạng thái hồ sơ khác trạng thái từng nhiệm vụ

Một hồ sơ có thể có hai nhiệm vụ chấm đang ở trạng thái khác nhau. Không dùng một ô “đã phân công” để che mất việc một trong hai người chưa nhận.

| Trạng thái nhiệm vụ | Ý nghĩa | Điều kiện chuyển chính |
|---|---|---|
| Đề xuất | Có ứng viên, chưa có quyết định giao hợp lệ | Duyệt bởi đúng thẩm quyền |
| Đã duyệt, chờ nhận | Quyết định phân công hợp lệ, người chấm chưa xác nhận | Chấp nhận và hoàn thành khai báo bắt buộc |
| Đã nhận | Có cam kết thực hiện và được cấp gói bài phù hợp | Bắt đầu chấm |
| Đang chấm | Có hoạt động chuyên môn trong phạm vi được giao | Nộp bản chấm |
| Đã nộp | Bản chấm đã khóa theo quy tắc nộp | Chỉ sửa qua yêu cầu hiệu chỉnh có lưu phiên bản |
| Từ chối | Không nhận nhiệm vụ; chưa có bản chấm có hiệu lực | Đề xuất người thay bằng nhiệm vụ mới |
| Thu hồi | Nhiệm vụ không còn hiệu lực, kèm lý do và quyền bị thu hồi | Không khôi phục âm thầm như chưa từng thu hồi |

“Quá hạn” có thể là cờ theo dõi trên nhiệm vụ đã nhận hoặc đang chấm, không nhất thiết là một trạng thái chấm riêng. Quyết định này cần nhất quán để tránh nhiệm vụ vừa “đã nộp” vừa bị coi là đang chờ nộp.

Không xóa dòng phân công cũ khi đổi người. Tạo nhiệm vụ mới, ghi nhiệm vụ bị thay thế và căn cứ. Một bản chấm từ nhiệm vụ đã bị thu hồi không được tự tính là bản chấm hợp lệ của đội hình hiện tại.

## 7. Tách quyền xem để giữ tính độc lập

### 7.1. Gói tài liệu theo vai trò

| Dữ liệu | Người chấm vòng độc lập | Người duyệt kết quả | Cán bộ cập nhật điểm |
|---|---|---|---|
| Bài làm và mã hồ sơ được cấp | Có, đúng gói bài | Có khi cần đối chiếu | Không mặc định cần toàn bộ bài |
| Đề và hướng dẫn chấm đúng phiên bản | Có | Có khi cần đối chiếu | Không cần để thực hiện quyết định cập nhật |
| Danh tính người học | Theo chính sách, ưu tiên ẩn khi không cần | Theo nhiệm vụ và phạm vi cấp quyền | Cần định danh đúng kết quả trong hệ thống |
| Điểm cũ | Theo chính sách của loại phúc khảo | Có | Có phiên bản trước và sau trong quyết định |
| Bản chấm của người còn lại trước khi cùng nộp | Không, trong tình huống AM-PK/2026.2 | Chưa dùng để duyệt khi chưa đủ đầu ra | Không |
| Quyết định kết quả đã duyệt | Không phải đầu vào của vòng chấm độc lập | Có | Có, đây là căn cứ cập nhật |

Ẩn danh, chấm độc lập và tách trách nhiệm là ba cơ chế khác nhau. Ẩn tên sinh viên không ngăn hai người chấm xem bản chấm của nhau; giấu điểm cũ không ngăn người chấm tự duyệt kết quả. Cần kiểm soát từng mục tiêu riêng.

### 7.2. Mọi kênh truy cập đều thuộc phạm vi kiểm soát

Nếu màn hình giấu nhận xét nhưng tệp xuất hoặc thông báo gửi kèm đầy đủ nhận xét của người còn lại, tính độc lập đã bị phá vỡ. Kiểm tra cả màn hình, tệp tải xuống, bản in, liên kết chia sẻ và quyền của thư mục lưu bài.

Cần quy định cách giao nhận và xử lý bản tải về. Thu hồi quyền trực tuyến không đồng nghĩa xóa được một bản đã tải; phải ghi nhận sự cố, hướng dẫn xử lý theo cơ sở và đánh giá ảnh hưởng đến tính độc lập. Không chỉ gắn một nhãn “đã thu hồi” rồi coi rủi ro đã biến mất.

Bản chấm đã nộp phải được giữ nguyên nội dung và tác giả. Nếu cho phép hiệu chỉnh, tạo phiên bản mới có lý do, người yêu cầu và lịch sử trước/sau; không nhờ cán bộ cập nhật điểm chỉnh hộ nhận xét của người chấm.

## 8. Ngoại lệ và thay đổi người chấm

| Tình huống | Cách xử lý nghiệp vụ phù hợp |
|---|---|
| Ứng viên không đủ chuyên môn | Không cho duyệt; tìm người đủ điều kiện hoặc xin nguồn chuyên môn khác theo thẩm quyền |
| Thiếu người độc lập trong đơn vị | Chuyển ngoại lệ có chủ sở hữu và hạn xử lý; xem xét mời người ngoài đơn vị nếu chính sách cho phép |
| Người chấm báo bận trước khi nhận | Ghi từ chối, phân công người thay; chưa tính là đủ số người |
| Người chấm quá hạn | Nhắc hoặc chuyển cấp theo chính sách; quyết định gia hạn/thu hồi có lý do, không tự nộp thay |
| Phát hiện xung đột sau khi đã xem bài | Tạm dừng nhiệm vụ, ngừng cấp thêm tài liệu, chuyển người có thẩm quyền đánh giá; quyết định có dùng bản chấm hay không phải được lưu |
| Một người đã nộp, người còn lại phải thay | Giữ kín bản chấm đã nộp với người thay; kiểm tra lại số bản chấm hợp lệ khi hoàn tất |
| Lộ bản chấm của nhau | Ghi sự cố và đánh giá tính độc lập; không cho hai người chỉ xác nhận “vẫn khách quan” để tự kết thúc |
| Hai điểm chênh vượt ngưỡng | Tạo yêu cầu xem xét bổ sung và phân công người thứ ba đúng chính sách, không nhờ cán bộ nhập điểm chọn một trong hai |
| Người thứ ba không thể tiếp tục | Thay bằng nhiệm vụ mới có phê duyệt, bảo toàn lịch sử người cũ và phạm vi đã tiếp cận |
| Cùng kết quả đã có luồng sửa sai khác | Chặn áp dụng thay đổi chồng chéo; xác định luồng quyết định chính và quan hệ giữa các hồ sơ |

“Thiếu nhân sự” là một blocker vận hành, không tự tạo quyền vượt quy tắc. Nếu chính sách thật sự cho phép ngoại lệ, cần chỉ rõ điều khoản, người có quyền chấp thuận, điều kiện bù đắp và bằng chứng phê duyệt. Một ô chọn “bỏ qua kiểm tra” cho mọi quản trị viên không thay thế được quy định ngoại lệ.

Khi một quyết định phân công đang chờ duyệt nhưng danh sách người chấm cũ hoặc tư cách của ứng viên thay đổi, cần kiểm tra lại tại thời điểm duyệt. Khi người chấm nhận nhiệm vụ, cũng cần kiểm tra những điều kiện còn có thể thay đổi trước khi cấp bài. Không chỉ dựa vào kết quả kiểm tra lúc lập nháp.

## 9. Dữ liệu cần giữ để giải trình được việc phân công

Một bản ghi phân công có ích cần trả lời được sáu nhóm câu hỏi:

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Đích được chấm | Cơ sở, hồ sơ, học phần, lớp học phần, kỳ học, lần đăng ký, lần thi, thành phần điểm, phiên bản kết quả |
| Căn cứ áp dụng | Chương trình và khóa áp dụng, chính sách phúc khảo và phiên bản, loại phúc khảo, căn cứ ngoại lệ nếu có |
| Danh tính và trách nhiệm | Người đề xuất, người duyệt, người được giao, vai trò chấm, vòng chấm, nhiệm vụ bị thay nếu có |
| Điều kiện phân công | Căn cứ đủ chuyên môn, kết quả kiểm tra tham gia chấm cũ, khai báo xung đột, khả năng hoàn thành |
| Tài liệu được giao | Mã bài/đề, phiên bản hướng dẫn chấm, định danh gói bài, danh mục tài liệu, mức ẩn danh và quyền xem |
| Tiến trình và dấu vết | Thời điểm đề xuất/duyệt/nhận/nộp/thu hồi, hạn thực hiện, lý do thay đổi, bản chấm liên kết, lịch sử truy cập cần thiết |

Dữ liệu nhạy cảm trong khai báo xung đột có quyền truy cập hẹp hơn dữ liệu tiến độ. Nhật ký cần giữ danh tính thực hiện và danh tính được đại diện khi có ủy quyền.

Không cần chép điểm vào mọi bản ghi nhiệm vụ. Cần liên kết đến đúng phiên bản kết quả và bản chấm có hiệu lực, để không xuất hiện ba con số khác nhau cùng được gọi là “điểm chính thức”.

### Các bất biến cần bảo toàn

- Hồ sơ và nhiệm vụ luôn trỏ đến cùng đối tượng điểm; đổi sang lần thi khác phải được xem xét như thay đổi phạm vi, không sửa mã đích tùy ý.
- Một vai trò chấm trong một vòng không có hai nhiệm vụ đang hiệu lực mâu thuẫn với nhau.
- Hai người chấm bắt buộc là hai cá nhân khác nhau, không chỉ hai tài khoản.
- Chưa đủ số bản chấm hợp lệ thì chưa được chuyển sang duyệt kết quả, trừ luồng ngoại lệ được chính sách cho phép.
- Phân công được duyệt không làm thay đổi điểm học phần, tín chỉ tích lũy hoặc điều kiện tốt nghiệp.
- Nộp lại cùng một thao tác không tạo thêm người chấm, vòng chấm hay bản chấm có hiệu lực ngoài ý muốn.
- Khi áp dụng quyết định điểm ở bước sau, kết quả hiện tại phải còn khớp phiên bản được quyết định xử lý; nếu đã đổi, phải giải quyết xung đột thay vì ghi đè.

## Sản phẩm mẫu: phân công và xử lý hồ sơ PK-005 đầu-cuối

### 10.1. Danh sách ứng viên

Hồ sơ PK-005 đã được tiếp nhận hợp lệ theo AM-PK/2026.2. Chương trình CNTT-K2024/v1.2 xác nhận CSDL201 và cấu trúc 40% quá trình, 60% cuối kỳ. Người học yêu cầu xem lại **điểm cuối kỳ của THI-041-CK**, không yêu cầu xem lại điểm quá trình.

| Cá nhân | Thông tin liên quan | Đánh giá cho PK-005 |
|---|---|---|
| Giảng viên A | Đủ chuyên môn, đã chấm ban đầu THI-041-CK | Không được chấm phúc khảo theo chính sách ví dụ |
| Giảng viên B | Đủ chuyên môn, không tham gia chấm ban đầu, xác nhận không xung đột | Ứng viên hợp lệ |
| Giảng viên C | Đủ chuyên môn, không tham gia chấm ban đầu, có thể hoàn thành trong hạn | Ứng viên hợp lệ sau khai báo bắt buộc |
| Giảng viên D | Không tham gia chấm cũ, nhưng chưa được công nhận chuyên môn phù hợp | Chưa đủ điều kiện |
| Cán bộ E | Có quyền đề xuất phân công, không tham gia chấm | Có thể đề xuất B và C |
| Cán bộ F | Có quyền duyệt phân công, không phải E/B/C | Có thể duyệt sau khi kiểm tra đủ căn cứ |

E đề xuất B và C. F duyệt. B nhận và hoàn thành khai báo; C chưa xác nhận. Lúc này hồ sơ **chưa có đủ hai người sẵn sàng chấm**, dù đã có hai dòng phân công được duyệt. Không báo “đã đủ người chấm” nếu chỉ đếm số lời mời.

Sau khi C xác nhận đủ điều kiện, hai người được cấp cùng gói bài đúng mã đề D02, cùng phiên bản hướng dẫn chấm, nhưng không xem đầu ra của nhau.

### 10.2. Xử lý chênh lệch và ranh giới duyệt điểm

B nộp điểm 6,5; C nộp điểm 7,5. Chênh lệch là:

```text
|6,5 - 7,5| = 1,0 > 0,5
```

Theo AM-PK/2026.2, không được tự lấy trung bình thành 7,0. Hồ sơ phải sang xem xét chuyên môn bổ sung. Người thứ ba phải được phân công hợp lệ; quyền xem các bản chấm trước của người này được cấu hình theo chính sách dành cho **vòng bổ sung**, không kế thừa máy móc quyền của vòng độc lập đầu tiên.

Sau bước bổ sung, giả sử người có thẩm quyền ban hành quyết định kết quả cuối kỳ là 7,0. Đây là một dữ kiện minh họa của quyết định chuyên môn, không phải kết quả mặc định của phép tính trung bình.

Cán bộ cập nhật điểm chỉ được áp dụng quyết định đó lên **DIEM-041-CK**, với kiểm tra phiên bản. Không cập nhật điểm của một lần thi lại khác hoặc DK-118 là lần học lại nếu đang có.

### 10.3. Kiểm chứng tác động bằng chương trình của khóa

Giả sử điểm quá trình của DK-041 là 8,0. Chỉ để minh họa kiểm chứng công thức của chương trình CNTT-K2024/v1.2, trước quy tắc làm tròn:

```text
Trước quyết định: 8,0 × 40% + 6,0 × 60% = 6,8
Sau quyết định:   8,0 × 40% + 7,0 × 60% = 7,4
```

Phép tính này chỉ xảy ra sau quyết định có hiệu lực và bước cập nhật hợp lệ. Không dùng điểm do B vừa nộp để đổi tổng điểm ngay khi C còn đang chấm.

Việc tổng điểm thay đổi có ảnh hưởng đến trạng thái đạt, học phần tiên quyết, kế hoạch học lại hoặc xét tốt nghiệp hay không còn phụ thuộc chương trình và chính sách học vụ của khóa. Bộ phận phúc khảo phải chuyển đúng sự kiện kết quả đã thay đổi cho bước xử lý liên quan, không tự cấp tín chỉ hoặc tự hủy lần đăng ký học lại.

Nếu điểm mới làm người học đủ điều kiện tiên quyết thì lần đăng ký tiếp theo vẫn phải kiểm tra trùng lịch, tranh suất cuối và danh sách chờ theo nghiệp vụ đăng ký riêng. Quyết định phúc khảo không phải lệnh giữ suất, chèn người vào lớp hoặc bỏ qua hàng chờ.

Nếu đã tồn tại DK-118, cần áp dụng quy tắc chọn kết quả giữa các lần đăng ký của cơ sở. Nếu người học có kết quả công nhận tín chỉ từ một cơ sở khác, không tự lấy hồ sơ phúc khảo nội bộ này làm căn cứ sửa quyết định công nhận. Phải phân biệt nguồn kết quả và thẩm quyền của từng hồ sơ.

### 10.4. Bộ đầu ra nghiệp vụ hoàn chỉnh

Bổ sung cho ví dụ này: giảng viên G đủ chuyên môn và độc lập được F duyệt làm người xem xét bổ sung; cán bộ H có thẩm quyền duyệt kết quả, không phải người chấm và không phải người cập nhật; cán bộ I chỉ cập nhật quyết định đã duyệt. G, H, I là ba cá nhân khác nhau và không phải A/B/C/E/F. Kết quả 7,0 vẫn là giả định của quyết định chuyên môn, không phải quy tắc tính tự động.

| Đầu ra | Nội dung đã chốt cho PK-005 | Bằng chứng nghiệm thu |
|---|---|---|
| Phiếu khóa phạm vi | An Minh; CNTT-K2024/v1.2; AM-PK/2026.2; DK-041; CSDL201-26A; HK1-2026; THI-041-CK/D02; DIEM-041-CK/v1 | Đối chiếu được gói bài và hướng dẫn chấm; không lẫn DK-118 |
| Quyết định phân công vòng độc lập | E đề xuất B/C; F duyệt; mỗi người một nhiệm vụ, một vị trí chấm | Danh tính khác nhau; có căn cứ chuyên môn, kiểm tra chấm cũ, khai báo và thời điểm nhận |
| Biên bản giao nhận | B và C nhận cùng phiên bản gói bài D02 sau khi đạt điều kiện | Ghi người nhận, phiên bản tài liệu, thời điểm cấp; không lộ bản chấm của nhau |
| Hai bản chấm độc lập | B: 6,5; C: 7,5; mỗi bản có nhận xét và tác giả, nhiệm vụ hiệu lực | Đủ hai người và hai đầu ra; bản đã nộp được khóa, không đổi tác giả |
| Yêu cầu bổ sung | Chênh 1,0 lớn hơn 0,5; F duyệt G theo thẩm quyền, G nhận nhiệm vụ và hoàn tất xem xét | Có nhiệm vụ vòng bổ sung, căn cứ giao và phạm vi quyền xem riêng; không dùng quyền của B/C cho G một cách mặc định |
| Quyết định kết quả | H căn cứ hồ sơ đủ đầu ra, ban hành kết quả cuối kỳ 7,0 cho DIEM-041-CK/v1 | Có người quyết định, căn cứ, thời điểm hiệu lực và kết quả đích; không diễn giải 7,0 là trung bình mặc định |
| Biên bản áp dụng | I đối chiếu phiên bản hiện tại còn là v1, tạo v2 có điểm cuối kỳ 7,0 | Giữ v1 = 6,0; liên kết quyết định, lịch sử trước/sau và người cập nhật; tổng hợp DK-041 thành 7,4 trước làm tròn |
| Bàn giao tác động học vụ | Chuyển thông tin kết quả DK-041 thay đổi để đánh giá theo CNTT-K2024/v1.2 và chính sách học vụ áp dụng | Không tự hủy DK-118, không sửa kết quả lần thi khác, không tự điều chỉnh quyết định công nhận tín chỉ |

**Tiêu chí chấp nhận gắn với bộ đầu ra:**

1. **Given** PK-005 đang dùng AM-PK/2026.2 và E đã đề xuất B/C, **When** E dùng vai trò khác để tự duyệt, **Then** từ chối vì vẫn cùng danh tính; không tạo quyền xem bài từ yêu cầu bị từ chối.
2. **Given** B đã nhận nhưng C chưa hoàn thành khai báo, **When** kiểm tra mức sẵn sàng, **Then** chỉ ghi B sẵn sàng, C chờ nhận; không kết luận đủ hai người và không cấp bài cho C.
3. **Given** hai bản chấm hiệu lực có điểm 6,5 và 7,5, **When** kiểm tra chênh lệch, **Then** tạo yêu cầu xem xét bổ sung, giữ nguyên điểm chính thức 6,0 cho đến khi có quyết định được áp dụng hợp lệ.
4. **Given** H đã quyết định 7,0 cho v1 nhưng một luồng sửa sai khác đã tạo v2, **When** I yêu cầu áp dụng, **Then** dừng để đối chiếu xung đột; không ghi đè v2 hoặc tự tạo kết quả mới từ quyết định đã lệch phiên bản.

**Bốn điểm phân tích thiết kế:**

1. Khóa toàn bộ chuỗi định danh và căn cứ chính sách để ngăn áp dụng quyết định cho nhầm lần học lại hoặc phiên bản chương trình khác khóa.
2. Tách quyết định phân công khỏi việc nhận nhiệm vụ: quyền chuyên môn trên giấy không thay thế khai báo xung đột và khả năng thực hiện tại lúc cấp bài.
3. Tách đầu ra chuyên môn khỏi quyết định điểm để người nhập điểm không tự chọn trung bình, điểm cao nhất hoặc thay nhận xét của giảng viên.
4. Giữ nhiệm vụ và kết quả theo phiên bản để giải trình người đã xem bài và phát hiện hai luồng cùng sửa điểm, thay vì che lịch sử bằng thao tác đổi người hoặc ghi đè.

**Nhánh ngoại lệ thay thế cho luồng thuận lợi, không cộng dồn:** Nếu C phát hiện xung đột sau khi tải bài, tạm dừng nhiệm vụ C và quyền truy cập còn lại, lưu phạm vi đã tải và chuyển đánh giá sự cố. Không coi thu hồi quyền là đã thu hồi bản tải về. Cơ sở quyết định hiệu lực đầu ra và người thay theo chính sách; người thay không xem bản chấm B trước khi nộp trong vòng độc lập. Kiểm tra lại đủ hai bản chấm hiệu lực rồi mới xét ngưỡng, không dùng bản C đã bị loại để đủ số lượng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Đổi tên vai trò là đã tách trách nhiệm | Một người dùng vai Trưởng bộ môn để duyệt rồi vai Giảng viên để chấm; danh tính không đổi nên kiểm soát bị vô hiệu | Chỉ so vai trò → so danh tính cá nhân, cả ủy quyền, với các cặp cấm trên cùng hồ sơ trước mỗi quyết định |
| Chỉ cần không phải giảng viên đứng lớp | Người đứng lớp chưa chắc đã chấm; người ngoài lớp vẫn có thể đã tham gia chấm cũ, gây phân công thiếu độc lập | Lọc theo người đứng lớp → đối chiếu lịch sử tham gia thực tế của đúng bài và định nghĩa nhóm chấm cũ trong chính sách; thiếu dữ liệu thì xác minh |
| Có hai điểm là có đủ hai bản chấm | Có thể là một người dùng hai tài khoản, hai phiên bản của một bản hoặc bản thuộc nhiệm vụ đã thu hồi | Đếm dòng điểm → đếm hai cá nhân hợp lệ, hai nhiệm vụ hiệu lực và hai đầu ra độc lập được yêu cầu |
| Phúc khảo xong là ghi đè điểm | Nhầm đầu ra chuyên môn với quyết định có thẩm quyền; có thể sửa điểm khi chưa đủ bản chấm hoặc áp dụng sai phiên bản | Người chấm nhập điểm chính thức → chấm và nộp riêng, duyệt kết quả riêng, cập nhật theo quyết định và kiểm tra phiên bản; tăng, giảm hay giữ nguyên theo chính sách |
| Đổi người bằng sửa trường phụ trách | Mất dấu người đã xem bài, căn cứ thay đổi và hiệu lực bản chấm cũ; lịch sử G bị gán thành lịch sử C | Sửa C thành G → giữ nhiệm vụ C, lưu lý do/hiệu lực đầu ra/quyền đã cấp, tạo nhiệm vụ G liên kết nhiệm vụ bị thay và duyệt lại |
| Luôn dùng chính sách mới nhất | Bản mới có thể dành cho loại hình hoặc mốc tiếp nhận khác, làm đổi điều kiện giữa hồ sơ đang xử lý | Lấy cấu hình hiện tại → lưu AM-PK/2026.2 cùng căn cứ hiệu lực/chuyển tiếp của PK-005; không tự đổi chương trình của khóa |

## 12. Tình huống kiểm thử nghiệp vụ

| Mã | Dữ kiện và hành động | Kết quả mong đợi trong bối cảnh An Minh |
|---|---|---|
| PC-01 | Chọn A, người đã chấm ban đầu đúng bài | Không cho duyệt phân công; nêu căn cứ không độc lập |
| PC-02 | E đề xuất và tự duyệt dưới một vai trò khác | Chặn theo danh tính, không theo tên vai trò |
| PC-03 | B có hai tài khoản được chọn cho hai vị trí chấm | Không coi là hai người; yêu cầu ứng viên khác |
| PC-04 | B đã nhận, C chưa nhận | Chưa báo đủ người sẵn sàng; không coi lời mời là bản chấm |
| PC-05 | B đang chấm tìm cách mở nhận xét nháp của C | Từ chối quyền xem theo chính sách vòng độc lập |
| PC-06 | C từ chối, cán bộ giao người thay | Giữ nhiệm vụ C, tạo nhiệm vụ mới và kiểm tra lại điều kiện trước cấp bài |
| PC-07 | C bị thu hồi nhưng gửi bản chấm muộn | Lưu việc tiếp nhận theo quy trình, không tự tính bản chấm đó là đầu ra hiệu lực |
| PC-08 | Hai điểm là 6,5 và 7,0 | Chênh đúng 0,5, không kích hoạt vòng bổ sung theo ngưỡng ví dụ; vẫn cần duyệt kết quả |
| PC-09 | Hai điểm là 6,5 và 7,5 | Chuyển bước xem xét bổ sung; không tự tính trung bình để cập nhật |
| PC-10 | Gửi lặp yêu cầu duyệt cùng phân công | Không tạo thêm nhiệm vụ hoặc quyền truy cập ngoài quyết định đã duyệt |
| PC-11 | Điểm chính thức đã được thay bởi hồ sơ khác trước bước áp dụng | Dừng cập nhật để giải quyết xung đột phiên bản; không ghi đè |
| PC-12 | Chọn hướng dẫn chấm D01 cho bài mã đề D02 | Không cấp gói bài để chấm; yêu cầu xác minh đúng tài liệu |
| PC-13 | Đổi chương trình khóa 2024 sang bản dành cho khóa 2026 khi tính tác động | Không chấp nhận nếu không có quyết định chuyển chương trình hợp lệ |
| PC-14 | Thiếu dữ liệu đầy đủ về nhóm chấm ban đầu | Yêu cầu xác minh, không suy ra ứng viên độc lập |
| PC-15 | Xuất tệp để lộ bản chấm của người còn lại | Ghi nhận vi phạm quyền xem và chuyển đánh giá ảnh hưởng, dù màn hình chính vẫn che dữ liệu |

Ngoài đường đi thuận lợi, cần kiểm tra thời điểm gần nhau: một cán bộ đang duyệt người C trong khi cán bộ khác thu hồi tư cách của C; hoặc hai cán bộ đồng thời tạo người thay cho cùng một vị trí. Kết quả cuối phải có một đội hình hiệu lực rõ ràng, không chỉ hai thông báo “thành công”.

## Bài thực hành

Các bài là **những nhánh độc lập**, không cộng dồn quyết định hay nhân sự từ bài trước. Mỗi bài dùng cơ sở An Minh, chương trình CNTT-K2024/v1.2 và AM-PK/2026.2 đã mô tả.

1. **Khóa phạm vi và chọn ứng viên.** PK-005 yêu cầu DIEM-041-CK/v1 của DK-041, THI-041-CK, mã đề D02. A đủ chuyên môn nhưng đã chấm ban đầu; B/C đủ chuyên môn, chưa chấm cũ và không xung đột; D chưa có căn cứ đủ chuyên môn. E đề xuất, F duyệt. Đầu ra: ghi chuỗi định danh có lớp/kỳ học, bảng chọn hoặc loại bốn ứng viên và hai điều kiện còn phải kiểm tra trước khi cấp bài.
2. **Biên chênh lệch.** Trong một nhánh, B và G là hai người chấm vòng độc lập đã được duyệt/nhận hợp lệ, lần lượt nộp 6,5 và 7,0; G không đồng thời là người xem xét bổ sung trong nhánh này. Cán bộ cập nhật đề nghị nhập ngay 6,75. Đầu ra: tính chênh lệch, kết luận có kích hoạt vòng bổ sung không, chỉ rõ bước còn thiếu và trạng thái điểm 6,0 hiện tại.
3. **Xung đột khi ủy quyền.** Trong nhánh khác, F được ủy quyền tạm thời duyệt kết quả PK-005, đồng thời được đề xuất làm người thứ ba. Có người đề nghị tạo tài khoản chấm riêng cho F. Đầu ra: kết luận hợp lệ hay không, nêu cặp trách nhiệm bị vi phạm và phương án bố trí người thay mà không tự chọn điểm mới.
4. **Thay người sau khi tải bài.** F đã duyệt B/C; B đã nộp, C tải bài rồi phát hiện xung đột trước khi nộp. E muốn sửa tên người phụ trách C thành G trên nhiệm vụ cũ. Đầu ra: lập danh sách dữ liệu phải giữ, quyết định cần có trước khi G xem bài, quyền G không được có và điều kiện để tính đủ hai bản chấm hiệu lực.
5. **Bàn giao sau quyết định và xung đột phiên bản.** Người học có DK-118 học lại CSDL201; quyết định phúc khảo đã duyệt chỉ định DIEM-041-CK/v1 của DK-041 từ 6,0 thành 7,0, điểm quá trình 8,0 không đổi. Đầu ra: nêu kết quả trực tiếp được cập nhật, tính tổng trước/sau trước làm tròn, liệt kê việc chuyển xử lý học vụ riêng. Thêm một nhánh biên độc lập: nếu lúc áp dụng kết quả đã là v2 do hồ sơ sửa sai khác, xác định có được ghi đè không và phải làm gì.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Định danh và ứng viên:** An Minh → CNTT-K2024/v1.2 → DK-041 → CSDL201-26A/HK1-2026 → THI-041-CK/D02 → thành phần cuối kỳ → DIEM-041-CK/v1 → PK-005. Loại A vì đã chấm cũ; B/C đủ căn cứ để đề xuất; chưa chọn D vì thiếu điều kiện chuyên môn, không vì ít việc mà bỏ cổng này. Trước cấp bài kiểm tra lại tư cách và tách trách nhiệm còn hợp lệ, đồng thời yêu cầu người chấm nhận nhiệm vụ/hoàn thành khai báo bắt buộc. E không tự duyệt; F phải duyệt trước cấp quyền. Chuỗi định danh tránh giao nhầm bài của lần đăng ký khác.
2. **Ngưỡng không phải công thức chọn điểm:** Chênh lệch là 0,5, không lớn hơn 0,5 nên không kích hoạt vòng bổ sung theo ngưỡng An Minh. Chưa có căn cứ chọn 6,75: hai bản chấm chỉ là đầu vào. Cần người có thẩm quyền duyệt kết quả rồi áp dụng đúng quyết định và phiên bản; điểm chính thức hiện vẫn là 6,0 khi chưa có bước áp dụng hợp lệ. Không được suy ra quy tắc lấy trung bình từ điều kiện không vượt ngưỡng.
3. **Ủy quyền không đổi danh tính:** Không hợp lệ vì F đồng thời là người duyệt kết quả và người chấm bổ sung của cùng hồ sơ, trái AM-PK/2026.2. Tài khoản khác vẫn là F. Giữ F ở một vai trò và bố trí cá nhân khác đủ điều kiện cho vai trò còn lại; cập nhật phân công/ủy quyền có căn cứ, kiểm tra lại các cặp không tương thích. Không sửa số điểm để giải quyết một xung đột nhân sự.
4. **Bảo toàn dấu vết khi thay người:** Giữ nhiệm vụ C, lịch sử đã tải bài, khai báo xung đột với quyền xem hạn chế, lý do tạm dừng/thu hồi và quyết định về hiệu lực đầu ra nếu có. Xử lý bản đã tải theo quy trình sự cố, không coi thu hồi trực tuyến là đã xóa bản sao. Tạo nhiệm vụ thay thế cho G, liên kết nhiệm vụ cũ, kiểm tra chuyên môn/độc lập, phê duyệt và nhận/khai báo trước khi cấp đúng gói bài. Không cho G xem bản chấm B trước khi G nộp theo vòng độc lập. Chỉ đếm hai cá nhân, hai nhiệm vụ và hai bản chấm có hiệu lực sau khi xử lý xung đột; không sửa lịch sử C thành G để đủ số lượng.
5. **Phạm vi áp dụng và bàn giao:** Chỉ cập nhật DIEM-041-CK từ v1 sang phiên bản mới nếu v1 còn là phiên bản hiện hành và quyết định còn hiệu lực. Tổng DK-041 trước làm tròn: 8,0 × 40% + 6,0 × 60% = 6,8; sau: 8,0 × 40% + 7,0 × 60% = 7,4. Không xóa hoặc hủy DK-118. Chuyển kiểm tra lựa chọn kết quả giữa các lần học, điều kiện tiên quyết, học tiếp/xét tốt nghiệp theo chính sách khóa; đăng ký mới vẫn kiểm tra lịch, suất và hàng chờ. Công nhận tín chỉ từ nguồn khác cần hồ sơ/thẩm quyền riêng. Nếu đã có v2 từ luồng sửa sai khác, dừng ghi đè, lưu xung đột và chuyển đối chiếu quyết định với trạng thái mới; quyết định trỏ v1 không tự hợp thức hóa việc sửa v2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã sinh viên và mã học phần chưa đủ để xác định đối tượng cần phân công phúc khảo?
2. Ẩn danh bài làm, chấm độc lập và tách trách nhiệm khác nhau ở mục tiêu kiểm soát nào?
3. Không tìm thấy dữ liệu người chấm ban đầu có chứng minh một ứng viên độc lập không? Vì sao?
4. Một nhiệm vụ đã duyệt có đồng nghĩa người chấm đã nhận và có quyền xem mọi tài liệu không?
5. Vì sao phải kiểm tra lại tư cách khi duyệt và khi cấp bài, thay vì chỉ lúc lập đề xuất?
6. Nếu tệp xuất lộ bản chấm của người còn lại nhưng màn hình đã che, quy trình có còn đáp ứng yêu cầu vòng chấm độc lập không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người học có thể học lại cùng học phần và thi nhiều lần trong một lần đăng ký. Cần chỉ đúng lần đăng ký, lần thi, thành phần và phiên bản kết quả cùng lớp/kỳ, nếu không sẽ phân công đúng môn nhưng sai bài cần xem xét.
2. Ẩn danh hạn chế nhận biết người học; chấm độc lập hạn chế ảnh hưởng giữa các đầu ra chuyên môn; tách trách nhiệm ngăn một người kiểm soát các quyết định không tương thích. Một cơ chế không thay thế hai cơ chế còn lại.
3. Không. Thiếu dữ liệu là chưa đủ căn cứ xác nhận, không phải bằng chứng không tham gia. Cần xác minh nhóm chấm cũ và chỉ cho phép khi kiểm tra đủ theo chính sách.
4. Không. Duyệt là quyết định giao; nhận là cam kết và hoàn thành điều kiện trước cấp bài. Quyền xem còn phụ thuộc vai trò, vòng chấm và phạm vi gói tài liệu, không phải quyền xem toàn hồ sơ.
5. Tư cách, lịch sử tham gia hoặc khai báo xung đột có thể thay đổi trong khi đề xuất chờ xử lý. Kiểm tra lại tại điểm phát sinh quyết định/quyền xem ngăn dùng kết quả kiểm tra đã lỗi thời để cấp bài.
6. Không. Kiểm soát tính độc lập bao phủ mọi kênh, không chỉ giao diện. Cần ghi sự cố, hạn chế lan truyền và chuyển người có thẩm quyền đánh giá ảnh hưởng/hiệu lực bản chấm; không chỉ nhờ hai người tự xác nhận khách quan rồi đóng hồ sơ.

</details>

## Checklist nghiệm thu

- [ ] Đích phân công có đủ lần đăng ký, lớp/kỳ, lần thi, mã đề, thành phần và phiên bản kết quả; đối chiếu gói bài không lệch mã.
- [ ] Hồ sơ lưu cơ sở, chương trình của khóa, chính sách phúc khảo có phiên bản và căn cứ hiệu lực/chuyển tiếp.
- [ ] Từng ứng viên có bằng chứng đủ chuyên môn và kiểm tra đầy đủ nhóm chấm cũ, không coi thiếu dữ liệu là đạt.
- [ ] Các cặp vai trò bị cấm được kiểm tra theo cá nhân, kể cả nhiều tài khoản và ủy quyền, trên cùng hồ sơ.
- [ ] Trước cấp bài đã kiểm tra lại tư cách, quyết định phân công, nhận nhiệm vụ và khai báo xung đột bắt buộc.
- [ ] Quyền xem đúng vòng chấm được kiểm thử trên màn hình, tệp xuất, liên kết, bản in và thông báo; không lộ đầu ra của người còn lại trái chính sách.
- [ ] Thay người giữ nhiệm vụ cũ, phạm vi đã tiếp cận, căn cứ thu hồi, quyết định hiệu lực đầu ra và nhiệm vụ thay thế; bản tải về có xử lý riêng.
- [ ] Đếm đủ cá nhân, nhiệm vụ và bản chấm hiệu lực; bản nộp muộn từ nhiệm vụ thu hồi hoặc gửi lặp không làm tăng số lượng hợp lệ.
- [ ] Hai ca chênh lệch bằng 0,5 và lớn hơn 0,5 cho đúng nhánh AM-PK/2026.2; không tự sinh điểm trung bình khi chưa có quyết định.
- [ ] Người duyệt kết quả không là người chấm/người cập nhật; cập nhật chỉ dùng quyết định có hiệu lực và phiên bản hiện tại khớp đích.
- [ ] Tình huống hai luồng sửa cùng kết quả hoặc hai người cùng tạo người thay không tạo ghi đè hay hai nhiệm vụ hiệu lực cho cùng vị trí.
- [ ] Bàn giao tác động theo chương trình khóa, không tự hủy lần học lại, cấp suất đăng ký, bỏ hàng chờ hoặc sửa quyết định công nhận tín chỉ.

## Điểm chốt

Một phương án phân công tốt phải chứng minh được **đúng người, đúng vai, đúng bài, đúng chính sách và đúng quyền xem**. Việc có đủ hai cái tên chưa đủ: cần đủ người độc lập và đủ bản chấm có hiệu lực của đúng lần thi.

Tách trách nhiệm phải được giữ xuyên suốt từ đề xuất, duyệt phân công, chấm, duyệt kết quả đến cập nhật điểm. Khi thiếu người, thay người hoặc phát sinh chênh lệch, quy trình cần để lại một quyết định có căn cứ thay vì âm thầm nới điều kiện. Và dù bản chấm thay đổi thế nào, tác động đến kết quả học phần và tiến trình học tập chỉ được thực hiện trên chương trình của khóa cùng chính sách học vụ thực sự áp dụng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — tra văn bản và tình trạng hiệu lực tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/) hoặc [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
   Dùng tra cứu khung đánh giá, tính điểm học phần và trách nhiệm quy định cụ thể của cơ sở; khi triển khai phải đối chiếu văn bản còn hiệu lực và quy chế nội bộ, không suy ra quy tắc hai người chấm hay ngưỡng 0,5 từ ví dụ An Minh.
2. **Standards and Guidelines for Quality Assurance in the European Higher Education Area (ESG), 2015, tiêu chuẩn 1.3: Student-centred learning, teaching and assessment** — tra bản chính thức tại [ENQA](https://www.enqa.eu/).
   Dùng tham khảo chất lượng đánh giá: năng lực người đánh giá, áp dụng nhất quán quy trình, đánh giá bởi nhiều người khi có thể và thủ tục khiếu nại chính thức; đây là chuẩn tham chiếu, không thay thế quy định pháp lý/chính sách của cơ sở tại Việt Nam.
3. **NIST SP 800-53 Revision 5, Security and Privacy Controls for Information Systems and Organizations, AC-5 Separation of Duties và AC-6 Least Privilege** — tra tài liệu trên [NIST Computer Security Resource Center](https://csrc.nist.gov/).
   Dùng đối chiếu cách biểu diễn trách nhiệm không tương thích và cấp quyền tối thiểu đối với bài làm/bản chấm; không dùng chuẩn kiểm soát truy cập này để tự quyết số người chấm, điểm cuối cùng hay thẩm quyền học vụ.
