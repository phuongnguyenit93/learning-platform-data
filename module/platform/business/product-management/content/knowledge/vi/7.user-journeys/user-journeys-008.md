# Tìm các bước thủ công, chờ đợi và chuyển giao gây mất giá trị

> **Trọng tâm bài học:** Tìm điểm mất giá trị trong thao tác thủ công, khoảng chờ và chuyển giao bằng cách theo dõi một hành trình đến kết quả thực sự của người dùng. **Nguyên tắc cốt lõi:** Không coi mọi bước thủ công hoặc khoảng chờ là lãng phí; chỉ quyết định bỏ, đơn giản hóa hay tự động hóa sau khi kiểm chứng nguyên nhân và giữ được chất lượng đầu cuối.

## Mục tiêu học tập

- Phân biệt thao tác, chờ đợi và chuyển giao, đồng thời chỉ ra bước kiểm soát nào cần giữ lại.
- Lập bản đồ hành trình có chủ sở hữu, mốc tiếp nhận, vòng lặp làm lại và nguồn bằng chứng.
- Tính riêng thời gian đã trôi qua, công sức từng bên và tỷ lệ làm lại từ dữ kiện cho trước.
- Chuyển một phát hiện thành giả thuyết cải tiến kèm quy tắc chuyển giao và nhánh ngoại lệ.
- Thiết kế cách kiểm chứng bằng chỉ số chính, chỉ số đầu cuối và chỉ số bảo vệ chất lượng.

Một hành trình có thể trông rất đơn giản trên giao diện nhưng lại đứt đoạn ở phía sau: người dùng điền biểu mẫu, nhân viên tải tệp về, một bộ phận khác nhập lại dữ liệu rồi người dùng đợi thông báo. Nếu chỉ nhìn từng màn hình, đội sản phẩm dễ tối ưu nút bấm trong khi phần lớn thời gian lại nằm ở hàng đợi hoặc ở một lần bàn giao thiếu thông tin.

Trong quản lý sản phẩm, mục tiêu không phải là loại bỏ mọi thao tác thủ công. Mục tiêu là giúp người dùng đạt kết quả mong muốn với ít công sức, ít bất định và ít sai sót hơn, đồng thời giữ những bước kiểm soát thực sự cần thiết. Bài học này hướng dẫn cách tìm đúng điểm mất giá trị trong hành trình, kiểm chứng nguyên nhân và chuyển phát hiện thành quyết định cải tiến có thể đo lường.

## 1. Bắt đầu từ kết quả người dùng cần đạt

Trước khi đếm bước, hãy viết rõ ba điều:

- **Ai đang thực hiện hành trình?** Người dùng mới, người quay lại, quản trị viên hay người được mời có thể gặp các nút thắt khác nhau.
- **Họ muốn đạt kết quả gì?** Ví dụ: tạo được không gian làm việc và hoàn thành công việc đầu tiên, không chỉ gửi thành công biểu mẫu đăng ký.
- **Hành trình bắt đầu và kết thúc ở đâu?** Ví dụ: từ khi bắt đầu đăng ký đến khi công việc đầu tiên được lưu thành công.

Nếu lấy điểm kết thúc là “đã chuyển yêu cầu cho bộ phận vận hành”, đội sản phẩm có thể báo hoàn thành trong khi người dùng vẫn chưa dùng được sản phẩm. Điểm kết thúc phải gắn với kết quả của người dùng, không chỉ với việc một đội đã làm xong phần việc của mình.

Trong bài, ta dùng ví dụ giả định về một sản phẩm cộng tác cho nhóm nhỏ. Quản trị viên đăng ký, cung cấp thông tin cấu hình, đợi không gian làm việc sẵn sàng và tạo công việc đầu tiên. Mọi số liệu trong ví dụ đều là dữ liệu minh họa, không phải chuẩn ngành hay kết quả nghiên cứu thực tế.

## 2. Nhận diện ba dạng gián đoạn

### 2.1. Bước thủ công: cần con người làm điều gì, và vì sao?

Bước thủ công là bước cần người dùng hoặc nhân viên trực tiếp thực hiện, như nhập thông tin, kiểm tra tài liệu, sao chép dữ liệu hoặc xác nhận một trường hợp ngoại lệ. Nó không đồng nghĩa với lãng phí.

Một cuộc trao đổi để hiểu nhu cầu cấu hình đặc biệt có thể tạo giá trị. Ngược lại, chép lại địa chỉ đã có trong hồ sơ chỉ vì hai hệ thống không kết nối thường là dấu hiệu công sức không cần thiết.

Hãy hỏi:

1. Bước này tạo ra thông tin, quyết định hoặc kết quả mới nào?
2. Thông tin đó đã tồn tại ở nơi nào khác chưa?
3. Con người có cần phán đoán theo ngữ cảnh, hay chỉ làm theo quy tắc cố định?
4. Nếu bỏ bước này, điều gì sẽ hỏng? Ai chịu rủi ro?
5. Có thể bỏ nhu cầu thực hiện bước, thay vì chỉ tự động hóa cách làm hiện tại không?

Các dấu hiệu đáng điều tra gồm nhập lại cùng dữ liệu, tải xuống rồi tải lên cùng tệp, kiểm tra một điều mà hệ thống đã kiểm tra, tìm thông tin trong nhiều cuộc trò chuyện và làm lại vì đầu vào không rõ ràng.

### 2.2. Chờ đợi: thời gian trôi qua nhưng hành trình không tiến triển

Chờ đợi có nhiều nguyên nhân và chủ thể khác nhau:

| Loại khoảng chờ | Ví dụ | Câu hỏi cần làm rõ |
|---|---|---|
| Chờ nguồn lực xử lý | Yêu cầu nằm trong hàng đợi hỗ trợ | Công suất thiếu, phân tuyến chậm hay ưu tiên chưa hợp lý? |
| Chờ thông tin bổ sung | Nhân viên không thể tiếp tục vì thiếu trường dữ liệu | Thông tin thực sự cần thiết chưa được hỏi, hay yêu cầu không rõ? |
| Chờ hệ thống | Tác vụ đã nhận nhưng chưa được thực thi | Có phụ thuộc kỹ thuật, lịch chạy hoặc lỗi thử lại không? |
| Chờ phản hồi hoặc quyết định | Người dùng chưa trả lời yêu cầu xác nhận | Họ đã nhận, hiểu và có khả năng trả lời chưa? |
| Tạm dừng theo lựa chọn | Người dùng muốn hoàn tất vào ngày mai | Đây có thực sự là trở ngại cần loại bỏ không? |

Khoảng cách giữa hai sự kiện không tự chứng minh người dùng đang bị buộc phải chờ. Họ có thể bận việc khác hoặc chủ động dừng lại. Cần kết hợp nhật ký sự kiện với quan sát, phỏng vấn hoặc lý do trạng thái để phân biệt.

Một khoảng chờ ngắn nhưng không có tín hiệu tiến độ có thể khiến người dùng lo lắng và liên hệ hỗ trợ nhiều lần. Một khoảng xử lý dài hơn nhưng có thời hạn rõ ràng có thể ít gây bất định hơn. Vì vậy, cần đo cả thời lượng và trải nghiệm trong lúc chờ.

### 2.3. Chuyển giao: đổi người hoặc hệ thống chịu trách nhiệm

Chuyển giao xảy ra khi quyền xử lý, thông tin hoặc đầu ra của một bước được chuyển cho người hay hệ thống khác. Ví dụ: người dùng gửi hồ sơ cho hỗ trợ, hỗ trợ chuyển yêu cầu cho vận hành, vận hành trả kết quả qua hệ thống thông báo.

