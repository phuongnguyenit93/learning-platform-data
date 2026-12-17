# Lịch làm việc, ngày nghỉ và hiệu lực thay đổi cơ cấu

> **Trọng tâm bài học:** Tính khả dụng từ lịch cơ sở, đơn vị, nhân sự và tài nguyên có hiệu lực tại thời gian phục vụ, không chỉ từ một ô lịch trống. **Nguyên tắc cốt lõi:** Khi công bố ngày nghỉ hoặc chuyển cơ cấu, phải kiểm tra lại công việc bị ảnh hưởng và phân công trách nhiệm mới nhưng không viết lại nguồn gốc lịch sử, quyền truy cập hay trạng thái tiền.

## Mục tiêu học tập

- Phân biệt giờ hoạt động của cơ sở, lịch của đơn vị, ca của nhân sự, khả dụng của phòng hoặc thiết bị và khung tiếp nhận của từng dịch vụ.
- Xác định ngày nghỉ, ngoại lệ và thứ tự áp dụng để tính được khung giờ thực sự có thể đặt.
- Mô tả thay đổi cơ cấu có hiệu lực trong tương lai mà không làm sai dữ liệu lịch sử.
- Đánh giá ảnh hưởng lên lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát thuốc và các khoản viện phí còn xử lý.
- Kiểm chứng xung đột tài nguyên, quyền truy cập và trách nhiệm thanh toán khi lịch hoặc đơn vị thực hiện thay đổi.

## 1. Bối cảnh và phạm vi

Trong cơ sở y tế, một khung giờ còn trống trên màn hình chưa chắc là một khung giờ có thể nhận người bệnh. Cơ sở có thể đang mở cửa nhưng đơn vị thực hiện đã nghỉ; bác sĩ có ca làm nhưng phòng chưa sẵn sàng; lịch hẹn còn mang tên khoa cũ trong khi khoa mới đã tiếp nhận hoạt động. Khi lịch và cơ cấu không cùng một mốc hiệu lực, lỗi thường xuất hiện ở tiếp nhận, thực hiện dịch vụ và đối chiếu viện phí chứ không chỉ ở bước đặt lịch.

Bài học tập trung vào cách phân tích những ràng buộc thời gian đó trong vận hành y tế. Các tình huống và số tiền đều là dữ liệu giả lập, không mô tả quy định pháp luật, chính sách bảo hiểm hay hướng dẫn chẩn đoán, điều trị.

Không cần lặp lại kỹ thuật BA nền tảng. Trọng tâm là những quyết định nghiệp vụ riêng của cơ sở y tế: một đơn vị được tiếp nhận dịch vụ nào vào lúc nào, ai được thực hiện hoặc thay đổi dữ liệu, và chứng từ nào phải giữ nguyên khi tổ chức thay đổi.

### Những đối tượng không được nhập làm một

| Đối tượng | Vai trò trong bài toán thời gian và cơ cấu |
|---|---|
| Hồ sơ người bệnh | Định danh người sử dụng dịch vụ; có thể được đối chiếu và gộp hồ sơ trùng theo quy trình riêng |
| Lịch hẹn | Cam kết hoặc yêu cầu dự kiến về thời gian, dịch vụ, địa điểm và tài nguyên; chưa chứng minh người bệnh đã đến |
| Lượt khám | Một lần tiếp nhận thực tế; có thời điểm bắt đầu, đơn vị tiếp nhận và trạng thái xử lý riêng |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt khám theo quy trình được phép; có thể chờ xếp lịch, đang thực hiện hoặc bị hủy |
| Kết quả | Đầu ra của dịch vụ đã thực hiện; có người lập, người duyệt, phiên bản và mốc phát hành |
| Giao dịch viện phí | Ghi nhận khoản phải thu, đã thu, điều chỉnh hoặc hoàn tiền; không đồng nhất với trạng thái lịch hẹn hay chỉ định |

Đổi một lịch hẹn không tự động tạo lượt khám. Đóng một đơn vị không tự động hủy chỉ định. Gộp hồ sơ người bệnh không tự động giải phóng chỗ đã đặt. Những quan hệ này phải được mô tả tường minh.

## 2. Các lớp lịch phải kết hợp

### 2.1. Không dùng một trường “giờ làm việc” cho mọi nhu cầu

| Lớp lịch | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Cơ sở hoặc địa điểm | Người bệnh được tiếp cận địa điểm vào thời gian nào? | Cơ sở mở từ 07:30 đến 17:00 |
| Đơn vị chuyên môn hoặc vận hành | Đơn vị nhận và xử lý công việc khi nào? | Đơn vị khám tiếp nhận 08:00–12:00 và 13:00–16:00 |
| Nhân sự | Ai được phân công, ở đâu, trong ca nào? | Một bác sĩ chỉ có mặt tại một địa điểm trong cùng khoảng thời gian |
| Phòng, giường hoặc thiết bị | Tài nguyên có thể sử dụng khi nào, công suất bao nhiêu? | Phòng đóng để bảo trì, thiết bị không khả dụng |
| Dịch vụ | Khung tiếp nhận và điều kiện tài nguyên của dịch vụ là gì? | Dịch vụ chỉ nhận đến 15:30 dù đơn vị đóng lúc 16:00 |
| Bộ phận hỗ trợ | Quy trình phụ thuộc có hoạt động không? | Quầy thu phí, nơi trả kết quả, bộ phận cấp phát thuốc có giờ riêng |

Một lịch trực nội bộ không mặc nhiên là lịch mở cho người bệnh đặt hẹn. Có nhân sự trực cũng chưa đủ để công bố mọi dịch vụ đang hoạt động. Nếu một luồng nghiệp vụ được tổ chức riêng, cần xác định riêng đầu vào, tài nguyên và quyền tiếp nhận của luồng đó.

### 2.2. Công thức khả dụng mang tính nghiệp vụ

Có thể mô tả tập khung giờ được phép bằng phép giao:

```text
Khung có thể đặt =
  thời gian cơ sở cho phép tiếp cận
  ∩ lịch tiếp nhận của đơn vị còn hiệu lực
  ∩ lịch cung ứng dịch vụ
  ∩ khả dụng của nhân sự bắt buộc
  ∩ khả dụng của phòng/thiết bị bắt buộc
  trừ các khoảng khóa hoặc nghỉ có hiệu lực
```

Sau phép giao vẫn phải kiểm tra:

1. Toàn bộ khoảng chiếm dụng nằm trong khung cho phép, không chỉ thời điểm bắt đầu.
2. Đơn vị, dịch vụ và các quan hệ phân công đều còn hiệu lực trong khoảng đó.
3. Số chỗ còn lại đủ cho loại lịch cần đặt.
4. Thời hạn đặt trước, giờ chốt nhận, yêu cầu chuẩn bị hoặc khoảng đệm đã được áp dụng.
5. Quyền lợi thanh toán đã được kiểm tra ở mức quy trình yêu cầu; trạng thái chưa xác minh phải hiện rõ.

Nếu một dịch vụ cần nhiều bước nối tiếp, lịch tiếp nhận của bước đầu không chứng minh các bước sau đều có thể hoàn tất trong ngày. Cơ sở phải quyết định cho phép thực hiện qua ngày, chuyển điểm phục vụ hay không nhận lịch đó. Không tự suy ra quyết định từ giờ đóng cửa của một bộ phận.

Sơ đồ sau mô tả cổng kiểm tra theo **chính sách vận hành giả lập** của bài. Nhánh thất bại trả lý do, không tự mở ca hay tự đổi đơn vị:

```mermaid
flowchart TD
    A["Yêu cầu đặt hoặc dời lịch"] --> B["Lấy phiên bản đã phê duyệt theo thời gian phục vụ"]
    B --> C{"Đơn vị và phân công còn hiệu lực?"}
    C -->|Không| X["Chặn xác nhận và trả lý do"]
    C -->|Có| D["Giao các lịch và áp ngoại lệ đúng quyền"]
    D --> E{"Toàn bộ khoảng chiếm dụng hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Kiểm tra công suất và chỗ đã giữ"]
    F --> G{"Còn chỗ khi xác nhận?"}
    G -->|Không| X
    G -->|Có| H["Giữ chỗ và xác nhận nhất quán"]
    H --> I["Lưu phiên bản, tài nguyên và dấu vết"]
    I --> J["Kiểm tra lại khi tiếp nhận"]
    J --> K{"Có thay đổi ảnh hưởng?"}
    K -->|Có| L["Điều phối lại và lưu phương án được duyệt"]
    K -->|Không| M["Tạo lượt khám riêng theo quy trình"]
    L --> B
```

### 2.3. Công suất và khoảng chiếm dụng

Công suất có thể tính theo bác sĩ, phòng, thiết bị hoặc nhóm tài nguyên. Cần ghi rõ tài nguyên nào là nút giới hạn. Hai phòng còn trống không tạo thêm năng lực nếu cả hai cùng cần một nhân sự đang bận.

