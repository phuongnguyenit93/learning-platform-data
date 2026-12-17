# Bàn giao mẫu giữa điểm lấy, vận chuyển và nơi nhận

> **Trọng tâm bài học:** Đối soát từng dòng dữ liệu qua ba hàng đợi A/T/R bằng nguồn, phạm vi, phiên bản và phản hồi có thẩm quyền. **Nguyên tắc cốt lõi:** Chỉ chấp nhận nghiệp vụ hợp lệ mới đổi trách nhiệm dữ liệu; biên nhận kỹ thuật, gửi lặp hay kết luận khớp không tạo sự kiện chuyên môn, kết quả hoặc giao dịch tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt gói dữ liệu, dòng bàn giao, lần gửi, biên nhận kỹ thuật và chấp nhận trách nhiệm dữ liệu.
- Lập bảng đối chiếu ba hàng đợi mà không lấy trạng thái mới nhất ở một nơi áp lên toàn chuỗi.
- Mô tả xác nhận theo từng dòng, đúng người nhận, phạm vi, mã tương quan và phiên bản.
- Xử lý nhận một phần, phản hồi cũ, gửi lặp, thiếu quyền hoặc dữ liệu mâu thuẫn mà không làm mất chủ việc.
- Tách kết luận bàn giao dữ liệu khỏi xác nhận chuyên môn, phát hành kết quả và các khoản thu/hoàn tiền.

## 1. Phạm vi: đối soát bản ghi qua ba hàng đợi, không hướng dẫn bàn giao vật lý

Tên bài giữ cách gọi các chặng nghiệp vụ để BA nhận diện đúng những hệ thống cần đối chiếu. Trong toàn bộ nội dung, **điểm lấy**, **vận chuyển** và **nơi nhận** chỉ được biểu diễn bằng ba hàng đợi bản ghi `A`, `T`, `R`. Người học làm việc với mã và thẻ giấy mô phỏng phi sinh học. Không có vật liệu thật hoặc hoạt động thực tế nào được tổ chức theo bài học này.

Bài chỉ giải quyết vấn đề quản trị dữ liệu: một dòng đã được hàng đợi nào chấp nhận, đang dựa vào phiên bản nào, ai theo dõi phần chưa được xác nhận và bằng chứng nào cho phép đóng việc đối soát. Các sự kiện thuộc thẩm quyền chuyên môn, nếu được hệ thống nguồn cung cấp, là đầu vào đã được xác nhận sẵn; phần mềm điều phối không diễn giải hay tạo ra chúng.

> **Giới hạn bắt buộc:** Không mô tả cách thu gom, xử lý, bảo quản, đóng gói, vận chuyển hoặc bàn giao vật lý; không đánh giá mức phù hợp của vật phẩm, không đề cập tác nhân hay mẫu thật, không có thông số hoặc quy trình phòng xét nghiệm. Bài không hướng dẫn chẩn đoán hoặc điều trị. Mọi hồ sơ, thẻ, vai trò, giờ, số tiền và chính sách dưới đây đều là giả lập để học phân tích nghiệp vụ.

Nội dung thuộc BUSINESS_DOMAIN_HEALTHCARE, nối dữ liệu từ lịch, lượt, chỉ định tới kết quả và viện phí/bảo hiểm. Kiến thức BA cơ bản đã có trong BUSINESS_ANALYSIS. Trọng tâm ở đây là ranh giới đối tượng, chuỗi trách nhiệm và khả năng tái dựng một kết luận qua nhiều nguồn.

## 2. Một câu “đã bàn giao” có thể che giấu nhiều việc khác nhau

Một màn hình ghi “đã gửi”, một màn hình khác ghi “đã nhận”, còn báo cáo tổng hợp ghi “hoàn thành” chưa chắc cùng nói về một mốc. Thông điệp có thể đã tới hệ thống đích nhưng chưa được gắn đúng hồ sơ. Người dùng có thể đã mở dòng dữ liệu nhưng chưa được giao quyền xác nhận. Một gói có hai dòng nhưng mới có một dòng được chấp nhận.

BA cần hỏi rõ **đối tượng nào**, **mốc nào**, **phạm vi nào** thay vì chỉ thêm một trạng thái chung.

| Câu trên màn hình | Nó có thể chứng minh điều gì? | Điều chưa được phép suy ra |
|---|---|---|
| Đã tạo gói | Có một ảnh chụp dữ liệu có mã và phiên bản | Gói đã được gửi hoặc bên kia đã nhận |
| Đã gửi | Có lần gửi được ghi nhận ở nguồn | Đích đã lưu đủ, hiểu đúng hoặc nhận trách nhiệm |
| Cổng đã nhận | Hệ thống đích trả biên nhận cho lần gửi | Người có quyền đã chấp nhận từng dòng |
| Đã đối chiếu dòng | Có kết luận về liên kết dữ liệu của dòng xác định | Mọi dòng trong gói đều đạt |
| Đã chấp nhận trách nhiệm dữ liệu | Đúng vai trò nhận trách nhiệm đối với dòng/phạm vi được nêu | Có sự kiện vật lý, hoạt động chuyên môn hoặc kết quả mới |
| Đã đóng đối soát chặng | Các dòng thuộc chặng đã có kết luận theo quy tắc | Chuỗi ba hàng đợi hoàn tất hoặc tài chính đã tất toán |

Không dùng từ “đến” khi thực chất chỉ biết một thông điệp đã tới cổng. Trong bài này nên ghi rõ “bản ghi đã vào hàng đợi R” hoặc “R đã chấp nhận liên kết dữ liệu L1/v1”. Cách viết đó ngăn người đọc hiểu một kết luận dữ liệu thành bằng chứng ngoài hệ thống.

## 3. Tách đúng đối tượng và không gian định danh

Các mã dưới đây là ví dụ tự đặt, không phải mã chuẩn FHIR. Cùng một chuỗi ký tự ở hai nguồn không đủ để chứng minh đó là cùng một đối tượng.

| Đối tượng | Ví dụ giả lập | Vai trò trong đối soát |
|---|---|---|
| Hồ sơ đại diện người bệnh | `CS-G/HS-05` | Liên kết được quản lý theo thẩm quyền định danh |
| Lịch hẹn | `CS-G/LH-05` | Ngữ cảnh lịch; không chứng minh chặng dữ liệu đã được nhận |
| Lượt phục vụ | `CS-G/LK-05` | Ngữ cảnh của yêu cầu, giữ riêng với lịch |
| Chỉ định/yêu cầu | `CS-G/CD-01/v1` | Nguồn phạm vi được phép liên kết |
| Bản ghi mã mẫu mô phỏng | `CS-G/M-01/v1` | Bản ghi định danh, không phải số lần gửi hoặc lần in |
| Thẻ giấy mô phỏng | `DEMO-CARD-01` | Đạo cụ để đọc mã trong bài tập, không tạo sự kiện chuyên môn |
| Hồ sơ điều phối | `DG-05/v1` | Tập hợp các dòng theo một ảnh chụp dữ liệu |
| Dòng đối soát | `DG-05/L1/v1` | Đơn vị nhỏ nhất để xác nhận, từ chối hoặc chuyển trách nhiệm dữ liệu |
| Bản ghi bàn giao chặng | `H-AT-05/v1` | Quan hệ A → T cho các dòng được liệt kê |
| Lần gửi | `SEND-AT-01` | Dấu vết một lần truyền của đúng bản ghi chặng |
| Biên nhận kỹ thuật | `TECH-AT-01` | Kết luận về tiếp nhận thông điệp, không thay xác nhận nghiệp vụ |
| Chấp nhận dòng | `ACK-AT-L1-01` | Bằng chứng nhận đúng dòng, phiên bản, bên nhận và phạm vi |
| Bản kết quả | `CS-G/KQ-01/v1` | Đối tượng nguồn riêng; không được sinh ra từ ACK bàn giao |
| Hồ sơ tài chính | `CS-G/TC-05` | Nghĩa vụ, phân bổ và giao dịch tiền, có nguồn riêng |

Khóa đối chiếu nên đủ phân biệt **nguồn cấp mã + loại đối tượng + mã + phiên bản cần dùng**. Ví dụ `CS-G/M-01/v1` và `CS-H/M-01/v1` chưa phải cùng bản ghi. Một bảng ánh xạ có người duyệt có thể xác nhận quan hệ; BA không lấy sự giống nhau về ký tự làm căn cứ ghép tự động.

Bản ghi bàn giao cần tham chiếu dòng điều phối, dòng điều phối tham chiếu yêu cầu và bản ghi mã. Không dùng mã lần gửi làm khóa của bản ghi mã mẫu. Nếu không giữ ranh giới này, việc gửi lại ba lần sẽ bị báo thành ba đối tượng mới.

## 4. Ba hàng đợi không có nghĩa là chỉ có ba chủ trách nhiệm