Không phải mọi lần đổi màn hình đều là chuyển giao. Điều cần kiểm tra là việc tiếp tục hành trình có phụ thuộc vào một bên nhận mới hay không.

Một chuyển giao đáng tin cậy cần trả lời được:

- **Ai nhận?** Có một chủ sở hữu rõ ràng hay chỉ gửi vào một nhóm chung?
- **Nhận cái gì?** Dữ liệu, ngữ cảnh, quyết định trước đó và tiêu chí hoàn tất có đủ không?
- **Khi nào được coi là đã nhận?** Việc gửi đi và việc bên nhận xác nhận tiếp nhận là hai mốc khác nhau.
- **Nếu không nhận hoặc từ chối thì sao?** Ai phát hiện, báo lại và xử lý tiếp?

Mất giá trị thường xuất hiện ở ranh giới: thông tin bị rơi, trách nhiệm mơ hồ, yêu cầu được trả qua lại hoặc người dùng phải tự nối các bộ phận. Vì thế, giảm số lần chuyển giao có thể hữu ích, nhưng không nên nhập mọi trách nhiệm vào một chỗ nếu làm mất kiểm soát độc lập cần thiết.

## 3. Lập bản đồ công việc thực tế, không chỉ quy trình được mô tả

### 3.1. Chọn đơn vị theo dõi và phạm vi nhất quán

Chọn một đơn vị cụ thể: một yêu cầu đăng ký, một đơn hàng hoặc một lần khôi phục tài khoản. Trong ví dụ, đơn vị là **một yêu cầu tạo không gian làm việc**. Dùng mã yêu cầu để nối các sự kiện, không cộng lẫn nhiều hành trình của cùng một người.

Ghi rõ:

- Mốc bắt đầu và mốc kết thúc, bao gồm điều kiện được xem là thành công.
- Nhánh thông thường và các ngoại lệ cần khảo sát riêng.
- Kênh sử dụng, phân khúc và bối cảnh có ảnh hưởng đến cách thực hiện.
- Cách tính thời gian: thời gian lịch hay giờ làm việc; múi giờ nào; có tính ngoài giờ không.

Không trộn hành trình tự phục vụ với hành trình doanh nghiệp cần duyệt đặc biệt rồi kết luận rằng toàn bộ sản phẩm đều chậm như nhau.

### 3.2. Đi theo một trường hợp từ đầu đến cuối

Kết hợp ba góc nhìn:

1. **Người dùng làm gì và trải nghiệm gì:** họ nhập, đợi, hỏi lại, bỏ dở hoặc chuyển sang cách khác ở đâu?
2. **Nhân viên và hệ thống làm gì:** kiểm tra, nhập lại, xếp hàng, gửi thông báo hoặc sửa lỗi ở đâu?
3. **Bằng chứng ghi nhận được:** dấu thời gian, trạng thái, tệp đầu ra, số lần liên hệ và nguyên nhân trả lại.

Quan sát cách công việc thực sự được làm. Một nhân viên có thể đang dùng bảng tính để bù cho chức năng còn thiếu; người dùng có thể nhờ đồng nghiệp thực hiện hộ. Những cách đi vòng này thường không xuất hiện trong tài liệu quy trình hay dữ liệu tương tác giao diện.

Khi phỏng vấn, ưu tiên câu hỏi về một lần thực hiện cụ thể:

> “Lần gần nhất anh/chị phải đợi ở bước này là khi nào? Lúc đó anh/chị thấy thông báo gì, làm gì tiếp theo và ai giúp giải quyết?”

Câu hỏi này hữu ích hơn việc chỉ hỏi “Anh/chị có muốn quy trình nhanh hơn không?”, vì hầu hết mọi người đều có thể trả lời có mà không cho biết điểm nghẽn thực tế.

### 3.3. Ghi theo làn trách nhiệm

Một bản đồ tối thiểu có thể dùng các làn: người dùng, hỗ trợ, vận hành và hệ thống. Mỗi bước nên có đầu vào, đầu ra, chủ sở hữu, thời gian thao tác, khoảng chờ và ngoại lệ.

Mẫu ghi nhận:

```text
Mã hành trình:
Mục tiêu và điều kiện thành công:
Bước / chủ sở hữu:
Đầu vào cần có / đầu ra tạo ra:
Bắt đầu thao tác / kết thúc thao tác:
Đã gửi chuyển giao / đã được tiếp nhận:
Lý do chờ hoặc trả lại:
Nguồn bằng chứng / mức độ chắc chắn:
Điều chưa biết cần xác minh:
```

Chỉ thu thập thông tin cần cho phân tích. Có thể dùng mã thay cho tên, ghi loại dữ liệu thiếu thay vì sao chép nội dung hồ sơ và giới hạn người được truy cập bản ghi. Không đưa dữ liệu cá nhân hoặc nội dung nhạy cảm vào sự kiện đo lường chỉ để tiện tra cứu.

### 3.4. Sơ đồ trực quan: theo dấu vòng lặp và điểm nhận việc

```mermaid
flowchart TD
    A["Người dùng nhập và gửi yêu cầu"] --> B["Hàng đợi hỗ trợ"]
    B --> C["Hỗ trợ tiếp nhận và kiểm tra"]
    C --> D{"Thông tin hợp lệ?"}
    D -->|Chưa| E["Trả đúng mục cần sửa trên cùng hồ sơ"]
    E --> F["Người dùng sửa và gửi lại"]
    F --> D
    D -->|Có| G["Yêu cầu hợp lệ chờ vận hành"]
    G --> H["Vận hành tiếp nhận và cấu hình"]
    H --> I["Không gian làm việc sẵn sàng"]
    I --> J["Hệ thống gửi thông báo"]
    J --> K["Người dùng hoàn tất công việc đầu tiên"]
```