Khoảng hiển thị cho người bệnh có thể khác khoảng giữ tài nguyên. Ví dụ giả lập: một dịch vụ dài 20 phút, phòng cần thêm 10 phút chuẩn bị lại. Lịch 09:00–09:20 chiếm phòng đến 09:30. Lịch kế tiếp ở 09:20 không hợp lệ nếu dùng cùng phòng. Khoảng đệm phải có quy tắc, không được để lễ tân tự ước lượng mỗi lần đặt.

Các chỗ dành cho người bệnh đến trực tiếp cũng cần được tính vào công suất. Nếu cho phép đặt vượt công suất, phải có hạn mức, vai trò phê duyệt và lý do; không coi việc bỏ qua cảnh báo là một khả năng mặc định.

## 3. Ngày nghỉ, ngoại lệ và quy tắc ưu tiên

### 3.1. Phân loại thay vì gắn một cờ nghỉ chung

Một ngoại lệ lịch tối thiểu cần có phạm vi, thời gian bắt đầu và kết thúc, loại tác động, nguồn phê duyệt, lý do và phiên bản.

| Ngoại lệ | Phạm vi có thể áp dụng | Tác động cần phân biệt |
|---|---|---|
| Ngày nghỉ được cơ sở công bố | Toàn cơ sở hoặc một địa điểm | Đóng tiếp nhận mới, đóng thực hiện hoặc cả hai |
| Nghỉ riêng của đơn vị | Một khoa, phòng hoặc bộ phận | Chặn đúng dịch vụ và tài nguyên thuộc phạm vi |
| Nghỉ ca của nhân sự | Một người hoặc nhóm được phân công | Không được dùng người đó để tính khả dụng |
| Bảo trì hoặc hỏng tài nguyên | Phòng, thiết bị | Giảm hoặc mất công suất, có thể ảnh hưởng nhiều đơn vị |
| Ca làm bù hoặc mở bổ sung | Đơn vị và tài nguyên cụ thể | Chỉ mở sau khi đủ điều kiện và được phê duyệt |
| Khóa vận hành khẩn | Một vùng hoạt động bị ảnh hưởng | Chặn giao dịch mới và sinh danh sách công việc đang bị ảnh hưởng |

“Không nhận hẹn mới” khác “không thực hiện dịch vụ”. Đơn vị có thể ngừng nhận hẹn nhưng vẫn hoàn thành các dịch vụ đang làm, hoặc có bàn giao riêng cho công việc tồn. Thiết kế phải có trạng thái phù hợp thay vì dùng một cờ `closed` để diễn đạt mọi trường hợp.

### 3.2. Một thứ tự áp dụng có thể kiểm chứng

Sau đây là chính sách mẫu để thảo luận với cơ sở, không phải thứ tự bắt buộc cho mọi hệ thống:

1. Lọc các quy tắc đã phê duyệt và có hiệu lực tại thời gian cần phục vụ.
2. Áp lịch tuần và công suất nền.
3. Áp ngày nghỉ, giới hạn và khóa theo từng phạm vi.
4. Áp ca bổ sung đã được phê duyệt, nhưng chỉ mở lại các giới hạn mà người phê duyệt có thẩm quyền ghi đè.
5. Kiểm tra các khóa cứng vẫn còn hiệu lực, các tài nguyên phụ thuộc và xung đột đã đặt.

Không dùng quy tắc “cấu hình mới nhất luôn thắng”. Một ca bổ sung ở khoa không được tự mở cơ sở đang bị khóa toàn bộ. Nếu được phép ghi đè một ngày nghỉ, bản ghi mở bổ sung phải chỉ ra ngày nghỉ nào được thay thế, phạm vi nào được mở, ai phê duyệt và tài nguyên nào đã xác nhận sẵn sàng. Bản ghi mâu thuẫn chưa được giải quyết phải tạo cảnh báo hoặc chặn công bố, không trả về một khung trống có vẻ hợp lệ.

Màn hình đặt hẹn nên giải thích được lý do không khả dụng: “đơn vị nghỉ”, “nhân sự chưa có phân công”, “phòng đang bảo trì” hoặc “đã hết chỗ”. Việc người dùng không nhìn thấy lịch chi tiết của nhân sự không đồng nghĩa họ không được biết nguyên nhân ở mức cần để xử lý công việc.

### 3.3. Các mốc biên dễ gây lỗi

- Dùng khoảng thời gian nửa mở `[bắt đầu, kết thúc)`: ca kết thúc lúc 12:00 không chiếm dụng đúng thời điểm 12:00, nhưng dịch vụ phải hoàn thành trước hoặc đúng mốc kết thúc theo chính sách khoảng đệm.
- Hai khoảng tài nguyên xung đột khi `bắt_đầu_A < kết_thúc_B` và `bắt_đầu_B < kết_thúc_A`. Công thức phải dùng khoảng chiếm dụng, không chỉ giờ hẹn hiển thị.
- Ca qua nửa đêm phải có ngày bắt đầu và ngày kết thúc. Không biểu diễn 22:00–06:00 như một khoảng âm trong cùng ngày.
- Múi giờ thuộc địa điểm thực hiện. Lịch lặp theo giờ địa phương phải giữ được ý nghĩa đó; mốc giao dịch và nhật ký cần đủ thông tin để đối chiếu.
- Thay đổi có hiệu lực giữa ngày cần kiểm tra lịch kéo dài qua mốc chuyển đổi. Không tự chia một dịch vụ đang thực hiện sang hai đơn vị chỉ vì đồng hồ đi qua mốc đó.
- Trạng thái giữ chỗ tạm thời phải có thời hạn. Khi nhiều quầy cùng đặt, việc kiểm tra chỗ và xác nhận đặt phải ngăn hai giao dịch cùng chiếm chỗ cuối.

## 4. Hiệu lực cơ cấu: tách danh tính khỏi phiên bản

### 4.1. Đổi tên, chuyển trực thuộc và hợp nhất không giống nhau

| Thay đổi | Cách hiểu cần làm rõ |
|---|---|
| Đổi tên đơn vị | Có thể giữ định danh nếu thực thể nghiệp vụ vẫn là một; tạo phiên bản tên theo thời gian |
| Chuyển trực thuộc | Giữ danh tính phù hợp nhưng phiên bản quan hệ cha–con thay đổi |
| Tách hoặc hợp nhất đơn vị | Có thể hình thành định danh mới và quan hệ tiền nhiệm, kế nhiệm; không xóa đơn vị cũ |
| Chuyển phòng hoặc thiết bị sang đơn vị khác | Đổi quan hệ quản lý hoặc phân công, không mặc nhiên đổi danh tính tài nguyên |
| Chuyển danh mục dịch vụ thực hiện | Thay đổi quan hệ đơn vị–dịch vụ; phải kiểm tra tài nguyên, quyền và thỏa thuận thanh toán liên quan |

Không dùng tên hiển thị làm khóa liên kết. Hai đơn vị có thể trùng tên hoặc một tên được dùng lại sau nhiều năm. Mã đã dùng cho đơn vị cũ cũng không nên được tái sử dụng theo cách làm các giao dịch lịch sử trỏ sang đơn vị mới.

### 4.2. Hai trục thời gian quan trọng

**Thời gian hiệu lực nghiệp vụ** trả lời: cơ cấu hoặc lịch này được áp dụng cho thời điểm phục vụ nào?

**Thời gian ghi nhận** trả lời: hệ thống biết và lưu quyết định đó từ khi nào?

Ví dụ: ngày 25/05, người có thẩm quyền phê duyệt một thay đổi áp dụng từ 01/06. Ngày 28/05, lễ tân đặt hẹn cho 03/06 phải dùng cơ cấu áp dụng ngày 03/06, không dùng cơ cấu đang hoạt động ngày 28/05. Ngược lại, báo cáo một lượt khám ngày 20/05 không được tự gắn đơn vị kế nhiệm chỉ vì hôm nay đã sang tháng 6.

Nếu ngày 05/06 mới nhập một quyết định có hiệu lực từ 01/06, hệ thống cần nhận biết đó là thay đổi ghi nhận muộn. Phải xác định các giao dịch đã phát sinh trong khoảng bị ảnh hưởng và quy trình xử lý sai lệch. Không âm thầm viết lại dữ liệu từ 01/06 hoặc giả lập rằng quyết định đã được ghi nhận đúng hạn.

### 4.3. Dữ liệu tối thiểu của một phiên bản

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Danh tính | Mã đơn vị hoặc tài nguyên ổn định, mã phiên bản |
| Hiệu lực | Từ thời điểm nào, đến thời điểm nào; mốc kết thúc có thể chưa xác định |
| Quan hệ | Đơn vị cha, địa điểm, dịch vụ được phép, phân công nhân sự hoặc tài nguyên theo phiên bản |
| Quản trị thay đổi | Trạng thái dự thảo, đã phê duyệt, đã lên lịch, đang hiệu lực, hết hiệu lực hoặc bị thay thế |
| Dấu vết | Người đề nghị, người phê duyệt, thời điểm ghi nhận, lý do, quyết định liên quan |
| Kế nhiệm | Đơn vị tiền nhiệm, kế nhiệm và phạm vi bàn giao nếu có |