`A`, `T`, `R` là các điểm nhận và xử lý **bản ghi hành chính**. Trong mỗi điểm có thể có người phụ trách dữ liệu, người được quyền xác nhận và người quản lý ngoại lệ. Tên hàng đợi không tự chứng minh một cá nhân đang nhận trách nhiệm.

Cần tách hai lớp:

1. **Chủ theo dõi toàn chuỗi:** điều phối nội bộ `DP-05` giữ việc đối soát từ đầu tới khi có kết luận theo phạm vi. Chấp nhận ở T hoặc R không tự xóa vai trò theo dõi này.
2. **Chủ dữ liệu hiện hành của từng dòng ở từng bước:** A tiếp tục chịu trách nhiệm dữ liệu chưa được T chấp nhận; sau khi T nhận hợp lệ, T giữ phần trách nhiệm đó cho tới phản hồi hợp lệ của R theo chính sách giả lập.

| Trạng thái quan sát của một dòng | Chủ dữ liệu theo ca giả lập | Người phải theo dõi ngoại lệ |
|---|---|---|
| A tạo bản ghi, chưa gửi | A | DP-05 nếu đã đưa vào phạm vi đối soát |
| Đã gửi A → T, chỉ có biên nhận kỹ thuật | A | DP-05 theo dõi phản hồi; T xử lý hàng đợi nhận theo phân công |
| T đã chấp nhận đúng dòng/phiên bản | T cho phạm vi đã nhận | DP-05 giữ theo dõi toàn chuỗi |
| T gửi tiếp T → R, R chưa nhận hợp lệ | T | DP-05 và đầu mối T của dòng |
| R từ chối hoặc người phản hồi không đủ quyền | T chưa được giải phóng trách nhiệm dữ liệu | DP-05 giao việc xác minh đúng thẩm quyền |
| R nhận hợp lệ | R cho phạm vi được xác nhận | DP-05 đối soát và đóng đúng phạm vi |
| Nguồn sửa liên kết sau khi R đã nhận | Không tự đảo chủ bằng bản sửa | Chủ hiện tại cùng chủ nguồn xử lý ngoại lệ có quyết định |

Đây là chính sách mẫu của bài, không phải quy định chuyển trách nhiệm chuyên môn hoặc pháp lý. Khi đưa vào dự án thật, BA cần có chủ sở hữu quy trình xác nhận từng loại trách nhiệm, không dùng bảng này để suy ra trách nhiệm ngoài phạm vi dữ liệu.

### 4.1. Nhận một phần phải thể hiện theo dòng

Giả sử H-AT-05 có L1 và L2. T nhận L1, chưa nhận L2. Không nên ép cả gói vào một trong hai nhãn “đã nhận hết” hoặc “chưa nhận gì”. Bảng đúng cần thể hiện L1 thuộc T, L2 còn thuộc A, hai dòng có kết luận khác nhau và đều có đầu mối theo dõi.

Số gói đã truyền không phải số dòng đã được nhận. Số người mở màn hình cũng không phải số lần nhận hợp lệ.

## 5. Hợp đồng dữ liệu của một lần bàn giao

Một hồ sơ đầy đủ phải cho phép người không tham gia ban đầu hiểu được phản hồi đang trả lời cho điều gì. Đặt tên “OK” trong một cột ghi chú là chưa đủ.

| Nhóm dữ liệu | Trường hoặc bằng chứng cần xác định | Vì sao cần |
|---|---|---|
| Phạm vi | Mã chặng, từ hàng đợi nào tới hàng đợi nào, loại trách nhiệm dữ liệu | Không nhầm A → T với T → R |
| Ảnh chụp | Mã gói, phiên bản gói, phiên bản danh mục và thời điểm chốt | Tránh xác nhận một nội dung đang thay đổi |
| Từng dòng | ID dòng, phiên bản dòng, yêu cầu và bản ghi mã được tham chiếu | Có thể nhận một phần và đối chiếu sai lệch |
| Chủ thể | Mã hồ sơ, lượt và căn cứ ánh xạ đã được duyệt | Không tự ghép hồ sơ chỉ vì mã nhìn giống |
| Bên gửi | Hệ thống nguồn, người thao tác, vai trò có hiệu lực | Phân biệt gửi thay với người chịu trách nhiệm nguồn |
| Bên nhận | Tổ chức/hàng đợi, người xác nhận, phạm vi quyền | Một phản hồi không đủ quyền không đổi chủ |
| Tương quan | ID yêu cầu nghiệp vụ, ID lần gửi, ID phản hồi và phản hồi gốc | Truy ra một sự việc qua nhiều lần truyền |
| Thời điểm | Giờ nguồn, giờ hệ thống nhận, giờ áp dụng và múi giờ | Không coi thời điểm nhận là thời điểm sự kiện |
| Kết luận | Nhận/từ chối/chờ xác minh, phạm vi, lý do, bản được xét | Tránh coi phản hồi thiếu dữ kiện là đã nhận |
| Bằng chứng | Tham chiếu căn cứ, quyết định, bản ghi trước/sau, nhật ký | Có thể kiểm tra lại khi nguồn đính chính |
| Việc còn mở | Chủ, điều đang thiếu, mốc rà soát hành chính | Không đóng nhầm vì đã gửi nhắc |

Không cần đưa toàn bộ nội dung hồ sơ vào từng thông điệp. Vai trò điều phối có thể chỉ cần mã tham chiếu, phiên bản, tình trạng liên kết và đầu mối xử lý. Siêu dữ liệu cũng có thể nhạy cảm, nên không mặc định rằng ai không xem nội dung thì được xem mọi mã hoặc quan hệ.

### 5.1. Mẫu một kết luận nghiệp vụ dữ liệu

```text
Bản ghi phản hồi: ACK-AT-L1-01
Chặng được trả lời: H-AT-05/v1, A -> T
Dòng được xét: DG-05/L1/v1
Yêu cầu nguồn: CS-G/CD-01/v1
Bản ghi mã: CS-G/M-01/v1
Kết luận: chấp nhận trách nhiệm đối soát dữ liệu của đúng dòng
Người xác nhận: T-01, vai trò tiếp nhận dữ liệu T, đúng phạm vi ca
Thời điểm nguồn: ngày D 08:05 UTC+07:00
Thời điểm nền tảng nhận: ngày D 08:05 UTC+07:00
Mã sự kiện nghiệp vụ: EVT-AT-L1-01
Không kết luận: hoạt động vật lý, hoàn thành dịch vụ, có kết quả hoặc thu tiền
```

Mẫu là nội dung nghiệp vụ để thảo luận, không phải schema tích hợp đầy đủ. Hệ thống thực tế cần đặc tả cơ chế nhận diện nguồn, kiểm soát quyền và tính toàn vẹn phù hợp; một trường tự khai “vai trò T” trong thông điệp không đủ để cấp quyền.

## 6. Tách trạng thái truyền, kết luận dữ liệu và tiến độ toàn chuỗi

Một trạng thái nên trả lời một câu hỏi. Không nên dùng `RECEIVED` để vừa chỉ cổng có thông điệp, vừa chỉ R đã nhận trách nhiệm, vừa chỉ tài chính đã đủ chứng từ.

| Trục | Ví dụ nhãn nội bộ của bài | Câu hỏi nó trả lời |
|---|---|---|
| Lần gửi | Chờ gửi, đã gửi, có biên nhận, lỗi, chưa rõ phản hồi | Lần truyền này tới đâu? |
| Kết luận từng dòng/chặng | Chờ xét, chấp nhận, từ chối, chờ xác minh | Bên nhận đã kết luận gì về dòng nào? |
| Hiệu lực phiên bản | Hiện hành, bị thay thế, đang tranh chấp liên kết | Phản hồi đang áp dụng cho nội dung nào? |
| Trách nhiệm | Chủ hiện tại, bên được đề nghị nhận, chủ theo dõi | Ai phải hành động tiếp? |
| Đối soát toàn chuỗi | Đang đối chiếu, có ngoại lệ, khớp trong phạm vi, đã đóng | Đã đủ bằng chứng A/T/R chưa? |
| Nguồn chuyên môn/kết quả | Chỉ hiển thị trạng thái đầu vào được phép | Nguồn có thẩm quyền đã xác nhận gì riêng? |
| Tài chính | Chờ đối soát, phải thu, chờ hoàn, đã hoàn theo chứng từ | Nghĩa vụ và dòng tiền ở đâu? |

Các nhãn là thiết kế mẫu, không tuyên bố tương ứng một-một với mã chuẩn. Màn hình có thể tổng hợp nhưng phải cho phép mở xuống các trục gốc. Nếu L1 đã nhận còn L2 chờ xác minh, hiển thị “nhận 1/2 dòng; L2 chủ A; ngoại lệ EX-02” sẽ hữu ích hơn một nhãn vàng “đang xử lý”.