Nhánh sửa quay lại điểm kiểm tra điều kiện D: gửi lại không đồng nghĩa với hợp lệ. D là điều kiện nghiệp vụ, không mặc định một lần đổi chủ xử lý mới; trong ca ở mục 4, dữ liệu sửa đã hợp lệ và vận hành có thể tiếp nhận trực tiếp. Khoảng từ G đến lúc H bắt đầu là chờ tiếp nhận, không phải thời gian cấu hình. Mốc J chỉ xác nhận gửi thông báo; K mới là kết quả đầu cuối. Dùng sơ đồ để cùng người thực hiện kiểm tra bước thừa, điểm chậm và vòng lặp, thay vì chỉ minh họa màn hình. Có thể tra cách rà soát bản đồ quy trình tại [ASQ — Flowchart](https://asq.org/quality-resources/flowchart).

## 4. Sản phẩm mẫu: nhìn xuyên qua một hành trình kéo dài ba giờ

Giả sử nhóm đã quan sát một yêu cầu từ 09:00 đến 12:00 trong cùng ngày và đối chiếu các mốc với hệ thống. Các khoảng dưới đây nối tiếp nhau, không chồng lấn. Đây chỉ là một trường hợp minh họa, chưa đại diện cho toàn bộ người dùng.

| Thời gian | Hoạt động hoặc trạng thái | Chủ thể chính | Phút | Phân loại |
|---|---|---|---:|---|
| 09:00–09:12 | Nhập thông tin và gửi yêu cầu | Người dùng | 12 | Thao tác |
| 09:12–09:50 | Đợi hỗ trợ tiếp nhận | Hàng đợi hỗ trợ | 38 | Chờ |
| 09:50–10:00 | Kiểm tra và phát hiện cần sửa thông tin cấu hình | Hỗ trợ | 10 | Thao tác |
| 10:00–10:08 | Đợi người dùng phản hồi yêu cầu sửa | Người dùng | 8 | Chờ phản hồi |
| 10:08–10:14 | Sửa và gửi lại thông tin | Người dùng | 6 | Thao tác làm lại |
| 10:14–11:20 | Yêu cầu hợp lệ đợi vận hành tiếp nhận | Hàng đợi vận hành | 66 | Chờ |
| 11:20–11:32 | Cấu hình không gian làm việc | Vận hành | 12 | Thao tác |
| 11:32–11:50 | Kết quả đã sẵn sàng nhưng tác vụ gửi thông báo còn trong hàng đợi | Hệ thống thông báo | 18 | Chờ hệ thống |
| 11:50–12:00 | Nhận thông báo và hoàn tất công việc đầu tiên | Người dùng | 10 | Thao tác |

Trong tình huống này, thông tin sửa được gửi vào cùng một yêu cầu có thể tiếp nhận trực tiếp bởi vận hành. Bốn lần chuyển giao chính là: người dùng → hỗ trợ; hỗ trợ → người dùng để sửa; người dùng → vận hành sau khi gửi lại; vận hành → người dùng qua hệ thống thông báo. Không đếm lại mỗi lần đổi trạng thái kỹ thuật như một chuyển giao con người mới.

### 4.1. Tính đúng trước khi diễn giải

```text
Thời gian toàn hành trình = 12:00 − 09:00 = 180 phút
Tổng thời gian thao tác = 12 + 10 + 6 + 12 + 10 = 50 phút
Tổng các khoảng chờ = 38 + 8 + 66 + 18 = 130 phút
Đối chiếu: 50 + 130 = 180 phút

Công sức thao tác của người dùng = 12 + 6 + 10 = 28 phút
Công sức thao tác của nhân viên = 10 + 12 = 22 phút
Tỷ trọng khoảng chờ trong ca này = 130 / 180 ≈ 72,2%
```

Các phép tính trên đúng vì các khoảng được quy ước không chồng lấn và đã ghi đủ trong ví dụ. Trong thực tế, hai nhân viên có thể cùng làm trong mười phút: thời gian đã trôi qua là mười phút, nhưng công sức là hai mươi người-phút. Không cộng công sức các bên để suy ra thời gian toàn hành trình nếu có xử lý song song.

Không gọi toàn bộ 50 phút thao tác là “thời gian tạo giá trị”. Trong đó có sáu phút làm lại. Cũng không gọi toàn bộ 130 phút chờ là thời gian có thể loại bỏ: tám phút chờ phản hồi có thể phụ thuộc lịch của người dùng; một phần hàng đợi có thể do công suất hoặc ràng buộc xử lý thực sự.

### 4.2. Tách quan sát khỏi giả thuyết

| Điều đã quan sát trong ca minh họa | Giả thuyết cần kiểm chứng | Bằng chứng còn cần |
|---|---|---|
| Người dùng sửa thông tin sau khi hỗ trợ kiểm tra | Hướng dẫn nhập chưa đủ rõ | Nội dung yêu cầu sửa; quan sát người dùng hiểu trường dữ liệu ra sao |
| Yêu cầu hợp lệ đợi vận hành 66 phút | Cách phân tuyến tạo thêm hàng đợi | Thời điểm phân tuyến, công suất, mức ưu tiên và các ca cùng thời điểm |
| Có 18 phút từ lúc cấu hình xong đến lúc thông báo được gửi | Cơ chế gửi thông báo đang trì hoãn việc bắt đầu sử dụng | Nhật ký tác vụ gửi, điều kiện chạy, trạng thái lỗi và kênh người dùng thực sự nhận |

Một ca đủ để chỉ ra câu hỏi điều tra, không đủ để khẳng định nguyên nhân phổ biến. Cần xem cả ca nhanh, ca chậm, ca phải làm lại và ca không hoàn tất. Nếu chỉ khảo sát người dùng đã thành công, nhóm dễ bỏ sót những gián đoạn khiến người khác rời đi.

### 4.3. Đầu ra hoàn chỉnh: phiếu cơ hội và quy tắc luồng đề xuất

Từ ca 09:00–12:00, nhóm lập **phiếu cơ hội PM-J08** dưới đây. Đây là đầu ra phục vụ quyết định thử nghiệm, không phải tuyên bố một giải pháp đã tạo ra lợi ích.

| Trường quyết định | Nội dung đã điền |
|---|---|
| Phân khúc và kết quả | Quản trị viên nhóm nhỏ dùng cấu hình tiêu chuẩn; từ bắt đầu đăng ký đến công việc đầu tiên được lưu thành công |
| Bằng chứng hiện có | Một ca: 180 phút lịch, 28 phút công sức người dùng, 22 phút công sức nhân viên; có một lần sửa và 66 phút chờ vận hành |
| Vấn đề cần xác minh | Hướng dẫn trường cấu hình có gây làm lại không; việc phân tuyến có khiến yêu cầu hợp lệ chờ không cần thiết không |
| Thay đổi đề xuất | Thử hướng dẫn có ví dụ tại trường cấu hình; dùng một mã yêu cầu xuyên suốt; giữ kiểm tra nghiệp vụ và xác nhận tiếp nhận của vận hành |
| Ngoài phạm vi | Không tự duyệt cấu hình đặc biệt; không bỏ kiểm tra; không hứa rút ngắn toàn bộ 130 phút chờ từ một ca quan sát |
| Chủ trách nhiệm | PM tổng hợp bằng chứng và quyết định phạm vi thử; hỗ trợ định nghĩa lỗi dữ liệu; vận hành định nghĩa điều kiện nhận; phân tích dữ liệu kiểm tra sự kiện |
| Kiểm chứng kế tiếp | Quan sát người dùng làm biểu mẫu cũ và mới; sau đó mới chốt thiết kế so sánh, quy mô, cửa sổ theo dõi và ngưỡng quyết định dựa trên dữ liệu nền |
| Chỉ số và quyết định hiện tại | Đo trả lại vì trường cấu hình, hoàn tất đầu cuối, công sức từng bên và lỗi cấu hình. Chỉ ưu tiên khảo sát/thử nguyên mẫu; chưa đủ bằng chứng để triển khai rộng |

**Bộ quy tắc chuyển giao cho luồng đề xuất:**

| Điều kiện | Hành động và chủ sở hữu | Đầu ra kiểm chứng được |
|---|---|---|
| Gửi cấu hình tiêu chuẩn đủ dữ liệu | Hỗ trợ kiểm tra trên cùng hồ sơ; ghi thời điểm bắt đầu và kết quả | Yêu cầu hợp lệ mới được đánh dấu sẵn sàng cho vận hành |
| Thiếu hoặc sai trường cấu hình | Hỗ trợ nêu trường, lý do và ví dụ đúng; người dùng chỉ sửa phần liên quan | Cùng mã yêu cầu, giữ dữ liệu đúng trước đó, ghi một lượt làm lại |
| Dữ liệu sửa vẫn không hợp lệ | Hỗ trợ tiếp tục xác minh, không coi gửi lại là tự động hợp lệ | Có phản hồi cụ thể và lịch sử sửa, chưa vào hàng đợi cấu hình |
| Yêu cầu hợp lệ đã gửi cho vận hành | Hỗ trợ giữ trách nhiệm theo dõi đến khi vận hành nhận; vận hành ghi mốc nhận và người phụ trách | Phân biệt được thời điểm sẵn sàng, gửi đi và bắt đầu xử lý |
| Có nhu cầu cấu hình đặc biệt | Hỗ trợ chuyển sang nhánh thẩm định có chủ nhận rõ, báo trạng thái cho người dùng | Không áp dụng tự động quy tắc của cấu hình tiêu chuẩn |
| Cấu hình xong nhưng gửi thông báo lỗi | Vận hành giữ trách nhiệm đến khi có bên tiếp nhận sự cố; hệ thống ghi lỗi và chuyển xử lý theo quy trình nội bộ | Không đánh dấu người dùng đã hoàn tất; vẫn theo dõi đến công việc đầu tiên |

**Tiêu chí chấp nhận để kiểm tra nguyên mẫu và quy trình:**

1. **Given** yêu cầu thiếu một trường cấu hình, **When** hỗ trợ yêu cầu bổ sung, **Then** người dùng thấy đúng trường cần sửa, lý do và dữ liệu đã nhập; không phải khai lại toàn bộ. Điều này giảm nhu cầu làm lại mà không bỏ kiểm tra.
2. **Given** yêu cầu hợp lệ được gửi cho vận hành nhưng chưa được nhận, **When** xem trạng thái, **Then** hồ sơ vẫn là chờ tiếp nhận và có bên chịu trách nhiệm theo dõi; không ghi là đang cấu hình. Điều này ngăn việc đóng yêu cầu sớm để làm đẹp số đo.
3. **Given** không gian làm việc sẵn sàng và thông báo đã gửi, **When** chưa có bằng chứng công việc đầu tiên được lưu, **Then** hành trình vẫn chưa được ghi nhận thành công. Điều này giữ điểm kết thúc theo kết quả người dùng.

**Ba lựa chọn thiết kế và lý do:** (1) một mã xuyên suốt giữ ngữ cảnh khi đổi người xử lý, giúp tránh nhập lại; (2) tách mốc sẵn sàng và tiếp nhận làm lộ hàng đợi thay vì gán hết thời gian cho cấu hình; (3) giữ bước kiểm tra và nhánh thẩm định bảo vệ chất lượng, vì dữ liệu hiện có chưa chứng minh có thể bỏ chúng.

**Ngoại lệ dữ liệu đo:** nếu thiếu mốc vận hành bắt đầu, đánh dấu thiếu dữ liệu và xác minh nguồn; không tự gọi toàn bộ khoảng từ yêu cầu hợp lệ đến cấu hình xong là thời gian chờ. Khi tổng kết, vẫn giữ yêu cầu này trong cohort đủ điều kiện, nhưng báo riêng số ca có đủ mốc để tính chờ. Phiếu chỉ chuyển sang quyết định triển khai khi đã có bằng chứng kiểm chứng, không dùng một ca ba giờ làm mức tiết kiệm cam kết.

## 5. Xác định mất giá trị nằm ở đâu

### 5.1. Đánh giá bước theo vai trò, không chỉ theo thời lượng

Có thể phân loại từng bước thành ba nhóm:

- **Trực tiếp giúp đạt kết quả:** người dùng tạo và lưu công việc đầu tiên.
- **Hỗ trợ hoặc kiểm soát cần thiết hiện tại:** kiểm tra cấu hình để tránh tạo sai môi trường; cần tìm hiểu cơ sở và rủi ro trước khi thay đổi.
- **Có dấu hiệu không cần thiết hoặc phát sinh do lỗi:** nhập lại thông tin đã có, sửa vì nhãn không rõ, chuyển yêu cầu lòng vòng.

Đây là cách khởi đầu cuộc thảo luận, không phải nhãn cố định. Một bước có thể cần thiết ở nhóm cấu hình đặc biệt nhưng không cần ở nhóm tiêu chuẩn. Quyết định loại bỏ phải dựa vào hoàn cảnh và bằng chứng.

### 5.2. Xem tác động trên nhiều chiều

| Chiều mất giá trị | Dấu hiệu | Cách kiểm chứng |
|---|---|---|
| Công sức | Nhập lại, tìm kiếm, giải thích lại vấn đề | Quan sát thao tác; số lần nhập lại; thời gian thao tác |
| Thời gian đến kết quả | Đợi duyệt, đợi chuyển tuyến, đợi thông báo | Dấu thời gian theo từng trạng thái và phân vị thời lượng |
| Chất lượng | Sai dữ liệu, làm lại, cấu hình không đúng nhu cầu | Lý do trả lại; lỗi sau khi hoàn tất; yêu cầu sửa tiếp |
| Sự rõ ràng và tin cậy | Không biết ai xử lý, không biết bao giờ xong | Phỏng vấn; liên hệ hỏi tiến độ; hiểu biết về trạng thái |
| Khả năng hoàn tất | Người dùng rời đi hoặc chọn cách khác | Tỷ lệ hoàn tất theo nhóm; lý do bỏ dở; kênh thay thế |

Không suy ra cảm xúc chỉ từ số lượt bấm. Một người bấm ít nhưng phải đợi không rõ thời hạn vẫn có thể gặp trải nghiệm tệ hơn người thực hiện thêm một bước có ích.

### 5.3. Tìm vòng lặp làm lại và nguyên nhân ở phía trước

Ví dụ chuỗi nguyên nhân có thể là:

```text
Tên trường khó hiểu
  → người dùng nhập sai loại thông tin
  → hỗ trợ trả yêu cầu về
  → người dùng giải thích lại qua tin nhắn
  → vận hành chờ hồ sơ đủ điều kiện
  → người dùng chậm bắt đầu sử dụng
```

Nếu chỉ tối ưu hàng đợi vận hành, nhóm chưa xử lý nguyên nhân nhập sai. Nếu chỉ tự động hóa việc gửi yêu cầu bổ sung, nhóm có thể làm vòng lặp diễn ra nhanh hơn nhưng không giảm được số lần làm lại.

Hãy kiểm chứng từng liên kết: dữ liệu trả lại có thực sự do tên trường, hay do yêu cầu kinh doanh thay đổi sau khi người dùng gửi? Cùng một biểu hiện có thể có nhiều nguyên nhân. Không quy lỗi cho nhân viên hoặc người dùng chỉ vì họ là người thực hiện bước cuối trước khi có lỗi.

## 6. Chuyển phát hiện thành cơ hội cải tiến

### 6.1. Viết vấn đề trước, giải pháp sau

Thay vì viết “cần một chatbot hỗ trợ đăng ký”, hãy ghi:

> “Ở nhóm quản trị viên đăng ký cấu hình tiêu chuẩn, một số yêu cầu phải quay lại bước nhập thông tin. Người dùng phải tìm lại yêu cầu và giải thích thêm trước khi được kích hoạt. Chưa rõ nguyên nhân chính là hướng dẫn nhập hay tiêu chí kiểm tra không nhất quán.”

Một bản mô tả cơ hội nên có:

- Phân khúc và bước hành trình bị ảnh hưởng.
- Kết quả người dùng muốn đạt và trở ngại đang gặp.
- Bằng chứng, phạm vi dữ liệu và điều chưa biết.
- Tác động dự kiến cùng cách đo.
- Giả thuyết nguyên nhân, không trộn với sự thật đã xác minh.
- Ràng buộc cần giữ: độ chính xác, quyền truy cập, an toàn dữ liệu hoặc nhu cầu hỗ trợ đặc biệt.

### 6.2. Xem xét cải tiến theo một thứ tự hữu ích

1. **Loại bỏ:** bỏ trường không còn dùng hoặc lần xác nhận không tạo quyết định mới.
2. **Đơn giản hóa:** dùng ngôn ngữ rõ hơn, hỏi đúng lúc và giảm số lựa chọn khó hiểu.
3. **Giảm hoặc làm rõ chuyển giao:** dùng một hồ sơ xuyên suốt, có người nhận và tiêu chí tiếp nhận rõ ràng.
4. **Giảm phụ thuộc nối tiếp:** cho phép các bước độc lập được xử lý song song khi không gây rủi ro.
5. **Tự động hóa phần có quy tắc ổn định:** kiểm tra định dạng hoặc điền sẵn dữ liệu đã được phép sử dụng; vẫn có cách sửa và xử lý ngoại lệ.
6. **Cải thiện khả năng theo dõi:** thông báo đã nhận, trạng thái có nghĩa, thời hạn dự kiến có cơ sở và đường hỗ trợ khi quá hạn.

Đây không phải thứ tự bắt buộc cho mọi tình huống. Nó giúp tránh tự động hóa một quy trình vốn có thể bỏ bớt. Hiển thị tiến độ cũng không thay thế việc sửa nguyên nhân gây chậm; nó giải quyết bất định, không tự làm hàng đợi ngắn hơn.

### 6.3. Thiết kế lại chuyển giao như một cam kết rõ ràng

Ví dụ chuyển một yêu cầu hợp lệ sang vận hành:

```text
Đối tượng: một yêu cầu có mã duy nhất và lịch sử thay đổi
Điều kiện sẵn sàng: đủ trường bắt buộc; người gửi đã xác nhận dữ liệu
Bên nhận: hàng đợi vận hành có người chịu trách nhiệm theo ca
Xác nhận tiếp nhận: trạng thái và dấu thời gian được cập nhật trên cùng yêu cầu
Nếu thiếu dữ liệu: trả về kèm đúng mục cần bổ sung, không yêu cầu nhập lại toàn bộ
Nếu quá thời hạn nội bộ: cảnh báo người phụ trách; tránh để người dùng tự đi tìm
Kết quả bàn giao: không gian làm việc sẵn sàng hoặc lý do chưa thể hoàn tất
```

Trước khi công bố thời hạn cho người dùng, đội cần có dữ liệu và năng lực thực hiện. Một lời hứa nhanh nhưng thường xuyên bị trễ có thể làm giảm tin cậy hơn một thời hạn thực tế, rõ ràng.

## 7. Ưu tiên dựa trên mức ảnh hưởng và độ chắc chắn

Một bước dài nhất chưa chắc là cơ hội tốt nhất. Nó có thể hiếm gặp, thuộc nhánh đặc biệt hoặc bị ràng buộc bởi kiểm soát cần thiết. Ngược lại, hai phút nhập lại xảy ra ở hầu hết hành trình có thể tạo tổng công sức lớn.

Đánh giá mỗi cơ hội theo:

- **Tần suất:** có bao nhiêu hành trình thực sự gặp vấn đề trong một khoảng thời gian?
- **Mức ảnh hưởng:** thêm bao nhiêu công sức, chậm bao lâu, tăng lỗi hay cản trở hoàn tất thế nào?
- **Độ tin cậy:** kết luận dựa trên nhiều nguồn hay mới chỉ là một phản ánh?
- **Chi phí thay đổi:** xây dựng, vận hành, đào tạo và duy trì cần gì?
- **Rủi ro và phụ thuộc:** có làm mất kiểm soát, tăng sai sót hoặc gây khó cho nhóm khác không?

Ví dụ giả định khác: trong một tháng có 200 yêu cầu; 60 yêu cầu cần sửa cùng một loại thông tin. Mỗi lần sửa cần trung bình sáu phút thao tác của người dùng và bốn phút kiểm tra lại của nhân viên.

```text
Tỷ lệ yêu cầu cần sửa = 60 / 200 = 30%
Công sức người dùng cho việc sửa = 60 × 6 = 360 phút = 6 giờ/tháng
Công sức nhân viên kiểm tra lại = 60 × 4 = 240 phút = 4 giờ/tháng
```

Đây là ước lượng công sức trong mẫu giả định, không phải thời gian chờ và cũng chưa phải mức tiết kiệm chắc chắn. Nếu một giải pháp chỉ xử lý một nửa các ca này, không được ghi nhận toàn bộ sáu giờ của người dùng và bốn giờ của nhân viên là lợi ích. Không quy đổi công sức người dùng thành tiền lương nội bộ; không coi vài phút phân tán của nhân viên là ngân sách tiền mặt có thể thu hồi ngay.

Một cách ưu tiên phù hợp có thể là thử sửa hướng dẫn nhập trước, vì chi phí thấp và dễ kiểm chứng, rồi mới quyết định đầu tư kết nối hệ thống. Nhưng nếu phát hiện chuyển giao làm thất lạc yêu cầu hoặc dữ liệu, mức rủi ro có thể khiến việc sửa chuyển giao cần đi trước. Điểm số chỉ hỗ trợ trao đổi, không thay thế phán đoán sản phẩm.

## 8. Kiểm chứng cải tiến bằng kết quả đầu cuối

### 8.1. Chọn số đo chính và số đo bảo vệ

Số đo chính phải gắn với giả thuyết. Nếu sửa hướng dẫn nhằm giảm làm lại, tỷ lệ yêu cầu bị trả về vì đúng loại dữ liệu đó là chỉ số gần tác động nhất. Sau đó xem thay đổi có giúp người dùng hoàn thành hành trình tốt hơn không.

| Nhóm số đo | Định nghĩa cần thống nhất | Lưu ý diễn giải |
|---|---|---|
| Hoàn tất hành trình | Số yêu cầu đạt công việc đầu tiên trong cửa sổ theo dõi / số yêu cầu bắt đầu đủ điều kiện | Phải chờ đủ cửa sổ; không loại âm thầm ca chậm hoặc thất bại |
| Thời gian đến kết quả | Từ mốc bắt đầu đến công việc đầu tiên thành công | Theo dõi trung vị và phân vị cao, chẳng hạn p90; nói rõ nếu chỉ tính ca hoàn tất |
| Làm lại | Số yêu cầu cần sửa ít nhất một lần / số yêu cầu đủ điều kiện đã đi đến kiểm tra | Phân biệt số yêu cầu bị ảnh hưởng với tổng số lượt sửa |
| Chờ chuyển giao | Thời điểm bên nhận bắt đầu xử lý trừ thời điểm yêu cầu đủ điều kiện và được gửi | Ghi riêng bước phân tuyến nếu có, tránh để khoảng đó biến mất |
| Công sức | Phút thao tác của người dùng và của nhân viên | Đo riêng từng bên; không nhầm với thời gian lịch |
| Bảo vệ chất lượng | Lỗi cấu hình, yêu cầu hỗ trợ sau kích hoạt, khả năng sửa dữ liệu | Tốc độ tốt hơn không đủ nếu lỗi tăng hoặc người dùng mất quyền kiểm soát |

Khi nêu p90, cần hiểu đó là ngưỡng mà khoảng 90% số quan sát được tính nằm không vượt quá, không phải thời gian tối đa. Với mẫu nhỏ, phân vị có thể dao động mạnh. Báo cả số lượng quan sát và quy tắc tính.

Những yêu cầu chưa hoàn tất không có thời gian kết thúc. Không tự gán bằng không và không chỉ xóa chúng để biểu đồ đẹp hơn. Có thể báo riêng tỷ lệ chưa hoàn tất trong cửa sổ, tuổi của yêu cầu đang mở và thời gian của nhóm đã hoàn tất, kèm giới hạn diễn giải.

### 8.2. Ghi sự kiện đủ để tái dựng hành trình

Một bộ sự kiện tối thiểu cho ví dụ:

```text
request_started
request_submitted
review_started
clarification_requested
clarification_submitted
provisioning_ready_for_pickup
provisioning_started
workspace_ready
notification_sent
first_task_completed
```

Các sự kiện cần có mã yêu cầu, thời điểm, nhánh xử lý, phiên bản luồng và mã lý do khi phù hợp. Tên trên chỉ là minh họa; ý nghĩa nghiệp vụ phải được định nghĩa rõ. Ví dụ, `notification_sent` không chứng minh người dùng đã nhận hoặc đọc. Nếu muốn đo khoảng đó, cần bằng chứng phù hợp thay vì đổi nhãn “đã gửi” thành “đã nhận”.

Đồng hồ giữa các hệ thống phải có quy ước nhất quán; cần xử lý sự kiện gửi trùng hoặc đến muộn. Nếu thiếu mốc, đánh dấu thiếu dữ liệu thay vì suy ra một khoảng chờ chính xác từ thông tin không đầy đủ.

### 8.3. Thử nhỏ và giữ khả năng quay lại

Với giả thuyết “hướng dẫn nhập không rõ gây trả lại”, nhóm có thể:

1. Quan sát một số người dùng đại diện thực hiện biểu mẫu hiện tại để hiểu lỗi.
2. Thử bản hướng dẫn mới và kiểm tra họ hiểu yêu cầu dữ liệu như thế nào.
3. Triển khai có kiểm soát ở một nhóm phù hợp, giữ đường hỗ trợ và khả năng quay về luồng cũ.
4. So sánh tỷ lệ phải sửa đúng loại thông tin, tỷ lệ hoàn tất và lỗi sau kích hoạt.
5. Kiểm tra liệu công sức có bị chuyển sang nhân viên hoặc phát sinh ở bước khác không.

Nếu có đủ lưu lượng và thiết kế phù hợp, phân nhóm ngẫu nhiên có thể giúp phân biệt tác động của thay đổi với khác biệt giữa các nhóm. Nếu chỉ so trước và sau, cần xem mùa vụ, thay đổi công suất, loại khách hàng và chính sách. Một biểu đồ tốt lên sau ngày ra mắt chưa tự chứng minh quan hệ nhân quả.

Đặt trước điều kiện dừng hoặc điều chỉnh, như lỗi cấu hình tăng vượt ngưỡng đội đã thống nhất. Ngưỡng phải phù hợp sản phẩm và mức rủi ro, không lấy một con số tùy ý làm chuẩn chung.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ vẽ màn hình mà bỏ công việc hậu trường | Không thấy nhập lại và hàng đợi nội bộ | Bổ sung làn hỗ trợ, vận hành và hệ thống |
| Gộp mọi khoảng trống thành lãng phí | Nhầm lựa chọn của người dùng với lỗi sản phẩm | Ghi lý do chờ và xác minh qua nhiều nguồn |
| Tối ưu chỉ tiêu từng đội | Một đội đóng yêu cầu sớm nhưng người dùng vẫn chưa xong | Đo đến kết quả đầu cuối và giữ mã hành trình xuyên suốt |
| Tự động hóa trước khi đơn giản hóa | Lỗi và vòng lặp xảy ra nhanh hơn | Kiểm tra nhu cầu tồn tại của từng bước |
| Loại bỏ kiểm tra chỉ để giảm thời gian | Tăng sai sót hoặc rủi ro | Xác định mục đích kiểm soát và đo chất lượng sau thay đổi |
| Xem một ca chậm là toàn bộ vấn đề | Đầu tư vào ngoại lệ, bỏ qua vấn đề phổ biến | So sánh theo phân khúc, tần suất và phân bố thời gian |
| Chỉ xem trung bình ở ca hoàn tất | Che giấu đuôi chậm và những người bỏ dở | Báo phân vị, số mẫu và ca chưa hoàn tất |
| Giảm việc của nhân viên bằng cách đẩy sang người dùng | Chi phí nội bộ giảm nhưng trải nghiệm tệ hơn | Đo công sức riêng từng bên và tỷ lệ hoàn tất |

## Bài thực hành

Bốn bài dưới đây dùng dữ kiện giả định độc lập; không cộng số liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Tách thời gian lịch và công sức

Một yêu cầu có các khoảng nối tiếp, không chồng lấn trong cùng ngày: người dùng nhập từ 14:00–14:08; chờ hỗ trợ từ 14:08–14:20; hỗ trợ kiểm tra từ 14:20–14:25; vận hành cấu hình từ 14:25–14:35; người dùng thực hiện công việc đầu tiên từ 14:35–14:45. Thông báo đến ngay lúc 14:35; không có bước khác và không phải sửa dữ liệu.

**Đầu ra:** một bảng phân loại các khoảng; tổng thời gian lịch, thời gian thao tác, thời gian chờ, công sức riêng từng bên; một câu giải thích vì sao không gọi toàn bộ thời gian thao tác là giá trị đã được chứng minh.

### Bài 2. Xử lý thiếu mốc và sự kiện trùng

Yêu cầu R17 bắt đầu lúc 09:00. Có sự kiện `provisioning_ready_for_pickup` với `event_id=E7`, thời điểm phát sinh 09:40; hệ thống nhận lại đúng E7 lúc 09:40:02 nhưng thời điểm phát sinh vẫn là 09:40. Mốc `provisioning_started` bị thiếu; `workspace_ready` là 10:10. Đến lúc chốt dữ liệu 12:00 chưa có `first_task_completed`. Đồng hồ đã thống nhất múi giờ; nhật ký nguồn có thể được đối chiếu với vận hành.

**Đầu ra:** quy tắc xử lý E7; kết luận được và chưa được về khoảng 09:40–10:10; trạng thái cùng tuổi yêu cầu ở 12:00; hai việc cần xác minh trước khi công bố thời gian chờ. Không tự điền mốc còn thiếu.

### Bài 3. Có nên ưu tiên giảm nhập lại?

Dữ liệu giả định sau độc lập với các ví dụ trước. Trong một tuần, sản phẩm ghi nhận 100 yêu cầu đăng ký đủ điều kiện đã qua bước kiểm tra ban đầu. Có 25 yêu cầu phải sửa một trường thông tin; mỗi yêu cầu trong nhóm này sửa đúng một lần. Mỗi lần sửa mất năm phút thao tác của người dùng và ba phút kiểm tra lại của nhân viên. Số phút này là công sức, chưa bao gồm chờ phản hồi.

Nhóm đề xuất hai hướng:

- **Hướng A:** đổi hướng dẫn nhập và bổ sung ví dụ đúng ngay tại trường thường sai.
- **Hướng B:** bỏ toàn bộ bước kiểm tra để mọi yêu cầu được chuyển thẳng sang cấu hình.

Hãy trả lời:

1. Tỷ lệ yêu cầu cần sửa là bao nhiêu? Tổng công sức của từng bên là bao nhiêu?
2. Có thể kết luận hướng B tốt hơn vì giảm nhiều bước hơn không?
3. Nếu thử hướng A trên một nhóm có quy mô và đặc điểm tương đương, mục tiêu giả định giảm số yêu cầu cần sửa từ 25 xuống 10 tương ứng với mức giảm công sức nào?
4. Cần thu thập thêm gì để quyết định triển khai rộng?

**Đầu ra:** bốn câu trả lời có phép tính, phân biệt mục tiêu giả định và kết quả đo được, cùng đề xuất dữ liệu cần thu thập để quyết định.

### Bài 4. Thiết kế chuyển giao mà không đẩy việc sang người dùng

Trong một tuần, nhóm quan sát 40 yêu cầu kích hoạt đã có đủ cửa sổ theo dõi: 30 yêu cầu cấu hình tiêu chuẩn và 10 yêu cầu đặc biệt. Có 8/30 yêu cầu tiêu chuẩn phải nhập lại thông tin mà hỗ trợ đã có; cả 10 yêu cầu đặc biệt cần chuyên viên thẩm định. Việc gửi từ hỗ trợ sang vận hành hiện chỉ qua một nhóm trò chuyện, không có mốc tiếp nhận. Chưa biết thời gian chờ hoặc thời lượng nhập lại. Đội muốn giảm nhập lại và tránh thất lạc, nhưng không được bỏ thẩm định hoặc đưa nội dung hồ sơ nhạy cảm vào sự kiện đo lường.

**Đầu ra:** một phiếu cơ hội có phạm vi, bằng chứng và điều chưa biết; bảng ít nhất bốn quy tắc chuyển giao gồm nhánh đặc biệt và bên chưa nhận; ba tiêu chí Given–When–Then; một kế hoạch kiểm chứng có chỉ số chính, đầu cuối, bảo vệ, trách nhiệm và điều kiện dừng. Không ước lượng giờ tiết kiệm khi chưa có thời lượng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

| Khoảng | Phân loại | Phút | Bên thao tác |
|---|---|---:|---|
| 14:00–14:08 | Thao tác nhập | 8 | Người dùng |
| 14:08–14:20 | Chờ tiếp nhận | 12 | Chưa có bên thao tác |
| 14:20–14:25 | Thao tác kiểm tra | 5 | Hỗ trợ |
| 14:25–14:35 | Thao tác cấu hình | 10 | Vận hành |
| 14:35–14:45 | Thao tác công việc đầu tiên | 10 | Người dùng |

Thời gian lịch là 45 phút; thao tác là `8 + 5 + 10 + 10 = 33 phút`; chờ là 12 phút; đối chiếu `33 + 12 = 45`. Công sức người dùng là `8 + 10 = 18 phút`; nhân viên là `5 + 10 = 15 phút`. Các khoảng không chồng lấn nên tổng khớp thời gian lịch, nhưng bản thân việc có thao tác không chứng minh mọi thao tác đều cần thiết hoặc tạo giá trị; vẫn phải xét mục đích từng bước.

**Bài 2.** E7 chỉ tính một lần theo định danh sự kiện; giữ thời điểm phát sinh 09:40 và thông tin nhận lại để điều tra, không tạo thêm một chuyển giao. Khoảng 09:40–10:10 là 30 phút từ sẵn sàng đến cấu hình xong, gồm chờ và xử lý chưa tách được. Không thể công bố chính xác thời gian chờ tiếp nhận do thiếu `provisioning_started`. R17 chưa ghi nhận hoàn tất ở thời điểm chốt; tuổi yêu cầu là 180 phút kể từ 09:00, không phải thời gian hoàn tất và không chứng minh người dùng đã bỏ dở. Cần (1) đối chiếu nhật ký/người xử lý để tìm mốc bắt đầu hoặc xác nhận không có dữ liệu, và (2) kiểm tra ý nghĩa trạng thái, thứ tự sự kiện, lỗi ghi nhận mốc công việc đầu tiên. Các kiểm tra này giúp phân biệt chậm thực tế với thiếu đo lường.

**Bài 3.**

**Câu 1:** tỷ lệ cần sửa là `25 / 100 = 25%`. Công sức người dùng là `25 × 5 = 125 phút`; công sức nhân viên là `25 × 3 = 75 phút`. Tổng hai bên là 200 người-phút, nhưng nên giữ riêng hai chỉ tiêu vì chúng phản ánh hai loại tác động khác nhau. Không gọi 200 phút là thời gian giảm được trên một hành trình.

**Câu 2:** chưa thể kết luận. Cần biết bước kiểm tra ngăn lỗi nào, hậu quả của cấu hình sai và có thể thay bằng cách kiểm tra khác không. Ít bước hơn không tự đồng nghĩa với nhiều giá trị hơn.

**Câu 3:** nếu số yêu cầu bị ảnh hưởng thực sự giảm 15 và thời gian mỗi lần sửa không thay đổi, công sức người dùng giảm `15 × 5 = 75 phút`, nhân viên giảm `15 × 3 = 45 phút` trong nhóm 100 yêu cầu. Tổng giảm là 120 người-phút. Đây là tính toán theo mục tiêu giả định, chưa phải lợi ích đã được chứng minh. Không suy ra mức giảm thời gian chờ vì đề bài chưa cung cấp thời lượng chờ.

**Câu 4:** cần kiểm tra nguyên nhân sai trường dữ liệu, mức hiểu của người dùng với hướng dẫn mới, đặc điểm và cửa sổ theo dõi của các nhóm so sánh, thời gian toàn hành trình, tỷ lệ hoàn tất, lỗi cấu hình sau đó và công sức phát sinh ở nơi khác. Nên xác định trước điều kiện thành công và điều kiện dừng thử nghiệm.

**Bài 4.** Một phương án chấp nhận được:

- **Phiếu cơ hội:** phạm vi cải tiến nhập lại là nhóm tiêu chuẩn; bằng chứng là `8/30 ≈ 26,7%` yêu cầu tiêu chuẩn phải nhập lại. Chưa biết nguyên nhân chuyển thông tin thất bại, thời lượng và khả năng tái sử dụng dữ liệu đúng quyền. Giả thuyết: một hồ sơ xuyên suốt có xác nhận nhận việc giảm nhập lại/thất lạc. Nhóm đặc biệt vẫn theo dõi đầu cuối nhưng không bỏ thẩm định. Không dùng `8/40` để mô tả tỷ lệ riêng của phân khúc tiêu chuẩn.

| Quy tắc | Xử lý và trách nhiệm | Bằng chứng |
|---|---|---|
| Tiêu chuẩn, đủ dữ liệu và được phép dùng | Hỗ trợ chuyển hồ sơ có mã duy nhất, không yêu cầu người dùng khai lại | Mốc sẵn sàng/gửi, phiên bản luồng và bên nhận |
| Thiếu dữ liệu | Hỗ trợ yêu cầu đúng phần thiếu và giữ dữ liệu đã có | Mã lý do, lượt sửa và trạng thái chờ bổ sung |
| Vận hành chưa nhận | Hỗ trợ còn trách nhiệm theo dõi; khi quá hạn nội bộ đã thống nhất thì báo chủ ca | Không đóng yêu cầu chỉ vì đã gửi tin nhắn |
| Có cấu hình đặc biệt | Chuyển chuyên viên thẩm định với hồ sơ liên kết và người nhận xác định | Mốc nhận, kết quả thẩm định; chỉ cấu hình khi đủ điều kiện |

Ba tiêu chí kiểm tra: **Given** hồ sơ tiêu chuẩn đủ dữ liệu hợp lệ, **When** đổi bên xử lý, **Then** không bắt người dùng nhập lại thông tin đã được phép sử dụng; **Given** bên nhận chưa xác nhận, **When** bên gửi xem yêu cầu, **Then** còn trách nhiệm theo dõi và trạng thái chờ nhận; **Given** yêu cầu đặc biệt, **When** hoàn tất phần thông tin cơ bản, **Then** vẫn phải qua thẩm định trước cấu hình. Các tiêu chí này vừa giảm công sức thừa, vừa giữ kiểm soát.

PM và hỗ trợ xác minh các ca nhập lại trước; vận hành/chuyên viên thống nhất quy tắc nhận và quá hạn; phân tích dữ liệu kiểm tra mã yêu cầu và mốc đo. Sau đó thử có kiểm soát trên nhóm tiêu chuẩn phù hợp, theo dõi riêng nhánh đặc biệt. Chỉ số chính là tỷ lệ phải nhập lại dữ liệu đã có; chỉ số đầu cuối là hoàn tất trong cửa sổ đã chốt và thời gian đến công việc đầu tiên; chỉ số bảo vệ gồm lỗi cấu hình, công sức nhân viên và yêu cầu không có chủ nhận. Chốt trước quy mô, cửa sổ và ngưỡng dựa trên dữ liệu nền; không mặc định 40 ca đủ để kết luận tác động. Tạm dừng khi phát hiện chuyển dữ liệu sai quyền hoặc cấu hình sai do thay đổi, khôi phục quy trình có kiểm soát và điều tra. Nhật ký chỉ cần mã, mốc, nhánh và mã lý do, không chép nội dung hồ sơ. Không tính giờ tiết kiệm vì đầu vào chưa có thời lượng.

</details>

## Câu hỏi tự kiểm tra

1. Một bước do nhân viên thực hiện có nhất thiết là lãng phí không? Dùng tiêu chí nào để quyết định giữ hay bỏ?
2. Khác biệt giữa thời gian lịch và công sức là gì nếu hai nhân viên làm song song trong mười phút?
3. Vì sao khoảng trống giữa hai sự kiện không đủ để kết luận người dùng bị buộc phải chờ?
4. “Đã gửi cho bộ phận sau” khác “đã được tiếp nhận” ở đâu và vì sao phải ghi hai mốc?
5. Vì sao giảm số lần chuyển giao nhưng tăng lỗi cấu hình chưa phải thành công sản phẩm?
6. Khi bỏ các yêu cầu chưa hoàn tất khỏi báo cáo thời gian, nhóm có thể hiểu sai điều gì? Cần báo thêm gì?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. Không. Phán đoán cấu hình đặc biệt hoặc kiểm tra ngăn lỗi có thể cần con người. Xét thông tin/quyết định mới, rủi ro nếu bỏ và khả năng đạt cùng kết quả bằng cách đơn giản hơn; không chỉ xét ai thao tác.
2. Thời gian lịch là mười phút, công sức là hai mươi người-phút nếu mỗi người thao tác đủ mười phút. Công sức cộng theo người còn thời gian lịch theo khoảng trôi qua, nên không thể thay thế lẫn nhau khi xử lý song song.
3. Người dùng có thể chủ động nghỉ, làm việc khác hoặc sự kiện bị thiếu. Cần lý do trạng thái và bằng chứng quan sát/phỏng vấn để xác định nguyên nhân, tránh tối ưu một khoảng không phải trở ngại.
4. Gửi là hành động của bên trước; nhận là bằng chứng bên sau đã tiếp quản theo quy ước. Hai mốc giúp thấy hàng đợi và khoảng trách nhiệm còn bỏ trống; thiếu mốc nhận dễ khiến mọi bên đều nghĩ người khác đang xử lý.
5. Mục tiêu là kết quả đầu cuối đúng và đáng tin cậy, không phải chỉ ít bước. Lỗi cấu hình có thể tạo làm lại hoặc rủi ro lớn hơn lợi ích tốc độ, nên phải có chỉ số bảo vệ và điều kiện dừng.
6. Báo cáo có thể trông nhanh hơn vì chỉ còn người thành công, che khuất nhóm chậm hoặc bị kẹt. Báo số lượng và tỷ lệ chưa hoàn tất trong cửa sổ, tuổi yêu cầu đang mở, số mẫu có đủ mốc cùng phạm vi của thống kê thời gian; không gán thời gian bằng không.

</details>

## Checklist nghiệm thu

- [ ] Xác định phân khúc, đơn vị hành trình, mốc bắt đầu và kết quả cuối theo mục tiêu người dùng.
- [ ] Có cả công việc người dùng, nhân viên và hệ thống, không chỉ các màn hình giao diện.
- [ ] Mỗi chuyển giao có đầu vào hợp lệ, bên gửi/nhận và trách nhiệm khi chưa nhận hoặc quá hạn.
- [ ] Phân biệt mốc sẵn sàng, gửi đi, bắt đầu xử lý và kết thúc; chỉ rõ giờ lịch hay giờ làm việc.
- [ ] Tính riêng công sức mỗi bên, khoảng chờ và thời gian lịch; không cộng trùng các khoảng song song.
- [ ] Ghi rõ nguồn, quy mô, phân khúc và giới hạn bằng chứng; tách quan sát khỏi giả thuyết nguyên nhân.
- [ ] Có nhánh thiếu dữ liệu, gửi lại, cấu hình đặc biệt và thông báo lỗi mà không mất chủ trách nhiệm.
- [ ] Xử lý sự kiện trùng, thiếu hoặc đến muộn; không tự điền mốc để làm đẹp thời gian chờ.
- [ ] Giải pháp xét bỏ/đơn giản hóa trước tự động hóa và giữ kiểm soát có cơ sở.
- [ ] Kế hoạch thử có chỉ số chính, đầu cuối, bảo vệ, cửa sổ theo dõi, người phụ trách và điều kiện dừng.
- [ ] Báo cả yêu cầu chưa hoàn tất; phân biệt mục tiêu tiết kiệm với kết quả đã được đo.
- [ ] Chỉ thu dữ liệu cần thiết, dùng mã thay thông tin định danh và giới hạn quyền xem hồ sơ phân tích.

## 9. Đầu ra dùng cho quyết định sản phẩm

Sau khi khảo sát, một phát hiện có ích không dừng ở câu “quy trình có nhiều bước”. Đội cần một gói thông tin đủ để quyết định làm gì tiếp:

```text
Vấn đề: nhóm người dùng nào mất giá trị ở đâu?
Bằng chứng: trường hợp quan sát, quy mô dữ liệu, tần suất và giới hạn kết luận
Nguyên nhân giả định: điều gì đang tạo thao tác thừa, chờ hoặc trả qua lại?
Cơ hội: bỏ, đơn giản hóa, làm rõ chuyển giao hay tự động hóa phần nào?
Kiểm chứng kế tiếp: thử điều gì, trên nhóm nào, ai chịu trách nhiệm?
Đo lường: chỉ số chính, chỉ số đầu cuối và chỉ số bảo vệ chất lượng
Quyết định: thử nhỏ, ưu tiên vào lộ trình, điều tra thêm hoặc chưa làm
```

Việc kiểm tra một trường thông tin có thể trở thành thử nghiệm ngắn trước khi vào lộ trình. Một chuyển giao liên phòng ban có thể cần thay đổi cách vận hành cùng với chức năng sản phẩm. Khi ra mắt, cần theo dõi lại hành trình đủ lâu để thấy lỗi và vòng lặp mới, không chỉ báo số người dùng đã nhìn thấy giao diện mới.

Điểm cốt lõi: **đếm bước để đặt câu hỏi, đo mất giá trị để chọn việc, rồi kiểm chứng bằng kết quả người dùng thực sự đạt được**. Một cải tiến tốt có thể ít bước hơn, ít chờ hơn hoặc một chuyển giao rõ ràng hơn; nó không được chỉ làm công việc của một bên trông nhanh hơn trong khi chuyển gánh nặng sang bên khác.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Map and understand a user's whole problem](https://www.gov.uk/service-manual/design/map-a-users-whole-problem). Tra cách kết hợp hành trình phía người dùng với quy trình hậu trường, xác định điểm đứt gãy và đưa cơ hội vào công việc cải tiến.
2. [GOV.UK Service Manual — Working across organisational boundaries with service communities](https://www.gov.uk/service-manual/design/working-across-organisational-boundaries). Tra cách phối hợp giữa các nhóm cùng phục vụ một hành trình, thống nhất cách làm và duy trì danh sách việc chung để sửa vấn đề ở ranh giới trách nhiệm.
3. [ASQ — Flowchart](https://asq.org/quality-resources/flowchart). Tra cách vẽ và xác minh quy trình thực tế, rà soát bước lặp, làm lại, chậm trễ và chuyển giao quá mức.