Với mỗi quan hệ được quy định là độc quyền, không được có hai phiên bản hiệu lực chồng nhau. Ví dụ: cùng một phòng không được có hai đơn vị quản lý chính tại cùng thời điểm nếu mô hình đã xác định chỉ có một đơn vị quản lý chính. Những quan hệ được phép nhiều–nhiều phải ghi công suất hoặc vai trò, không áp cứng quy tắc độc quyền cho mọi dữ liệu.

## 5. Công bố thay đổi mà không làm đứt quy trình đang chạy

### 5.1. Trước thời điểm hiệu lực

Một gói thay đổi cơ cấu nên có danh sách phiên bản liên quan và một mốc công bố thống nhất:

1. Xác định đơn vị kết thúc, đơn vị kế nhiệm, các dịch vụ tiếp tục hoặc dừng, tài nguyên và phân công mới.
2. Xác định giờ hiệu lực, múi giờ và người chịu trách nhiệm chuyển tiếp.
3. Tìm lịch hẹn tương lai, người đang chờ tiếp nhận, lượt khám chưa hoàn tất, chỉ định chưa thực hiện, kết quả chưa trả và các khoản thu còn xử lý.
4. Tính lại khả dụng theo cơ cấu mới. Tạo danh sách xung đột, không tự đánh dấu toàn bộ lịch cũ là hợp lệ.
5. Chốt phương án giữ lịch, đổi địa điểm, đổi tài nguyên, dời giờ, hủy hoặc xử lý thủ công theo thẩm quyền.
6. Kiểm tra bảng giá, bên thanh toán và điều kiện quyền lợi tại nơi thực hiện mới. Cùng tên dịch vụ không chứng minh cùng giá hoặc cùng phạm vi bảo hiểm.
7. Chuẩn bị thông báo cho người bệnh theo kênh được phép và phân công xử lý các trường hợp chưa liên hệ được.
8. Phê duyệt và công bố đồng bộ những phần bắt buộc đi cùng nhau. Nếu một phần thất bại, không để hệ thống nhận hẹn dựa trên trạng thái nửa cũ, nửa mới.

Thông báo thành công không được xem là người bệnh đã đồng ý mọi thay đổi. Cần phân biệt đã gửi, đã nhận, đã xác nhận phương án và chưa phản hồi theo chính sách của cơ sở.

### 5.2. Tại và sau thời điểm hiệu lực

- Chặn nhận mới vào đơn vị đã hết hiệu lực, trừ trường hợp chuyển tiếp được phê duyệt rõ.
- Kiểm tra lại lịch khi tiếp nhận, không chỉ lúc tạo hẹn. Lịch được đặt hợp lệ từ trước có thể đã bị ảnh hưởng bởi một quyết định sau đó.
- Không chuyển hàng loạt lượt khám đang thực hiện chỉ bằng cách sửa mã khoa. Nếu cần bàn giao, lưu đơn vị bàn giao, đơn vị nhận, thời điểm và phạm vi trách nhiệm.
- Chỉ định đã phát hành giữ đơn vị yêu cầu và nguồn phát sinh ban đầu. Nếu đổi đơn vị thực hiện, lưu quan hệ và lý do thay đổi; không xóa nguồn chỉ định.
- Kết quả đã phát hành giữ đơn vị thực hiện tại thời điểm thực hiện và lịch sử phiên bản. Đơn vị hiện tại của người ký không được dùng để viết lại nguồn gốc kết quả cũ.
- Kiểm tra các bước sau cùng: nơi trả kết quả, quầy thu hoặc hoàn phí, bộ phận cấp phát thuốc có tiếp nhận công việc tồn không. Đổi cơ cấu khám không tự chuyển quyền xử lý tồn của các bộ phận này.

Việc cập nhật lịch sau công bố phải có cơ chế ngăn thay đổi cũ ghi đè thay đổi mới. Ví dụ, khi lễ tân đang mở màn hình từ trước, thao tác lưu cần kiểm tra lại phiên bản lịch và cơ cấu hiện tại trước khi xác nhận.

### 5.3. Xử lý một ngày nghỉ được bổ sung sau khi đã có lịch hẹn

Sự kiện này cần sinh danh sách ảnh hưởng, không chỉ tô màu ngày trên lịch:

| Trạng thái công việc | Hướng xử lý cần định nghĩa |
|---|---|
| Lịch hẹn đã xác nhận, chưa đến | Chọn phương án đổi lịch hoặc hủy, ghi phản hồi người bệnh và giữ liên kết lịch cũ–mới |
| Người bệnh đã đến nhưng chưa tiếp nhận | Chuyển nhân sự có thẩm quyền điều phối; không tự coi là “không đến” |
| Lượt khám đang xử lý | Bàn giao theo quy trình vận hành đã phê duyệt, giữ lịch sử trách nhiệm |
| Chỉ định chưa thực hiện | Xác minh còn cần dịch vụ và nơi thực hiện được phép; xử lý tài chính nếu hủy |
| Dịch vụ đã thực hiện, chưa trả kết quả | Xác định nơi hoàn tất, người duyệt và kênh trả; không hủy kết quả chỉ vì đơn vị nghỉ |
| Công việc viện phí hoặc cấp phát còn tồn | Phân công bộ phận nhận tiếp và đối chiếu trạng thái; không tự đánh dấu hoàn tất |

Một ca mở bổ sung có thể giải quyết thiếu chỗ nhưng vẫn phải kiểm tra quyền truy cập, nhân sự hỗ trợ và công suất. Không chỉ thay nhãn “nghỉ” thành “làm việc”.

## 6. Quyền truy cập và trách nhiệm tài chính khi thay đổi đơn vị

### 6.1. Quyền phải theo nhiệm vụ và thời gian

| Vai trò mẫu | Được làm trong phạm vi được giao | Không mặc nhiên được làm |
|---|---|---|
| Quản trị cơ cấu | Tạo phiên bản đơn vị, quan hệ, mốc hiệu lực; chuyển phê duyệt | Sửa kết quả hoặc xóa giao dịch viện phí |
| Điều phối lịch | Lập ca, đề nghị ngoại lệ, xử lý xung đột | Tự vượt khóa cứng hoặc mở lại đơn vị đã dừng |
| Lễ tân | Đặt, dời, tiếp nhận theo lịch công bố | Đổi cơ cấu, gộp hồ sơ hoặc hoàn tiền ngoài thẩm quyền |
| Người thực hiện, người duyệt kết quả | Xử lý công việc được phân công và dữ liệu cần thiết | Sửa bản đã phát hành không qua quy trình điều chỉnh |
| Bộ phận hồ sơ | Đối chiếu và gộp hồ sơ trùng theo quy trình | Xóa lịch sử lượt khám, chỉ định hoặc giao dịch trùng nghi ngờ |
| Thu ngân và bộ phận quyền lợi | Xác nhận khoản thu, đối chiếu bên chịu, lập điều chỉnh hoặc hoàn tiền theo quyền | Suy ra quyền lợi chỉ từ lịch hẹn hoặc tên đơn vị |
| Kiểm soát, kiểm toán nội bộ | Tra cứu dấu vết theo quyền và mục đích | Sửa dữ liệu nguồn để làm khớp báo cáo |

Khi nhân sự chuyển đơn vị, cần quy định quyền nào kết thúc, quyền nào bắt đầu và ai tiếp quản công việc đang mở. Không cấp toàn bộ dữ liệu lịch sử của đơn vị cũ cho mọi thành viên của đơn vị mới. Ngược lại, việc thu hồi quyền cũ không được làm các kết quả chưa duyệt mất người xử lý. Có thể cần phân công bàn giao có thời hạn và kiểm tra mục đích truy cập.

Quyền quản trị danh mục không nên đồng nghĩa với quyền đọc toàn bộ hồ sơ người bệnh. Nhật ký phải ghi người thao tác thực tế, thời gian, lý do, đối tượng và phiên bản trước–sau; không chỉ ghi tên đơn vị thực hiện thao tác.

### 6.2. Tách trạng thái dịch vụ khỏi trạng thái tiền

Hủy lịch hẹn, hủy chỉ định, giảm khoản phải thu, hoàn tiền và điều chỉnh hồ sơ đề nghị thanh toán là các hành động khác nhau. Một hành động có thể làm phát sinh nhu cầu thực hiện hành động khác nhưng không chứng minh hành động kia đã hoàn tất.

Với mỗi dịch vụ bị ảnh hưởng, cần đối chiếu ít nhất:

- Khoản phải thu thuộc dịch vụ nào và lượt khám nào.
- Người bệnh, bên bảo hiểm và bên khác chịu bao nhiêu theo thông tin đã xác nhận.
- Từng bên đã trả bao nhiêu, cho ai và qua giao dịch nào.
- Khoản nào mới là dự kiến, khoản nào đã xác nhận, khoản nào đã gửi đề nghị thanh toán.
- Ai được duyệt hủy, điều chỉnh hoặc hoàn; khi nào được coi là hoàn tất.

Nếu chuyển nơi thực hiện có thể làm thay đổi quyền lợi, hệ thống cần yêu cầu xác minh lại ở mốc thích hợp. Không chuyển toàn bộ phần dự kiến do bảo hiểm chịu sang người bệnh một cách âm thầm. Nếu khoản đề nghị thanh toán đã được gửi hoặc đã được thanh toán, cần quy trình đối chiếu và điều chỉnh tương ứng, không chỉ sửa tổng tiền trên màn hình.

## 7. Bộ dữ liệu giả lập để kiểm chứng

Các ca dưới đây độc lập. Mỗi ca bắt đầu lại từ dữ liệu nền và phần bổ sung của chính ca đó; không cộng lịch, tiền hoặc trạng thái giữa các ca.

### 7.1. Dữ liệu nền

Mọi thời gian dùng múi giờ `Asia/Ho_Chi_Minh` và khoảng `[từ, đến)`. Ngày nghỉ dưới đây là quyết định nội bộ giả lập, không phải khẳng định về ngày nghỉ thực tế.

| Mã | Dữ kiện |
|---|---|
| CS-01 | Cơ sở An Bình giả lập, mở thứ Hai đến thứ Sáu 07:30–17:00 |
| K-01 | Phòng khám A, hoạt động đến trước `01/06/2027 00:00`; giờ tiếp nhận 08:00–12:00, 13:00–16:00 vào ngày làm việc |
| K-02 | Đơn vị khám ngoại trú, bắt đầu `01/06/2027 00:00`; giờ tiếp nhận 08:00–12:00, 13:00–17:00 vào ngày làm việc |
| CC-01 | Gói thay đổi được ghi nhận và phê duyệt ngày 25/05/2027; K-02 kế nhiệm hoạt động trong phạm vi bài tập của K-01 từ mốc trên |
| BS-17 | Được phân công K-01 trước mốc chuyển đổi và K-02 từ mốc chuyển đổi; ca làm 08:00–12:00, 13:00–16:00 vào ngày làm việc |
| P-03 | Phòng thực hiện, công suất một lịch tại một thời điểm; quan hệ quản lý chuyển từ K-01 sang K-02 tại mốc chuyển đổi |
| DV-01 | Dịch vụ khám giả lập, cần BS-17 và P-03; thời lượng 30 phút, khoảng đệm bằng 0 trong bộ dữ liệu này |
| NG-01 | K-02 nghỉ tiếp nhận và thực hiện cả ngày 02/06/2027; đã được phê duyệt, chưa có ca bổ sung |
| H-101 | Hồ sơ giả lập Nguyễn An; không có dữ liệu định danh thật |
| H-901 | Hồ sơ giả lập nghi trùng H-101; chỉ được gộp sau khi người có quyền xác nhận |

K-01 và K-02 là hai định danh khác nhau. Lịch sử K-01 được giữ lại; CC-01 không phải thao tác đổi tên toàn bộ giao dịch K-01 thành K-02. Những lịch hẹn tương lai ở K-01 phải được xử lý rõ trước khi có thể thực hiện tại K-02.

### 7.2. Đề kiểm chứng

| Ca | Dữ liệu bổ sung và thao tác | Câu hỏi cần tự trả lời |
|---|---|---|
| T1. Đặt trùng tài nguyên | Đã có LH-01 tại K-02 ngày 01/06, 09:00–09:30, BS-17, P-03. Một quầy khác đặt LH-02 09:15–09:45, cùng bác sĩ và phòng | Có được xác nhận LH-02 không? Nếu hai quầy cùng đặt chỗ cuối, thao tác nào phải bảo vệ tính duy nhất? |
| T2. Còn giờ đơn vị nhưng hết ca bác sĩ | Đặt DV-01 ngày 01/06, 16:00–16:30 tại K-02, vẫn chọn BS-17 | Giờ cơ sở và giờ K-02 đều còn mở; vì sao lịch vẫn không hợp lệ? |
| T3. Ngày nghỉ có ngoại lệ chưa đủ | Đặt DV-01 ngày 02/06, 10:00–10:30. Có bản dự thảo ca bổ sung BS-17 nhưng chưa phê duyệt và không có quyết định mở lại K-02 | Bản dự thảo có tạo khả dụng không? Cần các xác nhận nào trước khi công bố? |
| T4. Lịch tương lai mang đơn vị cũ | LH-04 tạo ngày 20/05 cho 01/06, 10:00–10:30 tại K-01, BS-17, P-03; sau đó CC-01 được phê duyệt | Có được giữ nguyên mã K-01 khi tiếp nhận? Nếu chuyển sang K-02 cần lưu dữ liệu gì? |
| T5. Gộp hồ sơ trùng | H-101 có LH-05 ngày 01/06, 11:00–11:30 tại K-02. H-901 yêu cầu đúng chỗ đó. Sau đối chiếu, người có quyền xác nhận hai hồ sơ là một người | Gộp hồ sơ có tự hủy một lịch hoặc làm chỗ đó trống không? Lịch và quyền truy cập phải đổi thế nào? |
| T6. Hủy dịch vụ đã thu tiền | CD-06 chưa thực hiện, dự kiến 02/06 tại K-02. Giá 300.000 đồng, người bệnh chịu 100.000 đồng đã nộp, bên bảo hiểm giả lập chịu 200.000 đồng đã xác nhận nhưng chưa gửi đề nghị thanh toán. Người bệnh chọn hủy vì NG-01; không có phí hủy hoặc khấu trừ, khoản đã nộp chỉ gắn với CD-06 | Khoản nào phải điều chỉnh? Hoàn cho người bệnh bao nhiêu? Có khoản nào được coi là đã thu từ bảo hiểm không? |
| T7. Điều chỉnh kết quả sau chuyển cơ cấu | LK-07 và CD-07 thực hiện tại K-01 ngày 31/05; KQ-07 phiên bản 1 đã phát hành cùng ngày. Ngày 03/06 cần sửa một lỗi nhập liệu đã được người có thẩm quyền xác nhận | Có đổi đơn vị thực hiện lịch sử sang K-02 không? Ai được sửa, phiên bản cũ được giữ ra sao? |
| T8. Mốc tiếp giáp | Trên ngày 01/06, LH-08A chiếm 11:00–11:30. Đề nghị LH-08B 11:30–12:00; đề nghị khác 11:45–12:15 | Trường hợp nào không chồng lấn và đồng thời nằm trọn trong giờ hoạt động? |

### 7.3. Tự đối chiếu kết quả mong đợi

<details>
<summary>Mở kết quả đối chiếu T1–T8</summary>

**T1.** Từ chối xác nhận LH-02 vì khoảng chiếm dụng chồng lấn cả BS-17 lẫn P-03. Kiểm tra ở màn hình là chưa đủ: khi xác nhận, hệ thống phải kiểm tra và giữ công suất nhất quán, không để hai giao dịch cùng thành công cho một chỗ. Yêu cầu gửi lại do lỗi mạng cũng không được tạo bản đặt thứ hai của cùng yêu cầu.

**T2.** Không hợp lệ vì ca BS-17 kết thúc lúc 16:00. Khả dụng là giao của các lịch, không phải giờ đóng muộn nhất. Có thể đề xuất một khung hợp lệ hoặc nhân sự khác đã được phân công hợp lệ, nhưng không tự kéo dài ca của BS-17.

**T3.** Vẫn bị chặn bởi NG-01. Bản dự thảo không tạo khả dụng. Muốn mở bổ sung phải có thẩm quyền cho phép mở đúng phạm vi, lịch đơn vị, phân công nhân sự và P-03 sẵn sàng; các bộ phận hỗ trợ bắt buộc cũng phải đáp ứng. Ca nhân sự riêng lẻ chưa đủ.

**T4.** LH-04 phải nằm trong danh sách ảnh hưởng của CC-01. Không tiếp nhận mới vào K-01 đã hết hiệu lực theo dữ liệu nền. Nếu phương án chuyển được phê duyệt và người bệnh được xử lý theo chính sách thông báo, cần kiểm tra lại chỗ tại K-02, lưu đơn vị đặt ban đầu, đơn vị hiện được giao, phiên bản cơ cấu, lý do và người đổi. Giữ quan hệ với lịch gốc; không xóa dấu vết lịch từng được đặt ở K-01. Nếu chưa đủ điều kiện, giữ trạng thái chờ xử lý và chặn xác nhận thực hiện sai đơn vị.