```mermaid
flowchart TD
    A["Chốt phạm vi dữ liệu có phiên bản"] --> B["Ghi lần gửi đúng chặng"]
    B --> C["Đối chiếu biên nhận kỹ thuật"]
    C --> D["Xét phản hồi theo từng dòng"]
    D --> E{"Đúng nguồn quyền phạm vi và bản?"}
    E -- Không --> F["Giữ chủ hiện tại và mở ngoại lệ"]
    E -- Có --> G{"Bên nhận chấp nhận?"}
    G -- Chưa --> F
    G -- Có --> H["Ghi một lần nhận trách nhiệm dữ liệu"]
    H --> I{"Đủ bằng chứng các chặng của dòng?"}
    I -- Chưa --> J["Theo dõi chặng dữ liệu kế tiếp"]
    J --> B
    I -- Đủ --> K["Đối soát sổ nguồn sổ nhận và ngoại lệ"]
    F --> D
    K --> L["Đóng đúng phạm vi dữ liệu với bằng chứng"]
```

Sơ đồ chỉ mô tả xử lý bản ghi. Nhánh “chặng kế tiếp” không phải hướng dẫn di chuyển hay xử lý một vật phẩm.

## 7. Phiên bản, mã tương quan và phản hồi đến không đúng thứ tự

### 7.1. Một phiên bản gói không thay mọi phiên bản thành phần

Gói `DG-05/v2` có thể gồm L1/v1 không đổi và L2/v2 đã đính chính. Nếu L1 được T chấp nhận đúng trên gói v1, việc lập gói v2 không mặc nhiên làm xác nhận L1 trở thành sai. Cần xem thay đổi có ảnh hưởng phạm vi L1 hay không, đồng thời giữ được quan hệ giữa gói và phiên bản dòng.

Ngược lại, ACK L2/v1 không đủ để nhận L2/v2 chỉ vì hai dòng cùng ID. Khi nội dung liên kết cần xác nhận đã thay đổi, người nhận phải xét đúng phiên bản được yêu cầu.

### 7.2. Gửi lặp không phải nhận thêm

Phân biệt ba mã:

- **ID sự việc nghiệp vụ:** cùng ý định bàn giao dữ liệu cho cùng dòng/phạm vi.
- **ID lần gửi:** một sự việc có thể có nhiều lần truyền do thiếu phản hồi.
- **ID sự kiện phản hồi:** giúp nhận ra thông báo chấp nhận đã áp dụng trước đó.

Cùng sự kiện phản hồi được nhận lại chỉ tạo thêm dấu vết lần truyền nếu cần, không đổi chủ lần hai hoặc tăng bộ đếm dòng đã nhận. Nếu cùng ID sự kiện nhưng nội dung khác, phải mở ngoại lệ xung đột, không âm thầm chọn bản tới sau.

### 7.3. Đến muộn khác với có hiệu lực muộn

Một ACK tạo lúc 08:05 nhưng tới trung tâm 08:10 khác với ACK được tạo lúc 08:10. Trong cả hai trường hợp vẫn phải kiểm tra phiên bản và quyền tại mốc áp dụng đã được quy định. Không lấy giờ nhận muộn để sửa giờ nguồn, cũng không ghi lùi kết luận chỉ để biểu đồ trông liền mạch.

Nếu phản hồi của L2/v1 tới sau khi đã có L2/v2, giữ nó như lịch sử và xác định có được áp dụng hay không. Trong ca chính, ACK cũ không đáp ứng phạm vi hiện hành nên không đổi chủ và không đóng ngoại lệ mới.

## 8. Sản phẩm mẫu: hai dòng dữ liệu đi qua A, T và R

### 8.1. Dữ kiện và chính sách giả lập

Ngày `D` là ngày mô phỏng; mọi mốc dùng UTC+07:00. Không có thời hạn chuyên môn hoặc yêu cầu hành động ngoài hệ thống.

- Hồ sơ `CS-G/HS-05` và lượt `CS-G/LK-05` đã được xác minh hành chính bởi nguồn có thẩm quyền.
- `DG-05/v1` có hai dòng L1 và L2. L1 tham chiếu `CD-01/v1`, `M-01/v1`; L2 tham chiếu `CD-02/v1`, `M-02/v1`.
- Các mã M là bản ghi của thẻ mô phỏng, không phải vật liệu thật. Hai yêu cầu chỉ là mã dịch vụ trừu tượng; không diễn giải nội dung.
- Nguồn yêu cầu đã có `CD-02/v2` đính chính mã đơn vị nguồn hành chính. Phạm vi dịch vụ và giá không đổi. A chưa phản ánh v2 ở ảnh chụp ban đầu.
- `DP-05` theo dõi toàn chuỗi. A-01 được chốt dữ liệu nguồn; T-01 được nhận dữ liệu tại T; R-01 chỉ xem, còn R-02 được nhận đúng phạm vi tại R.
- Việc đổi chủ dữ liệu chỉ xảy ra với dòng đã có phản hồi hợp lệ. Biên nhận kỹ thuật và mở màn hình không đổi chủ.

### 8.2. Sổ sự kiện và kết luận phải giữ

| Mốc | Dữ kiện được cho sẵn | Kết luận hợp lệ | Không được suy ra |
|---|---|---|---|
| 08:00 | A chốt DG-05/v1, L1/v1 và L2/v1 | Hai dòng trong ảnh chụp; chủ dữ liệu hiện tại A | T hoặc R đã nhận |
| 08:02 | A gửi H-AT-05/v1 gồm L1/v1, L2/v1; cổng T trả TECH-AT-01 | Có một chặng dữ liệu, một lần gửi có biên nhận | Đã đổi chủ cả hai dòng |
| 08:05 | T-01 nhận L1/v1; L2 chưa chấp nhận vì yêu cầu nguồn hiện hành là CD-02/v2 | L1 chủ T; L2 chủ A; ngoại lệ EX-02 do A-01 xử lý, DP-05 theo dõi | L1 thất bại theo L2 hoặc L2 tự nhận theo L1 |
| 08:06 | A-01 đối chiếu căn cứ DGC-02/v1, lập L2/v2 tham chiếu CD-02/v2; DG-05/v2 giữ L1/v1 | Đính chính hành chính có nguồn và lịch sử; chặng H-AT-05/v2 chỉ đề nghị nhận L2/v2 | Viết lại L2/v1 hoặc xóa ACK L1/v1 |
| 08:07 | T-01 nhận hợp lệ L2/v2 theo H-AT-05/v2 | Cả hai dòng do T giữ trách nhiệm dữ liệu, nhưng dựa trên hai xác nhận có phạm vi riêng | Có thêm dòng thứ ba vì đã gửi hai bản gói |
| 08:08 | Một ACK cho L2/v1 tới muộn | Lưu lịch sử, không áp lên L2/v2; EX-02 đã có kết luận theo bản mới | Ghi đè chấp nhận v2 hoặc nhận lại dòng lần hai |
| 08:09 | T gửi H-TR-05/v1 gồm L1/v1 và L2/v2; cổng R xác nhận nhận thông điệp | Có lần gửi T → R; chủ dữ liệu hai dòng vẫn T lúc chờ | Tự lấy xác nhận T thay cho R |
| 08:11 | R-02 nhận L1/v1; R-01 gửi phản hồi nhận L2/v2 nhưng không đủ quyền | L1 chủ R; L2 vẫn T; tạo EX-03 về quyền, DP-05 theo dõi | R-01 được cấp quyền vì đang thấy dòng |
| 08:12 | R-02 nhận L2/v2 trên đúng H-TR-05/v1 | L2 chuyển trách nhiệm dữ liệu sang R; lưu căn cứ quyền tại thời điểm xét | Quyền R-02 cho phép sửa nguồn CD-02 hoặc xem toàn bộ hồ sơ |
| 08:13 | Cùng EVT-TR-L2-01 được gửi lại, nội dung không đổi | Đối chiếu về phản hồi gốc; không tăng số dòng nhận | Tạo một nghĩa vụ hoặc bản ghi mã mới |
| 08:14 | DP-05 đối chiếu A/T/R, EX-02 và EX-03 đã có kết luận/bằng chứng | Đóng phạm vi đối soát dữ liệu DG-05; giữ toàn bộ lịch sử | Hoạt động chuyên môn hoặc viện phí đã hoàn thành |

EX-03 là vụ việc xử lý quyền của một phản hồi cụ thể. Không cần nâng quyền R-01 để đóng vụ việc: phản hồi bị từ chối được giữ lại, R-02 đã xác nhận đúng phạm vi, và căn cứ xử lý được lưu. Nếu có dấu hiệu dùng quyền sai khác, vụ việc kiểm tra an toàn có thể tiếp tục riêng, không bị xóa do bàn giao dữ liệu đã khớp.

### 8.3. Bảng chủ trách nhiệm sau từng lần nhận một phần

| Mốc quan sát | L1 | L2 | Việc DP-05 cần theo dõi |
|---|---|---|---|
| 08:02 | A | A | Chờ phản hồi nghiệp vụ A → T |
| 08:05 | T | A | A xử lý EX-02; không để L2 rơi khỏi danh sách |
| 08:07 | T | T | Đủ dữ liệu cho chặng T → R trong phạm vi được phép |
| 08:11 | R | T | EX-03 về phản hồi không đủ quyền; T vẫn có trách nhiệm L2 |
| 08:12 | R | R | Kiểm tra chuỗi nguồn, từng ACK và lịch sử đính chính |
| 08:14 | R | R | Đóng đối soát dữ liệu, không đóng nguồn chuyên môn/tài chính thay các chủ khác |

Bảng này không mô tả vị trí vật lý hoặc sự chuyển giao trách nhiệm chuyên môn. Mỗi nhãn chủ chỉ áp dụng với **trách nhiệm đối soát dữ liệu được nêu trong ca**.

### 8.4. Đếm đúng đầu ra

Tại mốc 08:14:

- Có **hai dòng nghiệp vụ**, không phải ba vì DG-05 có v1 và v2.
- Có **hai bản ghi mã hiện hành** M-01 và M-02. L2/v1 và L2/v2 là lịch sử của một dòng liên kết, không phải hai mẫu.
- Có **bốn chấp nhận dòng/chặng có hiệu lực**: A → T cho L1/v1; A → T cho L2/v2; T → R cho L1/v1; T → R cho L2/v2.
- ACK cũ L2/v1, phản hồi R-01 không đủ quyền và lần nhận lặp EVT-TR-L2-01 không làm tăng bốn chấp nhận đó.
- Không có kết quả mới hoặc giao dịch tiền mới được tạo chỉ vì kết luận bàn giao dữ liệu.

Nếu báo cáo chỉ đếm số dòng trong bảng thông điệp, kết quả sẽ lớn hơn hai và có thể lớn hơn bốn. Cần nêu hạt dữ liệu của từng chỉ số: dòng nghiệp vụ, phiên bản, lần gửi hay sự kiện chấp nhận.

### 8.5. Bộ đầu ra nghiệm thu ở mốc 08:14

Sản phẩm BA của ca gồm sổ sự kiện mục 8.2, bảng chủ theo thời điểm mục 8.3 và biên bản kết luận dưới đây. Các tham chiếu ACK phải dẫn tới bản ghi người xác nhận, căn cứ quyền, giờ nguồn/giờ áp dụng và phạm vi thực tế; bảng tổng hợp không thay các bằng chứng ấy.

| Phạm vi đối chiếu | Phiên bản hiện hành được xét | Bằng chứng hợp lệ phải nối được | Chủ dữ liệu tại 08:14 | Kết luận trong phạm vi |
|---|---|---|---|---|
| L1 | L1/v1 → CD-01/v1, M-01/v1 | Chấp nhận T-01 ở A → T lúc 08:05; chấp nhận R-02 ở T → R lúc 08:11 | R | Đủ hai chặng dữ liệu; không sửa nguồn hoặc tạo yêu cầu mới |
| L2 | L2/v2 → CD-02/v2, M-02/v1 | DGC-02/v1; chấp nhận T-01 lúc 08:07 và R-02 lúc 08:12; phản hồi sau gắn EVT-TR-L2-01 | R | Đủ hai chặng đúng bản hiện hành; bản L2/v1 và ACK cũ còn trong lịch sử |
| EX-02 | Đính chính nguồn hành chính | Căn cứ duyệt, L2/v1 trước sửa, L2/v2 sau sửa và xác nhận v2 | A-01 đã xử lý; DP-05 giữ kết luận | Đóng trong phạm vi chênh phiên bản, không xóa bản cũ |
| EX-03 | Hành động R-01 bị từ chối | Kết quả từ chối đổi chủ và xác nhận R-02 đúng phạm vi | DP-05 tổng hợp bằng chứng | Không cần tăng quyền R-01; giữ dấu vết hành động bị từ chối |
| Toàn đợt DG-05 | Hai dòng hiện hành, bốn chấp nhận dòng/chặng có hiệu lực | Mốc 08:14, nguồn trích xuất, quy tắc giả lập và người kết luận DP-05 | DP-05 đóng đối soát | Chỉ kết luận khớp dữ liệu; nguồn chuyên môn và tài chính có phạm vi riêng |

**Bốn lựa chọn thiết kế cần giải thích khi bàn giao:**

1. **Xác nhận ở hạt dòng/chặng:** L1 có thể do T giữ trong khi L2 còn thuộc A. Nếu chỉ có trạng thái gói, việc chưa nhận của L2 sẽ bị che, hoặc xác nhận đúng của L1 bị làm lại không cần thiết.
2. **Tách phiên bản gói và dòng:** DG-05/v2 giữ L1/v1 và đổi L2/v2. Lưu danh mục thành phần giúp bảo toàn chấp nhận L1 và buộc xét lại đúng phần L2 thay vì nhận lại cả gói hoặc mặc định nhận tất cả bản mới.
3. **Đổi chủ gắn kết quả áp dụng quyền:** R-01 nhìn thấy dòng nhưng không được nhận. Sổ giữ cả đề nghị và kết quả từ chối; chỉ phản hồi R-02 hợp lệ mới đổi chủ, nên không có khoảng trống trách nhiệm khi giao diện báo thao tác đã gửi.
4. **Tách đóng dữ liệu và đóng tiền:** Hai dòng/bốn chấp nhận không tạo bốn dịch vụ. Ở 08:14 chỉ đóng đợt dữ liệu; số hoàn hoặc số đã thu chỉ được kết luận từ ảnh chụp tài chính có nguồn và mốc riêng ở mục 11.

**Nhánh biên độc lập:** Nếu R-02 chưa nhận L2/v2 ở 08:12, thì tại 08:14 L1 thuộc R, L2 vẫn thuộc T; chỉ có ba chấp nhận dòng/chặng hiệu lực. DP-05 giữ phần L2 mở, hiển thị còn thiếu xác nhận R hợp lệ và giao mốc rà soát hành chính theo phân công. Không áp phản hồi R-01, không dùng ACK cũ và không tự viết biên bản “hai dòng đã khớp” để đóng đợt.

| Mã | Given — dữ kiện | When — thao tác | Then — đầu ra phải quan sát được |
|---|---|---|---|
| SP-01 | L1/v1 đã được T nhận, L2/v1 chưa được nhận | Chốt ảnh chụp 08:05 | L1 chủ T, L2 chủ A; 1/2 dòng nhận ở T; có EX-02 và DP-05 theo dõi |
| SP-02 | L2/v2 hiện hành đã được nhận hợp lệ | ACK L2/v1 tới muộn | Lưu đúng bản lịch sử, không đảo hiệu lực v2, không tăng dòng hay chấp nhận có hiệu lực |
| SP-03 | R-01 chỉ xem; L2 đang thuộc T | R-01 gửi nhận rồi R-02 nhận đúng phạm vi | Hành động thứ nhất bị từ chối và giữ T; hành động thứ hai mới đổi sang R; cả hai có dấu vết |
| SP-04 | Hai dòng và bốn chấp nhận đúng phạm vi đã đủ | DP-05 nghiệm thu ở 08:14 | Đóng đối soát dữ liệu với lịch sử còn đủ, không sinh kết quả hoặc nói đã tất toán |
| SP-05 | Ảnh chụp tiền 10:00 chỉ có duyệt hoàn 120.000 | Xuất biên bản trước/sau xác nhận 10:15 | Trước: 700.000 = 500.000 + 320.000 − 120.000; sau thành công: 700.000 = 380.000 + 320.000; không dùng bằng chứng tương lai cho mốc cũ |

## 9. Ngoại lệ phải có đường xử lý, không chỉ có cảnh báo