**T5.** Không xác nhận lịch mới trùng BS-17 và P-03 dù đang mang hồ sơ khác. Việc xác nhận trùng hồ sơ phải do vai trò được giao thực hiện, giữ mã tham chiếu H-901 và nhật ký gộp. LH-05, lượt khám, chỉ định, kết quả và giao dịch liên quan phải truy xuất được về hồ sơ chuẩn mà không mất nguồn gốc. Gộp hồ sơ không tự hủy lịch hoặc hoàn tiền. Nếu phát hiện hai lịch đã tồn tại từ trước, phải lập tình huống xử lý riêng, xác minh với người có trách nhiệm rồi mới hủy hoặc đổi một lịch. Không mở rộng quyền đọc lịch sử chỉ vì hai bản ghi được gộp.

**T6.** Với giả định của ca này, không có phí hủy, không có khấu trừ và khoản 100.000 đồng chỉ áp cho CD-06: điều chỉnh khoản phải thu 300.000 đồng về 0; dừng phần đề nghị thanh toán 200.000 đồng chưa gửi; lập hoàn 100.000 đồng cho người bệnh theo quy trình duyệt. Bảo hiểm chưa trả tiền nên không có 200.000 đồng đã thu để hoàn. Không hoàn 300.000 đồng cho người bệnh. Lưu liên kết CD-06, khoản thu gốc, giao dịch điều chỉnh và giao dịch hoàn. Chỉ ghi “đã hoàn” khi có xác nhận giao dịch hoàn thành công; trong lúc chờ phải thể hiện “chờ hoàn”. Nếu người bệnh chọn dời lịch thay vì hủy, đó là nhánh khác và phải xác minh việc chuyển khoản tiền, giá và quyền lợi, không dùng đáp án hủy này.

**T7.** Giữ nguồn thực hiện K-01 ngày 31/05. Tạo phiên bản điều chỉnh có liên kết đến phiên bản 1, lý do, người đề nghị, người sửa, người phê duyệt và thời điểm phát hành theo quy trình của cơ sở. Phiên bản 1 không bị xóa hoặc sửa âm thầm. Cần xác định nơi đã nhận bản cũ để cập nhật theo quyền và quy trình được phép. Người sửa không được quyền chỉ vì hiện thuộc K-02; phải có nhiệm vụ và quyền đối với việc điều chỉnh đó. Giao diện có thể hiển thị đơn vị kế nhiệm đang liên hệ, nhưng không thay đơn vị thực hiện lịch sử.

**T8.** LH-08B không chồng lấn LH-08A và kết thúc đúng 12:00, nên hợp lệ nếu không có chiếm dụng khác. Khoảng 11:45–12:15 vượt giờ làm buổi sáng dù bắt đầu khi đơn vị còn mở, nên không hợp lệ. Kết luận dựa trên khoảng đệm bằng 0 đã cho; nếu đổi cấu hình khoảng đệm phải tính lại.

</details>

## 8. Đặc tả kiểm soát và tiêu chí nghiệm thu

Bản đặc tả cho chủ đề này nên làm rõ những bất biến sau, không chỉ mô tả giao diện nhập lịch:

| Mã | Điều phải luôn đúng | Bằng chứng nghiệm thu |
|---|---|---|
| HC-TIME-01 | Đặt lịch dùng cơ cấu và lịch có hiệu lực tại thời gian phục vụ | Đặt hẹn trước 01/06 cho sau 01/06 chọn đúng K-02 |
| HC-TIME-02 | Không xác nhận vượt công suất nếu không có cơ chế ngoại lệ được phê duyệt | T1 bị chặn, kể cả khi hai quầy xác nhận đồng thời |
| HC-TIME-03 | Toàn bộ thời gian chiếm dụng phải hợp lệ | T2 và lịch vượt 12:00 trong T8 bị chặn |
| HC-TIME-04 | Bản dự thảo không được dùng để tạo khả dụng công bố | T3 không xuất hiện như một khung có thể đặt |
| HC-TIME-05 | Công bố nghỉ hoặc thay đổi cơ cấu phải phát hiện công việc đang bị ảnh hưởng | Có danh sách lịch hẹn, chỉ định, kết quả, viện phí và bàn giao còn mở trong phạm vi |
| HC-TIME-06 | Gộp hồ sơ không làm mất dấu vết hoặc tự giải phóng công suất | T5 vẫn truy xuất LH-05, nhật ký gộp và tham chiếu cũ |
| HC-TIME-07 | Hủy dịch vụ không đồng nghĩa đã hoàn tiền | T6 phân biệt hủy, chờ hoàn và hoàn thành; tổng tiền đối chiếu đúng từng bên |
| HC-TIME-08 | Cơ cấu hiện tại không viết lại nguồn gốc dữ liệu lịch sử | T7 vẫn có K-01 và đủ hai phiên bản kết quả |
| HC-TIME-09 | Quyền thay đổi không vượt phạm vi vai trò và mốc hiệu lực | Lễ tân không thể tự mở ngày nghỉ, thu ngân không thể sửa kết quả |
| HC-TIME-10 | Mọi ngoại lệ và thay đổi quan trọng có thể truy vết | Tra được ai thay gì, trước–sau, lúc nào, vì sao và theo phê duyệt nào |

Ngoài kết quả thành công, cần đặc tả kết quả khi thất bại: lịch đã hết chỗ lúc xác nhận, phiên bản bị thay đổi, quyền đã hết hiệu lực, hoàn tiền chưa thành công hoặc bàn giao chưa có người nhận. Không để người dùng phải đoán liệu thao tác đã được ghi nhận hay chưa.

### Báo cáo vận hành cần giữ đúng góc nhìn thời gian

Nên tách ít nhất ba cách xem:

- **Nguồn phát sinh lịch sử:** dịch vụ được tiếp nhận hoặc thực hiện ở đơn vị nào tại thời điểm đó.
- **Đơn vị đang chịu trách nhiệm xử lý:** hiện ai nhận lịch, công việc tồn hoặc yêu cầu điều chỉnh.
- **Quy đổi theo cơ cấu báo cáo hiện hành:** tổng hợp theo đơn vị kế nhiệm bằng bảng ánh xạ có phiên bản, không sửa dữ liệu gốc.

Nếu không tách ba cách xem này, việc chuyển khoa có thể làm doanh thu hoặc khối lượng dịch vụ cũ biến mất khỏi đơn vị nguồn, đồng thời khiến công việc tồn không còn người chịu trách nhiệm.

## 9. Sản phẩm mẫu: chuyển một lịch qua mốc cơ cấu

### 9.1. Đầu vào và phạm vi kịch bản

Kịch bản này mở rộng **riêng T4**, không cộng dữ kiện từ T1, T5, T6 hoặc T7. LH-04 được tạo ngày 20/05/2027 cho H-101, DV-01 tại K-01 ngày 01/06/2027 từ 10:00 đến 10:30, dùng BS-17 và P-03. Ngày 25/05, CC-01 được ghi nhận và phê duyệt, xác định K-02 tiếp nhận phạm vi công việc từ 01/06 lúc 00:00.

Các dữ kiện bổ sung chỉ dùng cho sản phẩm mẫu:

- Không có lịch chiếm BS-17 hoặc P-03 trong khoảng 10:00–10:30 ngày 01/06; P-03 và các bộ phận hỗ trợ bắt buộc đều sẵn sàng tại K-02.
- Điều phối có quyền đề nghị chuyển lịch; người có thẩm quyền duyệt chuyển, không có cơ chế tự ghi đè khóa cứng. Người bệnh xác nhận phương án K-02 qua kênh được phép ngày 26/05.
- Giá giả lập tại K-02 là 240.000 đồng, đã xác nhận người bệnh chịu 80.000 đồng và bên bảo hiểm giả lập chịu 160.000 đồng; chưa bên nào trả trước. Đây không phải mức hưởng bảo hiểm thực tế.
- LK-04, CD-04 và KQ-04 là các đối tượng mới của đường đi thành công; KQ-04 chỉ biểu diễn trạng thái tác nghiệp giả lập, không chứa nội dung chẩn đoán hoặc điều trị.

### 9.2. Bộ quyết định và đầu ra hoàn chỉnh