| Tình huống | Phản ứng nghiệp vụ của mô hình | Chủ và bằng chứng cần giữ |
|---|---|---|
| Chỉ có biên nhận kỹ thuật | Giữ chờ xác nhận nghiệp vụ; không đổi chủ | Chủ hiện tại và DP-05, tham chiếu lần gửi/biên nhận |
| Thiếu một dòng trong danh mục nhận | Tách phần đã nhận và phần chưa xác định | Chủ từng dòng, danh mục gốc/đích và phản hồi chênh |
| Mã đúng định dạng nhưng khác nguồn cấp | Chưa ghép thành cùng đối tượng; chuyển xác minh ánh xạ | Quản trị định danh/dữ liệu, căn cứ và quyết định liên kết |
| Hồ sơ nghi trùng | Giữ nguyên nguồn; trình người có quyền xác minh trước sửa ánh xạ | Chủ định danh; không tự gộp hoặc di chuyển tiền |
| Phản hồi bản cũ | Giữ lịch sử, kiểm tra ảnh hưởng bản mới trước áp dụng | Chủ dòng và người có quyền, phiên bản được xét cùng lý do |
| Không đủ quyền nhận | Từ chối hành động đổi chủ; giao đầu mối hợp lệ | Chủ hiện tại, kết quả kiểm tra quyền và dấu vết từ chối |
| Cùng sự kiện được nhận lặp | Tham chiếu kết quả gốc; không tạo tác động nghiệp vụ lần hai | Nhật ký truyền, ID sự kiện và kết quả đã áp dụng |
| Cùng ID sự kiện nhưng khác nội dung | Mở xung đột; không chọn bản sau một cách im lặng | Đầu mối nguồn và đối soát, hai bản dữ liệu được bảo vệ theo quyền |
| Nguồn không truy cập được | Giữ trạng thái bằng chứng chưa đủ nếu chưa có dữ kiện hợp lệ | Chủ việc, điều thiếu, mốc rà soát và bằng chứng đã biết |
| Nguồn sửa sau khi R đã nhận | Mở đính chính có liên kết; yêu cầu phản hồi mới nếu ảnh hưởng phạm vi | Nguồn sửa và chủ hiện tại; không giả đã thu hồi mọi bản cũ |
| Đề nghị hủy trong khi đang chờ | Xác định phạm vi và thẩm quyền, theo dõi phản hồi hủy riêng | Không xóa dòng, không coi đề nghị là đã hủy |

Mốc rà soát là mục tiêu hành chính của ca, không phải thời hạn xử trí y khoa. Nếu quá mốc, hệ thống cần cho thấy ai đang xử lý và phần bằng chứng còn thiếu; không được tự xác nhận thay người nhận để giảm số việc tồn.

### 9.1. Sự kiện đã biết không biến mất khi nguồn gián đoạn

Nếu đã lưu một ACK hợp lệ có đủ căn cứ trong phạm vi được phép, việc nguồn tạm không truy cập được không xóa ACK đó. Có thể tiếp tục dùng nó như bằng chứng lịch sử đã biết, đồng thời ghi giới hạn của lần kiểm tra hiện tại. Nếu cần xác nhận bản mới nhưng chưa có, phần bản mới vẫn mở. Không biến “không kiểm tra lại được” thành “chưa từng nhận” hoặc “mặc định đã nhận”.

### 9.2. Hủy và đính chính không có cùng ý nghĩa

Đính chính liên kết hành chính không tự hủy yêu cầu gốc. Hủy yêu cầu theo một quyết định hợp lệ không làm biến mất những phản hồi dữ liệu đã diễn ra. Một phiên bản kết quả sửa không tự là kết quả của một yêu cầu mới. Trong mọi trường hợp, phải chỉ rõ đối tượng được thay đổi và các chủ nguồn bị ảnh hưởng.

## 10. Quyền truy cập, nguồn gốc và dấu vết phải đi cùng nhau

### 10.1. Ma trận hành động tối thiểu

| Vai trò giả lập | Có thể làm trong bài | Không được suy ra là có quyền |
|---|---|---|
| A-01 quản trị nguồn A | Chốt/đề nghị đính chính dòng thuộc A, gửi đúng gói | Chấp nhận thay T hoặc R |
| T-01 tiếp nhận dữ liệu T | Xét dòng thuộc T, phản hồi và đề nghị chặng tiếp theo | Sửa quyết định nguồn, kết quả hoặc viện phí |
| R-01 người xem tại R | Xem phần tối thiểu được cấp | Nhận trách nhiệm hay phê duyệt liên kết |
| R-02 người xác nhận tại R | Nhận/từ chối đúng phạm vi theo quyền hiệu lực | Đọc mọi hồ sơ vì đã nhận một dòng |
| DP-05 điều phối đối soát | Xem trạng thái cần thiết, giao ngoại lệ, tổng hợp bằng chứng | Tự tạo ACK của các bên hoặc cấp quyền cho mình |
| Người duyệt đính chính | Duyệt thay đổi đúng loại dữ liệu và phạm vi | Ghi lại lịch sử như thể bản sai chưa từng tồn tại |
| Tài chính | Xem tham chiếu cần thiết và xử lý theo quyết định tài chính | Kết luận về liên kết ngoài phạm vi đã được xác nhận |

Kiểm tra quyền không chỉ ở giao diện. Mô hình nghiệp vụ phải yêu cầu xác minh tại điểm áp dụng hành động, vì dữ liệu gửi lại có thể được xử lý sau khi phân công đã hết hạn. Bài không quy định cơ chế bảo mật kỹ thuật cụ thể và không hướng dẫn vượt kiểm soát.

### 10.2. Ba sổ có mục đích khác nhau

- **Sổ diễn biến nghiệp vụ:** dòng nào đã được ai nhận, dựa trên gói nào, chủ trước/sau và việc còn mở.
- **Nguồn gốc phiên bản:** bản sửa hiện hành được tạo từ dữ kiện nào, ai cung cấp, ai duyệt và bản nào bị thay thế.
- **Nhật ký truy cập/hành động:** ai đã xem, gửi, xuất, bị từ chối hoặc áp dụng hành động; kết quả và phạm vi dữ liệu.

Một nhật ký “người dùng đã bấm nhận” không chứng minh hệ thống đã đổi chủ thành công. Cần lưu cả đề nghị lẫn kết quả áp dụng. Ngược lại, một ACK nghiệp vụ không thay nhật ký kiểm soát việc xuất dữ liệu.

Khi nguồn phát hành `KQ-01/v2` thay v1, chỉ ghi nhận quan hệ và trạng thái được phép từ nguồn; không diễn giải nội dung. Nếu phản hồi bàn giao tham chiếu v1, phải xác định việc theo dõi v2 có thuộc phạm vi cần nhận lại không. Không thay đường dẫn để mọi người từng xem v1 mặc nhiên được đọc v2.

## 11. Đối soát tài chính không đi theo số chặng bàn giao

Tại 08:14 của ca chính chỉ có kết luận về dữ liệu. Để học ranh giới với viện phí, xét **ảnh chụp tài chính độc lập lúc 10:00 cùng ngày D**. Các căn cứ tính phí, phân bổ và quyết định hoàn dưới đây được cho sẵn bởi nguồn có thẩm quyền; chúng không được tạo từ bốn ACK ở mục 8.

Giả định mô phỏng:

- Chỉ có hai dịch vụ trừu tượng với nghĩa vụ cuối đã được xác nhận: D1 giá 400.000 đồng, D2 giá 300.000 đồng.
- D1: người bệnh chịu 160.000, bảo hiểm giả lập chịu 240.000. D2: người bệnh 120.000, bảo hiểm 180.000.
- Người bệnh đã nộp 400.000 đồng; bảo hiểm đã trả 100.000 đồng và khoản này đã được phân bổ cho nghĩa vụ của đúng ca.
- Người có quyền đã duyệt hoàn phần dư 120.000 cho đúng người có quyền nhận. Lúc 10:00 chưa có giao dịch hoàn thành công.
- Không có thuế, giảm giá, khoản ngoài phạm vi, nợ chuyển kỳ hoặc ứng trước dành cho dịch vụ khác trong ảnh chụp này.

| Bên | Nghĩa vụ hiện hành | Đã thu | Đã hoàn tại 10:00 | Phải thu | Phải hoàn đã duyệt |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 280.000 | 400.000 | 0 | 0 | 120.000 |
| Bảo hiểm giả lập | 420.000 | 100.000 | 0 | 320.000 | 0 |
| **Tổng** | **700.000** | **500.000** | **0** | **320.000** | **120.000** |

Đối chiếu trước khi có xác nhận hoàn:

```text
Nghĩa vụ cuối = 400.000 + 300.000 = 700.000 đồng
Phân bổ trách nhiệm = 280.000 người bệnh + 420.000 bảo hiểm = 700.000 đồng
Tiền đang giữ = 400.000 + 100.000 = 500.000 đồng
700.000 = 500.000 + 320.000 - 120.000
```

Giả sử nguồn thanh toán xác nhận hoàn 120.000 thành công lúc 10:15, ảnh chụp kế tiếp mới được ghi:

```text
Tiền thuần = 500.000 - 120.000 = 380.000 đồng
Phải thu bảo hiểm vẫn 320.000 đồng
Phải hoàn còn 0 đồng
700.000 = 380.000 + 320.000
```

Bốn ACK có hiệu lực không tạo bốn dịch vụ. Hai phiên bản của DG-05 không tạo thêm 700.000. Tiền hoàn 120.000 không phải 320.000 phải thu bảo hiểm, và cũng không phải phí bàn giao do T hoặc R được nhận.

Nếu dịch vụ bị hủy theo quyết định riêng, tài chính phải có căn cứ điều chỉnh nghĩa vụ và chứng từ riêng; không dùng việc xóa một dòng hàng đợi để thay bút toán. Nếu cùng thông báo giao dịch hoàn được nhận lại, đối chiếu về giao dịch gốc thay vì ghi hoàn lần hai. Kết luận đối soát bàn giao có thể đã đóng lúc 08:14 trong khi nghĩa vụ hoàn còn mở ở 10:00 và công nợ bảo hiểm vẫn còn sau 10:15.

## 12. Báo cáo phải cho biết đã khớp điều gì và còn thiếu điều gì

Một báo cáo hữu ích cần có ít nhất hai góc nhìn:

1. **Theo từng dòng:** nguồn/đích, bản hiện hành, các ACK có hiệu lực, chủ hiện tại, ngoại lệ và mốc rà soát.
2. **Theo từng đợt đối soát:** phạm vi, mốc chốt dữ liệu, thời điểm trích xuất từng nguồn, phiên bản quy tắc, số dòng khớp/chưa khớp và người kết luận.

Báo cáo tổng hợp không thay bản ghi nguồn. Sửa một ô trong báo cáo không phải sửa thành công dữ liệu gốc. Sau khi người có quyền sửa ở nguồn, cần đọc lại phần bị ảnh hưởng và chạy lại kiểm tra theo một phiên bản đợt mới.

| Chỉ số | Định nghĩa nên nêu | Cách diễn giải sai cần tránh |
|---|---|---|
| Dòng đã nhận tại T | Số ID dòng khác nhau có ACK A → T hợp lệ theo bản được xét | Đếm số thông điệp nhận tại cổng T |
| Dòng đã nhận tại R | Số ID dòng khác nhau có ACK T → R hợp lệ | Đếm lần mở màn hình hoặc số ACK gửi lại |
| Dòng khớp toàn chuỗi | Đủ kết luận được yêu cầu cho đúng đường A/T/R và bản liên kết | Chỉ cần R có một mã giống nguồn |
| Dòng có ngoại lệ mở | Có vụ việc chưa đủ căn cứ đóng tại mốc chốt | Tự loại khỏi mẫu số để tăng tỷ lệ |
| Thời gian chờ phản hồi dữ liệu | Tính từ mốc bắt đầu/kết thúc đã định nghĩa, có chính sách lịch và trường hợp thiếu giờ | Gọi đó là thời gian vận chuyển hoặc thời hạn chuyên môn |
| Tổng tiền thực nhận | Tổng giao dịch thành công đúng phạm vi, đã đối soát và không trùng | Cộng nghĩa vụ đã duyệt hoặc số gói thành tiền |

Nếu lấy báo cáo lúc 10:00 thì chưa được biết giao dịch hoàn 10:15. Báo cáo 10:20 có thể bổ sung bằng chứng mới, nhưng không viết lại ảnh chụp 10:00 như thể tiền đã ra lúc đó. Cần lưu quan hệ chạy lại, lý do và khác biệt.

## 13. Tiêu chí nghiệm thu nghiệp vụ có thể kiểm chứng

Các tiêu chí sau áp dụng cho **hệ thống bản ghi giả lập**, không phải nghiệm thu quy trình vật lý.

| Mã | Dữ kiện/kích thích trong ca | Kết quả cần quan sát |
|---|---|---|
| AC-01 | H-AT-05/v1 chỉ có biên nhận kỹ thuật | L1 và L2 chưa đổi chủ dữ liệu; thấy rõ đang chờ ai |
| AC-02 | T-01 nhận L1/v1, chưa nhận L2/v1 | L1 chủ T, L2 chủ A; gói có kết luận một phần, không nhân đôi dòng |
| AC-03 | A đính chính L2/v2 theo căn cứ được duyệt | L2/v1 còn tra được; L1/v1 và ACK hợp lệ của L1 không bị xóa |
| AC-04 | ACK L2/v1 tới sau xác nhận L2/v2 | Lưu lịch sử ACK cũ, không áp lên bản mới và không tăng số nhận |
| AC-05 | R-01 chỉ có quyền xem nhưng gửi nhận L2 | Từ chối đổi chủ, ghi kết quả quyền và EX-03; L2 vẫn chủ T |
| AC-06 | R-02 nhận đúng hai dòng theo phạm vi | Chỉ các dòng có ACK hợp lệ chuyển sang R; DP-05 còn theo dõi tới khi đối soát |
| AC-07 | Cùng EVT-TR-L2-01 được truyền lại | Tác động nghiệp vụ vẫn một lần; không phát sinh bản ghi mã, yêu cầu hay phí mới |
| AC-08 | Hai bản cùng ID sự kiện nhưng khác nội dung | Có hồ sơ xung đột và người xử lý, không chọn âm thầm bản sau |
| AC-09 | DP-05 đóng đợt lúc 08:14 | Báo đúng hai dòng/bốn ACK có hiệu lực; không nói đã hoàn thành chuyên môn hoặc thu đủ tiền |
| AC-10 | Ảnh chụp tiền 10:00 chưa có chứng từ hoàn | Giữ 500.000 đang giữ, phải thu 320.000, phải hoàn 120.000; không ghi đã chi |
| AC-11 | Hoàn 10:15 thành công rồi nhận lặp thông báo | Tiền thuần 380.000, phải thu 320.000; chỉ một lần hoàn 120.000 |
| AC-12 | Người dùng xem ngoài phạm vi được cấp | Không trả dữ liệu ngoài quyền; có dấu vết phù hợp mà không phát lộ thêm nội dung |

Nên kiểm cả dữ liệu đúng lẫn việc **không được xảy ra**: không đổi chủ từ biên nhận, không tự gộp hồ sơ, không làm mất bản cũ, không sinh kết quả hoặc tiền từ số chặng.

## 14. Những quyết định cần chốt trước khi bàn giao đặc tả

BA cần hỏi đúng chủ sở hữu quy trình, không tự bổ sung một giả định thành chính sách áp dụng:

- Đơn vị nhỏ nhất được nhận riêng là dòng, nhóm dòng hay toàn bộ gói? Có cho nhận một phần không?
- Trách nhiệm được chuyển ở đây cụ thể là trách nhiệm dữ liệu nào? Ai giữ việc theo dõi xuyên suốt?
- Một ACK phải chỉ rõ những phiên bản nào? Thay đổi nào cần nhận lại và thay đổi nào chỉ thông báo?
- Quyền xem, gửi, nhận, duyệt đính chính và xuất dữ liệu khác nhau ra sao? Kiểm tra tại mốc nào?
- Nếu có hai nguồn xác nhận mâu thuẫn, ai được kết luận và cần giữ những bằng chứng gì?
- Những dữ liệu tối thiểu nào được gửi tới từng vai trò, kể cả siêu dữ liệu và bản xuất?
- Mốc chốt và thời điểm trích xuất của báo cáo có tách biệt không? Dữ kiện tới muộn được phản ánh bằng phiên bản đợt nào?
- Điều kiện đóng ngoại lệ là đã sửa nguồn, đã nhận lại hay đã được người có quyền chấp nhận khác biệt?
- Ai sở hữu việc tài chính, và điều kiện đóng việc dữ liệu có độc lập với công nợ/hoàn tiền không?

Câu trả lời phải thể hiện thành dữ liệu, trạng thái, quyền và tiêu chí quan sát được. Những việc chưa được quyết định cần có chủ và trạng thái chờ làm rõ, không được che bằng một ghi chú chung “theo quy trình”.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách làm rõ trong yêu cầu |
|---|---|---|
| Một cột “đã nhận” cho cả gói | Một dòng được nhận che mất dòng còn chờ | Xác nhận từng dòng, tổng hợp có mẫu số và ngoại lệ |
| Dùng mã lần gửi làm mã đối tượng | Truyền lại biến thành bản ghi mã mới | Giữ riêng ID nghiệp vụ, ID bản ghi và ID lần gửi |
| Gán chủ mới khi cổng trả OK | Không còn ai theo dõi trong lúc chưa có chấp nhận | Chỉ đổi chủ theo phản hồi nghiệp vụ hợp lệ |
| Nhìn thấy nút thì mặc định được quyền | Người chỉ xem cũng có thể làm thay đổi trách nhiệm | Ma trận hành động/phạm vi/thời gian và kiểm tra tại điểm áp dụng |
| Bản mới ghi đè bản cũ | Không giải thích được người nhận từng xác nhận điều gì | Lưu phiên bản và quan hệ thay thế, không sửa lại lịch sử |
| Phản hồi cuối cùng thắng mọi trường hợp | ACK cũ tới muộn có thể phá kết luận mới | Xét phạm vi, phiên bản, nguồn và thứ tự nghiệp vụ |
| Đóng cả chuỗi khi R có mã | Bỏ qua chặng thiếu căn cứ hoặc mã cùng tên khác nguồn | Đối soát hai chiều và khóa định danh rõ ràng |
| Lấy bàn giao dữ liệu làm bằng chứng chuyên môn | Tạo kết luận vượt thẩm quyền | Ghi rõ giới hạn, chỉ hiển thị đầu vào có nguồn riêng |
| Cộng phí theo số gói hoặc số ACK | Thu trùng khi có gửi lại/phiên bản | Đối soát dịch vụ, nghĩa vụ và giao dịch riêng |
| Xóa ngoại lệ đã xử lý | Mất lý do vì sao bản cũ không được áp dụng | Kết luận có bằng chứng, giữ trạng thái đóng và lịch sử |