| Bước | Điều kiện và quyết định | Dữ liệu hoặc trạng thái phải ghi |
|---|---|---|
| D1. Phân tích ảnh hưởng | Sau phê duyệt CC-01, tìm LH-04 vì thời gian phục vụ nằm sau mốc K-01 dừng hoạt động | Đưa LH-04 vào danh sách chờ điều phối; giữ `đơn_vị_đặt_ban_đầu=K-01`, mốc 20/05 và lịch sử xác nhận cũ |
| D2. Kiểm tra phương án | Dùng cơ cấu ngày 01/06: K-02, phân công BS-17, P-03, khung DV-01 và khoảng 10:00–10:30 đều hợp lệ | Ghi kết quả kiểm tra với phiên bản cơ cấu/lịch được dùng; chưa tạo LK-04 chỉ vì tìm thấy chỗ |
| D3. Chốt chuyển | Phương án được duyệt, người bệnh đã xác nhận, kiểm tra lại công suất ở thời điểm lưu thành công | LH-04 chuyển sang đơn vị phục vụ K-02; lưu giá trị trước–sau, người đề nghị, người duyệt, người lưu, thời điểm, lý do CC-01 và bằng chứng phản hồi |
| D4. Tiếp nhận | Ngày 01/06 người bệnh đến; kiểm tra lại lịch, quyền, danh tính và không có thay đổi mới | Tạo LK-04 thuộc K-02, liên kết LH-04 và H-101; không đổi ngày tạo hoặc đơn vị đặt ban đầu của LH-04 |
| D5. Hoàn tất dịch vụ | Theo nhiệm vụ được giao, tạo CD-04 thuộc LK-04, thực hiện tại K-02; vai trò có quyền lập và duyệt kết quả | CD-04 chuyển từ chờ thực hiện sang đã thực hiện; KQ-04 phiên bản 1 được phát hành, giữ người lập/duyệt và thời điểm |
| D6. Đối chiếu viện phí | Dịch vụ đã thực hiện; người bệnh trả 80.000 đồng thành công, bảo hiểm chưa trả | Khoản phải thu 240.000 đồng: đã thu người bệnh 80.000 đồng; phần bảo hiểm 160.000 đồng đã xác nhận, chưa gửi đề nghị thanh toán và chưa thu |
| D7. Kết thúc điều phối | Lịch đã được phục vụ đúng đơn vị; mọi chứng từ truy về nguồn | Đóng việc điều phối LH-04 nhưng giữ khoản bảo hiểm còn phải xử lý; không đánh dấu toàn bộ viện phí đã thanh toán |

**Bản chốt bàn giao:** LH-04 giữ mã gốc, nguồn đặt K-01 và lịch sử cũ; đơn vị phục vụ sau chuyển là K-02. LK-04 → CD-04 → KQ-04 phiên bản 1 đều có liên kết riêng và đơn vị phát sinh/thực hiện K-02. Đối soát: `240.000 = 80.000 đã thu + 160.000 còn phải thu`, trong đó không có khoản nợ người bệnh nếu không phát sinh điều chỉnh khác. Nhật ký chuyển lịch và xác nhận thu tiền là hai bằng chứng khác nhau.

### 9.3. Tiêu chí Given–When–Then và lý do thiết kế

| Mã | Given – tiền điều kiện | When – sự kiện | Then – kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | CC-01 đã được phê duyệt nhưng chưa đến ngày hiệu lực | Tìm chỗ phục vụ ngày 01/06 | Dùng K-02 theo thời gian phục vụ; không dùng K-01 chỉ vì đang đặt từ tháng 5 |
| AC-02 | LH-04 đã chuyển thành công, người dùng gửi lại đúng yêu cầu do mất phản hồi | Hệ thống nhận lại yêu cầu chuyển | Trả kết quả đã ghi của cùng yêu cầu, không tạo lịch mới hoặc giữ thêm công suất |
| AC-03 | Nhân sự chỉ có quyền lễ tân | Nhân sự đề nghị bỏ qua ngày nghỉ hoặc sửa kết quả | Từ chối hành động ngoài quyền; lịch hẹn không tự cấp quyền quản trị cơ cấu hay kết quả |
| AC-04 | Đã thu người bệnh 80.000 đồng, chưa có giao dịch thu bảo hiểm | Đóng công việc điều phối | Bảo hiểm vẫn còn 160.000 đồng chưa thu; không lấy xác nhận quyền lợi làm bằng chứng đã nhận tiền |
| AC-05 | P-03 bị khóa sau lúc duyệt phương án nhưng trước lúc xác nhận chuyển | Người điều phối lưu thay đổi | Không xác nhận phương án đã lỗi thời; đưa về chờ điều phối và giữ dấu vết phương án thất bại |

Bốn lựa chọn thiết kế quan trọng:

1. **Tách nguồn đặt và nơi phục vụ:** giữ K-01 cho lịch sử tạo hẹn nhưng dùng K-02 cho lần phục vụ thực tế, nhờ đó báo cáo nguồn phát sinh không bị đổi theo cơ cấu hiện tại.
2. **Kiểm tra lại ở các điểm cam kết:** lúc lưu chuyển và lúc tiếp nhận đều có thể đã khác dữ liệu ở màn hình trước đó. Kiểm tra phiên bản và giữ công suất nhất quán ngăn hai quầy cùng chiếm chỗ.
3. **Tách hoàn tất điều phối, dịch vụ và tiền:** đóng việc dời lịch không có nghĩa CD-04 đã thực hiện; phát hành KQ-04 cũng không chứng minh bảo hiểm đã trả. Mỗi trạng thái cần bằng chứng riêng.
4. **Quyền theo nhiệm vụ:** người quản trị lịch không được sửa nội dung kết quả hoặc hoàn tiền chỉ vì họ chuyển được đơn vị phục vụ.

**Nhánh ngoại lệ:** nếu kiểm tra lại phát hiện P-03 bị khóa, không tạo lượt khám hoặc ghi LH-04 đã chuyển thành công. Lưu phương án bị từ chối cùng lý do, phân công điều phối lại và thông báo đúng trạng thái. Nếu người bệnh chưa xác nhận phương án thay thế thì giữ chờ xử lý; không ghi “đã đồng ý” chỉ vì đã gửi tin. Nhánh này chưa có khoản thu nên không phát sinh hoàn tiền; không được lấy dữ kiện hủy dịch vụ của T6 ghép vào.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng giờ đóng cửa muộn nhất làm giờ nhận hẹn | Nhầm phép giao thành phép hợp; nhận lịch 16:00 dù BS-17 đã hết ca | Sai: K-02 mở đến 17:00 nên DV-01 còn đặt được. Đúng: toàn bộ 30 phút phải nằm trong lịch đơn vị, nhân sự và phòng |
| Ca bổ sung của bác sĩ tự mở lại ngày nghỉ đơn vị | Không mô hình hóa phạm vi ghi đè; công bố dịch vụ khi nơi thực hiện vẫn đóng | Giữ NG-01 có hiệu lực cho đến khi có quyết định mở bổ sung đúng quyền, đúng phạm vi và tài nguyên sẵn sàng |
| Chỉ kiểm tra còn chỗ lúc mở màn hình | Dữ liệu thay đổi giữa xem và xác nhận; hai quầy có thể cùng nhận chỗ cuối | Kiểm tra lại và giữ công suất nhất quán khi xác nhận; yêu cầu gửi lại không được sinh thêm lịch |
| Đổi mọi mã K-01 thành K-02 trong dữ liệu cũ | Nhầm thay cơ cấu với sửa nguồn gốc; doanh thu, kết quả cũ mất đơn vị phát sinh | Tạo phiên bản/quan hệ kế nhiệm; tách nguồn lịch sử, đơn vị xử lý hiện tại và ánh xạ báo cáo có phiên bản |
| Gộp H-901 vào H-101 rồi tự hủy lịch bị cho là thừa | Nhầm đối chiếu danh tính với quyết định điều phối; mất lịch hoặc giải phóng chỗ sai | Chỉ gộp theo xác nhận đúng quyền, giữ tham chiếu cũ; xử lý hai lịch trùng bằng quyết định riêng và nhật ký riêng |
| Đánh dấu đã hoàn tiền ngay khi hủy chỉ định | Nhập chung trạng thái dịch vụ, phải thu và giao dịch tiền; hoàn sai bên hoặc sai số tiền | Tách hủy, điều chỉnh phải thu, chờ hoàn và đã hoàn; chỉ hoàn phần từng bên đã trả sau đối chiếu và xác nhận giao dịch |
| Sửa đè kết quả đã phát hành vì người sửa thuộc đơn vị kế nhiệm | Đồng nhất thành viên đơn vị với quyền điều chỉnh; mất bản đã trả và người chịu trách nhiệm | Kiểm tra nhiệm vụ/quyền, tạo phiên bản điều chỉnh liên kết bản cũ, lưu lý do và phê duyệt; không đổi đơn vị thực hiện lịch sử |

## Bài thực hành

Năm bài dưới đây độc lập với nhau và với T1–T8. Mỗi bài bắt đầu lại từ dữ liệu nền mục 7.1, chỉ dùng phần bổ sung của chính bài đó; không cộng lịch, số tiền hoặc trạng thái giữa các bài. Các chính sách và số tiền vẫn hoàn toàn giả lập.

### Bài 1. Tính khả dụng trong ngày làm việc

Ngày 01/06/2027, P-03 và các bộ phận hỗ trợ bắt buộc sẵn sàng trong giờ tiếp nhận K-02, không có lịch đã đặt. Xét DV-01 dùng BS-17 tại K-02 cho bốn khung: 11:30–12:00, 12:00–12:30, 15:30–16:00, 16:00–16:30. Không có khoảng đệm và không đặt vượt công suất.