## Bài thực hành

Bốn bài dưới đây độc lập với ca DG-05 và độc lập với nhau. Không liên hệ đơn vị thật, không tạo thẻ dùng cho vận hành thật và không thao tác với vật liệu sinh học.

### Bài 1: Biên nhận không phải nhận trách nhiệm

Gói `GX-01/v1` có ba dòng X1, X2, X3 cùng thuộc hàng đợi A. T trả biên nhận kỹ thuật cho cả gói. Sau đó T-EX nhận hợp lệ X1 và X3; X2 còn thiếu phiên bản yêu cầu nguồn. Chưa có chặng T → R. Chủ theo dõi nội bộ là DP-X, mục tiêu rà soát hành chính cho X2 là 11:00 ngày mô phỏng D.

Hãy lập bảng chủ dữ liệu của ba dòng, số dòng đã nhận tại T, điều chưa đủ để đóng toàn chuỗi và nội dung cần hiển thị cho DP-X. Nêu ít nhất hai kết luận không được đưa ra chỉ từ biên nhận kỹ thuật.

### Bài 2: Phản hồi cũ và cùng ID khác nội dung

Dòng Y1/v2 hiện hành đã được T nhận hợp lệ. Sau đó có hai dữ kiện:

- ACK-Y-old tham chiếu Y1/v1 tới muộn.
- Hai thông điệp cùng ID sự kiện ACK-Y-02 nhưng một bản nói “chấp nhận Y1/v2”, bản kia nói “từ chối Y1/v2”; chưa có kết luận xác minh nguồn. Chỉ bản chấp nhận đã được áp dụng trước khi phát hiện mâu thuẫn.

Đề xuất cách lưu hai loại tình huống khác nhau, chủ theo dõi trong lúc chờ và bằng chứng phải có để xử lý. Không tự chọn bản tới sau, không tự xóa ACK đã áp dụng; nêu dữ kiện nào cần người có quyền quyết định trước khi thay đổi hiệu lực.

### Bài 3: Người xem không phải người được nhận

T gửi dòng Z1/v3 tới R. R-VIEW chỉ có quyền xem trạng thái, gửi một phản hồi chấp nhận. Nền tảng đã từ chối áp dụng phản hồi đó. Người nhận hợp lệ R-ACK chưa phản hồi; T vẫn đang có quyền và trách nhiệm dữ liệu đối với Z1. Quyền chia sẻ chỉ cho R xem mã, phiên bản và trạng thái liên kết, không có nội dung kết quả.

Viết một bảng xác định chủ hiện tại, chủ theo dõi, việc còn thiếu và dữ liệu mỗi vai trò cần xem. Đề xuất ba tiêu chí nghiệm thu cho quyền, đổi chủ và nhật ký. Không nâng quyền R-VIEW để làm cho hồ sơ “đã xong”.

### Bài 4: Chốt bàn giao khác chốt tiền

Hai dòng hành chính đã đối soát toàn chuỗi. Nguồn tài chính cho sẵn nghĩa vụ cuối 900.000 đồng, gồm người bệnh 300.000 và bảo hiểm giả lập 600.000. Người bệnh đã nộp 450.000, bảo hiểm đã trả 200.000, không có khoản nào khác. Khoản hoàn người bệnh 150.000 mới được duyệt, chưa có chứng từ chi. Sau đó giao dịch hoàn được nguồn thanh toán xác nhận thành công một lần và thông báo thành công được truyền lại.

Tính tiền đang giữ, phải thu và phải hoàn trước/sau giao dịch. Nêu vì sao không được gọi tổng 900.000 là tiền đã thu. Viết điều kiện giúp thông báo lặp không làm tăng số đã hoàn và nêu phạm vi nào có thể đã đóng trong khi tài chính vẫn còn phải thu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng chủ sau hai chấp nhận hợp lệ:

| Dòng | Chủ dữ liệu | Trạng thái tại T | Việc còn mở |
|---|---|---|---|
| X1 | T | Đã nhận đúng phạm vi | Chưa có chặng T → R, chưa đủ đóng toàn chuỗi |
| X2 | A | Chờ xác minh, chưa nhận | A bổ sung đúng phiên bản nguồn; DP-X theo dõi tới mốc 11:00 |
| X3 | T | Đã nhận đúng phạm vi | Chưa có chặng T → R, chưa đủ đóng toàn chuỗi |

T đã nhận **2/3 dòng**, không phải ba từ biên nhận kỹ thuật. DP-X cần thấy danh mục đủ ba dòng, chủ từng dòng, phần thiếu của X2, tham chiếu phản hồi và mốc rà soát. Biên nhận không chứng minh đổi chủ cả gói, không chứng minh R đã nhận và không chứng minh hoàn tất nguồn chuyên môn hay tiền. Không xóa X2 khỏi mẫu số chỉ vì nó chưa đủ dữ kiện.

**Bài 2.** Hai tình huống có cách xử lý khác nhau:

| Dữ kiện | Cách lưu và kết luận được phép | Việc cần xác minh trước khi đổi hiệu lực |
|---|---|---|
| ACK-Y-old tham chiếu Y1/v1 | Giữ trong lịch sử bản v1; không áp lên Y1/v2 hoặc tăng số dòng đã nhận | Kiểm nguồn, phạm vi và căn cứ phiên bản nếu có yêu cầu xem lại; không tự thay bản đang dùng |
| Hai nội dung của ACK-Y-02 | Giữ cả hai bản theo quyền, đánh dấu xung đột về nội dung; không coi chúng là hai sự kiện chấp nhận hợp lệ | Nguồn phản hồi, bằng chứng toàn vẹn, phiên bản đích, người xác nhận/quyền tại mốc xét, kết quả nào đã áp dụng và quyết định đính chính đúng thẩm quyền |

T là chủ đã được hệ thống ghi nhận trước khi phát hiện xung đột; mở trạng thái tranh chấp và giao chủ theo dõi theo phân công, không tự trả về A hoặc đổi sang bên khác. Không dùng hiệu lực đang tranh chấp để tự kết luận toàn chuỗi đã khớp. Nếu xác minh buộc đổi kết luận, người có quyền ghi quyết định và bản đính chính liên kết với lịch sử, sau đó đọc lại phần bị ảnh hưởng; không xóa phản hồi từng được áp dụng. Đề chưa cho mã người theo dõi thì bảng cần ghi vai trò cần giao và trạng thái chờ phân công, không tự bịa một xác nhận.

**Bài 3.** Z1/v3 vẫn thuộc **T**, vì hành động R-VIEW đã bị từ chối và R-ACK chưa chấp nhận. Đầu mối điều phối được phân công phải theo dõi phản hồi còn thiếu, không coi người gửi là người nhận hợp lệ. T cần xem bản đã gửi và tình trạng đổi chủ; R-VIEW chỉ xem mã, phiên bản và trạng thái liên kết đúng phạm vi; R-ACK được xét nhận đúng dòng theo quyền nhưng không tự có quyền đọc nội dung kết quả. Nhật ký quyền do vai trò quản trị được phép truy cập; không phơi toàn bộ log cho mọi người trong hàng đợi.

| Phạm vi | Chủ/đầu mối hiện tại | Việc còn thiếu | Dữ liệu được dùng |
|---|---|---|---|
| Dòng Z1/v3 | T vẫn giữ trách nhiệm dữ liệu | R-ACK chấp nhận đúng phạm vi hoặc phản hồi hợp lệ khác | Bản đã gửi, phiên bản, phản hồi và tình trạng quyền cần thiết |
| Theo dõi liên chặng | Đầu mối điều phối theo phân công; đề không cho mã cụ thể | Theo dõi phản hồi còn thiếu, giao xử lý và mốc rà soát theo chính sách giả lập | Mã dòng, chủ, trạng thái và ngoại lệ tối thiểu |
| R-VIEW | Chỉ người xem, không là chủ mới | Không được tự nâng quyền để nhận thay | Mã, phiên bản, trạng thái liên kết; không nội dung kết quả |
| R-ACK | Vai trò có quyền xét nhận, chưa chấp nhận | Kiểm đúng phiên bản/phạm vi rồi phản hồi | Chỉ dữ liệu được cấp cho hành động nhận, không mặc nhiên có toàn bộ kết quả |

Ba tiêu chí nghiệm thu:

- **Given** R-VIEW chỉ có quyền xem, **When** gửi chấp nhận Z1/v3, **Then** từ chối đổi chủ, giữ T và ghi người thao tác, phạm vi, thời điểm, kết quả.
- **Given** R-ACK được phép nhận đúng Z1/v3 và chưa có thay đổi nguồn, **When** chấp nhận hợp lệ, **Then** đổi chủ một lần sang R, lưu bản được xét cùng căn cứ và không sửa nguồn/kết quả.
- **Given** bản xuất chỉ cho phép mã/phiên bản/trạng thái, **When** R-VIEW xem hoặc xuất, **Then** không có nội dung kết quả; có dấu vết phù hợp theo quyền, không tự nâng quyền để đóng việc.

**Bài 4.** Bảo hiểm còn phải thu **600.000 − 200.000 = 400.000 đồng**; người bệnh đã nộp dư **450.000 − 300.000 = 150.000 đồng**.

| Mốc | Tiền đang giữ/thuần theo giao dịch đã xác nhận | Phải thu NB | Phải thu BH | Phải hoàn NB | Đã hoàn |
|---|---:|---:|---:|---:|---:|
| Đã duyệt, chưa có chứng từ chi | 650.000 | 0 | 400.000 | 150.000 | 0 |
| Hoàn thành công một lần | 500.000 | 0 | 400.000 | 0 | 150.000 |
| Nhận lại cùng thông báo thành công | 500.000 | 0 | 400.000 | 0 | 150.000 |

Trước chi: **900.000 = 650.000 + 400.000 − 150.000**. Sau chi: **900.000 = 500.000 + 400.000**. Nghĩa vụ 900.000 không phải tiền đã thu, vì BH mới trả 200.000 trong 600.000; khoản hoàn chỉ giảm dòng tiền, không giảm nghĩa vụ lần nữa.

Khóa đối chiếu phải nối thông báo về đúng giao dịch hoàn gốc, hồ sơ duyệt, khoản thu và người nhận được phép. Cùng xác nhận thành công không làm tăng số đã hoàn lần hai; nội dung khác phải mở xung đột thay vì chọn bản mới im lặng. Đối soát hai dòng dữ liệu có thể đã đóng, còn tài chính chưa tất toán do công nợ BH 400.000 có chủ theo dõi riêng. Không chuyển công nợ sang T hoặc R chỉ vì dữ liệu đã qua các hàng đợi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao T trả biên nhận kỹ thuật chưa đủ để A bỏ trách nhiệm dữ liệu?
2. Gói v2 giữ L1/v1 và đổi L2/v2. Có phải vô hiệu mọi ACK của gói v1 không?
3. Một dòng đi qua A → T và T → R tạo ra bao nhiêu dòng nghiệp vụ? Bộ đếm nào có thể tăng riêng?
4. Vì sao người xem được mã của dòng không mặc nhiên được nhận trách nhiệm hoặc đọc bản kết quả?
5. Nếu nguồn tạm gián đoạn nhưng đã có ACK hợp lệ được lưu, có phải xóa kết luận từng nhận không?
6. Đóng đối soát ở 08:14 có cho phép báo cáo 10:00 ghi khoản hoàn được xác nhận lúc 10:15 không?
7. Nếu nguồn đính chính liên kết sau khi R đã nhận, nên xử lý chủ trách nhiệm và lịch sử ra sao?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Biên nhận chỉ nói về lần truyền; chưa có người đúng quyền chấp nhận đúng dòng/phạm vi/phiên bản. Theo ca giả lập, A còn là chủ phần chưa nhận, DP-05 tiếp tục theo dõi; không để việc mất chủ vì cổng trả thành công.
2. Không. Cần xét ảnh hưởng theo thành phần. L1/v1 không đổi có thể giữ ACK hợp lệ cũ nếu phạm vi vẫn phù hợp; L2/v2 phải có xác nhận đúng bản mới. Lưu danh mục gói và quan hệ phiên bản để chứng minh cả hai.
3. Vẫn một dòng nghiệp vụ. Có thể có hai chấp nhận dòng/chặng hiệu lực và nhiều lần gửi, nhưng đó là các hạt đếm riêng. Không cộng số ACK thành số đối tượng, dịch vụ hay tiền.
4. Quyền xem, nhận, sửa, xuất và xem kết quả là những hành động/phạm vi khác nhau. Kiểm quyền tại lúc áp dụng; một mã hiện trên màn hình hoặc trường vai trò tự khai không tạo thêm thẩm quyền.
5. Không xóa bằng chứng lịch sử đã biết. Ghi giới hạn của lần kiểm tra hiện tại; nếu cần bản mới chưa có thì phần đó tiếp tục mở. Nguồn gián đoạn không có nghĩa “chưa từng nhận” hoặc “mặc định nhận mọi bản”.
6. Không. 10:00 mới có duyệt hoàn nên phải giữ tiền 500.000, phải hoàn 120.000 và phải thu 320.000. Xác nhận 10:15 chỉ vào ảnh chụp sau đó; không viết lại dữ kiện mà đợt cũ chưa biết.
7. Mở việc đính chính gắn bản cũ/mới, xác định phạm vi ảnh hưởng và vai trò có quyền; không tự đảo chủ hoặc xóa ACK cũ. Chủ hiện tại và chủ nguồn cùng đầu mối theo dõi xử lý theo quyết định; chỉ thay hiệu lực hoặc nhận lại khi đủ căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Toàn bộ bài chỉ dùng bản ghi và thẻ giấy phi sinh học, không có chỉ dẫn vật lý hoặc chuyên môn.
- [ ] Phân biệt ID nghiệp vụ, phiên bản dòng, phiên bản gói, lần gửi, biên nhận và sự kiện ACK.
- [ ] Khóa đối chiếu gồm nguồn cấp mã, loại đối tượng, ID và phiên bản cần xét.
- [ ] Từng dòng có chủ hiện tại, bên được đề nghị nhận, chủ theo dõi và phần còn thiếu.
- [ ] Biên nhận kỹ thuật hoặc mở màn hình không đổi chủ; nhận một phần vẫn giữ đủ mẫu số.
- [ ] Chấp nhận chỉ áp khi nguồn, quyền, phạm vi và phiên bản đúng tại mốc quy định.
- [ ] Có nhánh ACK cũ, cùng ID khác nội dung, nguồn gián đoạn và đính chính sau nhận.
- [ ] Giữ sổ trước/sau, căn cứ quyết định, kết quả áp dụng và lịch sử từ chối.
- [ ] Ca DG-05 chốt đúng hai dòng, hai bản ghi mã và bốn chấp nhận dòng/chặng hiệu lực.
- [ ] Đối soát tiền tách riêng 700.000 nghĩa vụ, 500.000 tiền giữ trước chi, 320.000 phải thu, 120.000 phải hoàn.
- [ ] Sau hoàn thành công 120.000 mới dùng 700.000 = 380.000 + 320.000; nhận lặp không hoàn lần hai.
- [ ] Biên bản có mốc chốt, nguồn trích xuất, người kết luận và giới hạn phạm vi; không nhận trước bằng chứng tương lai.

## Kết luận

Một chuỗi A → T → R được coi là rõ ràng khi từng dòng có nguồn, phạm vi, phiên bản, phản hồi hợp lệ và chủ trách nhiệm dữ liệu, chứ không phải khi mọi màn hình đều có chữ “đã nhận”. Gửi lặp, nhận một phần hoặc đính chính không được làm mất người theo dõi hay lịch sử. Kết luận bàn giao chỉ có giá trị trong đúng phạm vi đã kiểm chứng; dữ liệu chuyên môn, bản kết quả và tiền vẫn cần bằng chứng cùng chủ sở hữu riêng.

## Tài liệu tham khảo

Các trang dưới đây đã được mở đối chiếu. Chỉ dùng để tham khảo mô hình dữ liệu/công việc và dấu vết, không phải nguồn cho chính sách thực tế hoặc hướng dẫn chuyên môn:

1. [HL7 FHIR R4 – Task](https://hl7.org/fhir/R4/task.html), phần Scope and Usage, Background and Context, Boundaries and Relationships: tham khảo cách theo dõi công việc, trạng thái và đầu vào/đầu ra. Không coi Task là bằng chứng tự thân cho mọi sự kiện nguồn; các nhãn A/T/R và cơ chế đổi chủ trong bài là thiết kế giả lập.
2. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html), phần Scope and Usage, Boundaries and Relationships: tham khảo truy nguyên hoạt động và người tham gia tạo/sửa một phiên bản dữ liệu. Việc tham chiếu có phiên bản giúp chỉ rõ bản được xét; không biến nguồn gốc dữ liệu thành sự cho phép sử dụng dữ liệu.
3. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html), phần Scope and Usage, Background and Context: tham khảo nhật ký hành động và kiểm soát truy cập. Nhiều hệ thống có thể cùng ghi dấu vết của một sự kiện; không lấy số dòng nhật ký làm số lần bàn giao nghiệp vụ.