**Đầu ra:** bảng bốn dòng, mỗi dòng kết luận được/không được và chỉ rõ lớp lịch giới hạn. Giải thích cách xử lý mốc kết thúc đúng giờ đóng ca.

### Bài 2. Hai quầy và hai hồ sơ nghi trùng

Ngày 01/06, khung 10:00–10:30 của BS-17 và P-03 tại K-02 còn đúng một chỗ. Quầy A gửi yêu cầu Y-A cho H-101; quầy B đồng thời gửi Y-B cho H-901 vào cùng chỗ. Để đối chiếu, giả sử Y-A được xác nhận trước nhưng quầy A mất phản hồi và gửi lại **cùng yêu cầu Y-A**. Sau đó bộ phận hồ sơ được giao xác nhận H-901 là bản trùng của H-101.

**Đầu ra:** bốn tiêu chí nghiệm thu cho xác nhận đồng thời, gửi lại, gộp hồ sơ và kiểm soát quyền. Nêu số lịch chiếm chỗ sau cùng và các dấu vết phải giữ; không dùng gộp hồ sơ để hợp thức hóa hai lần đặt.

### Bài 3. Hủy dịch vụ có ba bên chịu phí

CD-E3 chưa thực hiện, bị ảnh hưởng bởi NG-01 và người bệnh chọn hủy. Giá giả lập 450.000 đồng: người bệnh chịu 150.000 đồng đã trả; bảo hiểm chịu 250.000 đồng đã xác nhận, chưa gửi đề nghị thanh toán và chưa trả; doanh nghiệp tài trợ chịu 50.000 đồng đã trả. Các khoản thu chỉ áp cho CD-E3, không có phí hủy hoặc khấu trừ, không chuyển sang dịch vụ khác. Vai trò có quyền đã duyệt hủy và điều chỉnh, nhưng giao dịch hoàn chưa thực hiện.

**Đầu ra:** bảng từng bên gồm phải thu trước/sau hủy, đã thu, số phải hoàn và trạng thái hiện tại; một phép đối chiếu tổng tiền; điều kiện chuyển từ “chờ hoàn” sang “đã hoàn”. Không hoàn tiền doanh nghiệp cho người bệnh.

### Bài 4. Đặc tả điều chỉnh kết quả sau chuyển đơn vị

KQ-E4 phiên bản 1 của H-101 đã phát hành ngày 31/05 tại K-01 và đã được trả qua cổng người bệnh có kiểm soát truy cập. Ngày 03/06, lỗi nhập liệu được xác nhận, không xét nội dung chuyên môn. Một nhân sự hiện thuộc K-02 chỉ có quyền lập lịch đề nghị sửa đè bản này. Người có thẩm quyền sau đó phân công riêng người sửa và người duyệt cho yêu cầu điều chỉnh.

**Đầu ra:** bốn tiêu chí Given–When–Then cho từ chối ngoài quyền, tạo/duyệt phiên bản 2, bảo toàn nguồn lịch sử và cập nhật nơi đã nhận bản cũ. Liệt kê tối thiểu sáu trường nhật ký cần lưu, không thay K-01 bằng K-02 trong nguồn thực hiện.

### Bài 5. Thiết kế ca mở bổ sung và xử lý ảnh hưởng

Bổ sung một quyết định nội bộ giả lập: K-02 mở thêm ngày 02/06 từ 08:00 đến 10:00, BS-17 chỉ xác nhận được 08:00–09:00, P-03 bảo trì 08:30–09:30. Không thay đổi thời lượng DV-01 và không cho đặt vượt công suất. Quyết định phải được phê duyệt đúng quyền để mở lại phạm vi tương ứng của NG-01; bộ phận hỗ trợ bắt buộc phải sẵn sàng.

**Đầu ra:** bảng cho ba yêu cầu 08:00–08:30, 08:30–09:00 và 09:30–10:00; danh sách điều kiện trước công bố ca bổ sung; phương án xử lý một lịch cũ 09:00–09:30 và một khoản người bệnh đã nộp. Chưa có dữ kiện về trạng thái thực hiện, giá trị khoản nộp, phí hủy hoặc quyền lợi nên không tự kết luận số tiền hoàn.

<details>
<summary>Đáp án gợi ý Bài 1–5</summary>

**Bài 1.**

| Khung | Kết luận | Lý do |
|---|---|---|
| 11:30–12:00 | Được | Nằm trọn trong giờ K-02 và ca BS-17; kết thúc đúng 12:00 được phép với đệm bằng 0 |
| 12:00–12:30 | Không | K-02 và BS-17 nghỉ giữa hai phiên; cơ sở mở cửa không thay thế được lịch này |
| 15:30–16:00 | Được | Nằm trọn trong tất cả lịch bắt buộc, kết thúc đúng giờ hết ca BS-17 |
| 16:00–16:30 | Không | BS-17 không còn ca từ 16:00 dù K-02 vẫn tiếp nhận |

Khoảng nửa mở cho phép hai lịch tiếp giáp không chồng lấn, nhưng không tạo thêm thời gian làm việc sau mốc đóng ca.

**Bài 2.** Bốn tiêu chí: (1) khi Y-A và Y-B cùng xác nhận một chỗ, chỉ Y-A thành công theo giả định, Y-B nhận lý do hết chỗ; (2) gửi lại Y-A trả lịch đã tạo, không tạo bản thứ hai; (3) sau xác nhận trùng, giữ mã tham chiếu H-901 và nhật ký gộp, lịch của Y-A vẫn chiếm đúng một chỗ, không tự hủy; (4) chỉ vai trò được giao gộp hồ sơ, quầy đặt lịch không tự mở rộng quyền đọc lịch sử. Sau cùng có **một lịch chiếm chỗ**. Lưu mã yêu cầu, mã lịch, tài nguyên/khoảng thời gian, kết quả từng lần xác nhận và sự kiện gộp có người thực hiện, thời điểm, lý do, tham chiếu trước–sau. Khả dụng thuộc tài nguyên nên hai mã hồ sơ không tạo thêm công suất.

**Bài 3.**

| Bên chịu | Phải thu trước hủy | Phải thu sau hủy | Đã thu | Phải hoàn | Trạng thái hiện tại |
|---|---:|---:|---:|---:|---|
| Người bệnh | 150.000 | 0 | 150.000 | 150.000 | Chờ hoàn cho người bệnh |
| Bảo hiểm | 250.000 | 0 | 0 | 0 | Dừng phần chưa gửi đề nghị thanh toán, không có tiền để hoàn |
| Doanh nghiệp | 50.000 | 0 | 50.000 | 50.000 | Chờ hoàn cho doanh nghiệp theo chứng từ gốc |
| Tổng | 450.000 | 0 | 200.000 | 200.000 | Chưa được ghi đã hoàn |

Điều chỉnh giảm 450.000 đồng gồm 200.000 đồng đã thu phải hoàn và 250.000 đồng chưa thu bị dừng: `450.000 = 200.000 + 250.000`. Việc duyệt không phải bằng chứng tiền đã chuyển; chỉ ghi đã hoàn cho từng bên khi giao dịch tương ứng được xác nhận thành công, có liên kết khoản thu gốc, CD-E3 và quyết định điều chỉnh. Nếu một giao dịch thất bại thì bên đó vẫn chờ xử lý, không làm bên còn lại mất dấu giao dịch thành công.

**Bài 4.** Bốn tiêu chí có thể viết như sau:

1. Given nhân sự chỉ có quyền lập lịch, When yêu cầu sửa KQ-E4, Then từ chối và lưu sự kiện vì thành viên K-02 không đồng nghĩa có quyền điều chỉnh.
2. Given người sửa/người duyệt đã được phân công, When điều chỉnh được duyệt và phát hành, Then tạo phiên bản 2 liên kết phiên bản 1, không sửa đè và không xóa bản cũ vì cần truy vết bản từng được phát hành.
3. Given dịch vụ thực hiện ngày 31/05 tại K-01, When xem bản điều chỉnh ngày 03/06, Then nguồn thực hiện vẫn K-01; phân biệt thời gian điều chỉnh và đơn vị hiện xử lý.
4. Given phiên bản 1 đã trả qua cổng người bệnh, When phiên bản 2 phát hành, Then cập nhật liên kết bản hiện hành và ghi nhận việc thông báo/cập nhật theo quyền, vẫn giữ bản cũ để truy vết và chỉ rõ đã được thay thế; không công khai kết quả cho người ngoài phạm vi.

Nhật ký cần mã đối tượng, mã phiên bản trước/sau, người đề nghị, người sửa, người duyệt, lý do, thời điểm ghi nhận/phát hành, phân công hoặc phê duyệt liên quan và nơi đã nhận bản cũ. Các trường này chứng minh được ai chịu trách nhiệm ở từng mốc.

**Bài 5.** Chỉ khoảng 08:00–08:30 có đủ giao thời gian giữa đơn vị, BS-17 và P-03, với điều kiện quyết định mở bổ sung đã được phê duyệt đúng quyền, xác định rõ phạm vi ghi đè NG-01 và các phụ thuộc cần thiết đều sẵn sàng. Khoảng 08:30–09:00 vướng bảo trì; khoảng 09:30–10:00 thiếu ca BS-17. Trước công bố phải kiểm tra quyết định mở, lịch đơn vị, phân công nhân sự, phòng/bảo trì, bộ phận hỗ trợ và công suất còn lại. Lịch cũ 09:00–09:30 không có đủ ca BS-17 nên phải vào danh sách điều phối, giữ liên kết lịch gốc và ghi phương án được duyệt/phản hồi người bệnh. Trước khi kết luận hoàn hoặc chuyển tiền cần biết dịch vụ đã thực hiện đến đâu, khoản thu gắn với dịch vụ nào, người bệnh chọn phương án nào và chính sách áp dụng. Thiếu các dữ kiện đó thì giữ công việc tài chính chờ đối chiếu, không tự cho bằng 0 hoặc tự hoàn toàn bộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ô Slot còn trống chưa đủ để cam kết tiếp nhận người bệnh?
2. Lịch hẹn và lượt khám khác nhau thế nào khi cơ cấu thay đổi giữa ngày đặt và ngày phục vụ?
3. Tại sao quy tắc “bản cấu hình mới nhất luôn thắng” không đủ để xử lý ngày nghỉ và ca bổ sung?
4. Thời gian hiệu lực nghiệp vụ khác thời gian ghi nhận ở điểm nào, và thay đổi được nhập muộn gây rủi ro gì?
5. Khi chuyển đơn vị thực hiện, tại sao phải kiểm tra lại bên chịu phí dù tên dịch vụ không đổi?
6. Khi nào nên dùng nguồn lịch sử, đơn vị đang xử lý và ánh xạ cơ cấu hiện hành trong báo cáo?

<details>
<summary>Đáp án gợi ý câu hỏi 1–6</summary>

1. Ô trống chỉ là một thông tin về khoảng thời gian/tài nguyên. Còn phải kiểm tra hiệu lực đơn vị, tất cả tài nguyên bắt buộc, ngày nghỉ, khoảng đệm, công suất khi xác nhận và quyền thao tác; một lớp không hợp lệ vẫn phải chặn.
2. Lịch hẹn là kế hoạch, có thể đổi phương án nhưng phải giữ nguồn đặt; lượt khám là lần tiếp nhận thực tế có đơn vị và mốc riêng. Dời lịch không tự tạo lượt khám hoặc viết lại lượt đã tiếp nhận ở đơn vị cũ.
3. Bản mới có thể còn dự thảo hoặc ngoài phạm vi quyền ghi đè. Phải xét phê duyệt, thời gian hiệu lực, phạm vi, khóa cứng và tài nguyên phụ thuộc, nếu không một ca bác sĩ mới nhập có thể mở nhầm cả đơn vị đang nghỉ.
4. Hiệu lực xác định thời điểm phục vụ mà quyết định áp dụng; ghi nhận xác định lúc hệ thống biết quyết định. Nhập muộn có thể làm giao dịch đã phát sinh không khớp quyết định, nên cần danh sách ảnh hưởng và xử lý sai lệch thay vì giả lập đã biết từ trước.
5. Giá, hợp đồng và điều kiện quyền lợi có thể phụ thuộc nơi/thời gian thực hiện, không chỉ mã dịch vụ. Giữ rõ phần dự kiến và phần đã xác nhận, không âm thầm chuyển phần bảo hiểm sang người bệnh hoặc coi xác nhận quyền lợi là tiền đã thu.
6. Dùng nguồn lịch sử khi đối chiếu dịch vụ/doanh thu tại nơi phát sinh; dùng đơn vị đang xử lý để phân công công việc tồn; dùng ánh xạ có phiên bản khi tổng hợp theo cơ cấu báo cáo hiện hành. Tách ba góc nhìn để thay đổi cách tổng hợp không làm đổi chứng từ nguồn.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra đủ lịch cơ sở, đơn vị, dịch vụ, nhân sự và tài nguyên trên toàn bộ khoảng chiếm dụng, kể cả khoảng đệm.
- [ ] Có ca kiểm thử kết thúc đúng mốc, vượt mốc, tiếp giáp và ca qua nửa đêm; lưu đúng múi giờ địa điểm.
- [ ] Chỉ bản đã phê duyệt, đúng thời gian hiệu lực được dùng để công bố chỗ; bản dự thảo không tạo khả dụng.
- [ ] Ca bổ sung nêu rõ phạm vi được mở lại, quyết định được thay thế và quyền phê duyệt; khóa cứng vẫn được kiểm tra.
- [ ] Hai quầy xác nhận chỗ cuối chỉ có số lịch trong công suất cho phép; gửi lại cùng yêu cầu không tạo thêm lịch.
- [ ] Lịch tương lai tại đơn vị hết hiệu lực có phương án xử lý và kiểm tra lại khi tiếp nhận, không tự đổi toàn bộ lịch sử.
- [ ] Công bố nghỉ hoặc cơ cấu mới sinh danh sách lịch, lượt khám, chỉ định, kết quả, cấp phát và viện phí còn ảnh hưởng, mỗi việc có người nhận xử lý.
- [ ] Gộp hồ sơ giữ tham chiếu cũ và nhật ký; không tự giải phóng chỗ, hủy lịch, hoàn tiền hoặc mở rộng quyền đọc.
- [ ] Hủy dịch vụ tách điều chỉnh phải thu và hoàn tiền; đối chiếu riêng số phải chịu, đã thu, chờ hoàn/đã hoàn của từng bên.
- [ ] Điều chỉnh kết quả giữ bản đã phát hành, đơn vị nguồn, liên kết phiên bản và việc cập nhật nơi đã nhận bản cũ theo quyền.
- [ ] Thay đổi quyền theo nhiệm vụ và thời gian đã được thử cho cả cho phép/từ chối; người tiếp nhận công việc tồn có phân công rõ.
- [ ] Có thể truy ra người, thời điểm, lý do, phiên bản trước–sau và phê duyệt; lỗi phiên bản hoặc giao dịch thất bại không bị hiển thị như thành công.

## 10. Điểm chốt

Một mô hình lịch tốt phải trả lời đồng thời ba câu hỏi: **có thể phục vụ lúc đó không, đơn vị nào chịu trách nhiệm ở mốc đó, và dấu vết nào phải được giữ khi có thay đổi**. Câu trả lời cần nhất quán từ đặt hẹn đến tiếp nhận, chỉ định, trả kết quả, cấp phát thuốc và viện phí.

Không sửa dữ liệu quá khứ để làm đẹp cơ cấu hiện tại. Không dùng thay đổi lịch để suy ra dịch vụ đã hủy, tiền đã hoàn hoặc quyền lợi vẫn giữ nguyên. Hãy quản lý hiệu lực, bàn giao, công suất và quyền truy cập như những phần của cùng một quy trình vận hành có thể kiểm chứng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu theo **FHIR R4, phiên bản 4.0.1**, để tra cứu cách phân tách dữ liệu vận hành, không khẳng định đây là phiên bản mới nhất hay yêu cầu mọi hệ thống phải dùng FHIR. Chính sách nghỉ, thứ tự ưu tiên, quyền phê duyệt và số tiền trong bài là mô phỏng; các tài nguyên FHIR không tự quyết định lịch nghỉ pháp định, quyền lợi hoặc mức hoàn của một cơ sở.

1. [HL7 FHIR R4 – Schedule](https://hl7.org/fhir/R4/schedule.html)
   Tra cứu lịch khả dụng, đối tượng được xếp lịch và việc kiểm tra nhiều lịch tài nguyên; phân biệt thông tin khả dụng với lịch hẹn thực tế.
2. [HL7 FHIR R4 – Slot](https://hl7.org/fhir/R4/slot.html)
   Tra cứu khoảng thời gian rảnh/bận, chỗ bị khóa và giới hạn đặt chỗ; lưu ý Slot không tự chứa quy tắc lặp lịch tuần.
3. [HL7 FHIR R4 – Organization](https://hl7.org/fhir/R4/organization.html)
   Tra cứu định danh và quan hệ đơn vị cha–con, phân biệt cơ cấu tổ chức với địa điểm vật lý. Cơ chế hiệu lực, kế nhiệm và bàn giao trong bài vẫn phải được đặc tả riêng, không suy ra chỉ từ cờ `active`.
4. [HL7 FHIR R4 – PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html)
   Tra cứu vai trò, tổ chức, địa điểm, dịch vụ và khoảng thời gian phân công của nhân sự; dùng để đối chiếu mô hình phân công, không thay thế chính sách cấp quyền ứng dụng.
5. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html)
   Tra cứu tác nhân, hoạt động và nguồn gốc của một phiên bản dữ liệu khi tạo hoặc điều chỉnh; phân biệt dấu vết nguồn gốc với ghi nhận sự kiện truy cập/kiểm toán.
