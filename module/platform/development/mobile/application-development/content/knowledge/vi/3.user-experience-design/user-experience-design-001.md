# Chuyển nhu cầu người dùng thành hành trình và luồng tác vụ

## 1. Từ “người dùng cần gì?” đến “ứng dụng phải dẫn họ đi như thế nào?”

Trong thiết kế trải nghiệm (*User Experience Design — UX*), người dùng không bắt đầu bằng danh sách màn hình, nút bấm hoặc công nghệ. Họ bắt đầu bằng một **mục tiêu cần đạt** trong một hoàn cảnh cụ thể. Công việc của nhóm sản phẩm là hiểu mục tiêu đó, xác định khó khăn trên đường đi, rồi thiết kế một hành trình và một luồng thao tác giúp người dùng hoàn thành công việc đáng tin cậy.

Ví dụ, nhân viên bảo trì nói: “Tôi cần nộp biên bản ngay tại công trình, dù trong tầng hầm không có mạng”. Câu này thể hiện **nhu cầu hoàn thành và bảo toàn công việc khi mất kết nối**. Một giải pháp có thể là lưu nháp cục bộ và đồng bộ lại; nhưng giao diện, cơ chế lưu, điều kiện đồng bộ, trạng thái phản hồi và cách xử lý lỗi vẫn cần được làm rõ trước khi lập trình.

Trong phát triển ứng dụng di động trên **Android và iOS**, chuyển nhu cầu thành hành trình phải xét thêm các điều kiện riêng: thời gian tương tác ngắn, màn hình nhỏ, thao tác một tay, cuộc gọi làm gián đoạn, quyền camera/vị trí, chuyển ứng dụng sang nền, bộ nhớ cục bộ, mạng không ổn định và giới hạn tác vụ nền. Các ràng buộc này ảnh hưởng trực tiếp đến điểm chạm và nhánh xử lý của luồng tác vụ. Dù dùng SDK gốc hay công nghệ đa nền tảng, nhóm vẫn phải bảo đảm người dùng đạt được cùng kết quả cốt lõi.

Sau bài học, người học có thể:

1. Phân biệt **nhu cầu**, **kết quả mong đợi**, **yêu cầu tính năng** và **giải pháp giao diện**.
2. Thu thập bằng chứng rồi mô tả tình huống sử dụng bằng *job story*, kịch bản và tiêu chí thành công.
3. Xây dựng **bản đồ hành trình người dùng**, từ điểm khởi phát đến kết quả sau tác vụ.
4. Chuyển hành trình thành **task flow** và **user flow** có điều kiện rẽ nhánh, lỗi, trạng thái ngoại tuyến và đường khôi phục.
5. Kiểm chứng luồng bằng nguyên mẫu, thử nghiệm tác vụ và bàn giao cho nhóm Android/iOS triển khai, kiểm thử.

## 2. Phân biệt các lớp thông tin trước khi vẽ sơ đồ

| Lớp thông tin | Câu hỏi chính | Ví dụ ứng dụng bảo trì |
|---|---|---|
| Nhu cầu người dùng | Người dùng cần đạt điều gì, vì sao? | Ghi lại kết quả kiểm tra tại hiện trường mà không sợ mất dữ liệu. |
| Bối cảnh và ràng buộc | Điều gì khiến nhu cầu khó thực hiện? | Mất sóng, phải đeo găng, thường chỉ có vài phút thao tác. |
| Kết quả thành công | Thế nào là công việc đã được hoàn tất theo cách người dùng hiểu? | Biên bản đã lưu, có bằng chứng ảnh và biết rõ đã gửi lên hệ thống hay chưa. |
| Yêu cầu chức năng | Sản phẩm cần hỗ trợ hành vi nào? | Nhập biểu mẫu, đính kèm ảnh, lưu ngoại tuyến, đồng bộ khi có mạng. |
| Giải pháp tương tác | Người dùng thao tác bằng cách nào? | Nút “Lưu trên thiết bị”, nhãn “Chờ đồng bộ”, màn hình danh sách công việc. |
| Tiêu chí nghiệm thu | Kiểm chứng giải pháp hoạt động bằng gì? | Đóng và mở lại ứng dụng sau khi lưu vẫn xem được đầy đủ biên bản và ảnh. |

**Đừng đồng nhất lời yêu cầu với giải pháp.** Khi một người nói “cần nút Gửi lớn hơn”, vấn đề gốc có thể là không nhìn thấy trạng thái gửi, khó bấm khi đeo găng, hoặc tưởng một biên bản đang chờ mạng là đã nộp thành công. Cần hỏi thêm “khi nào?”, “để làm gì?”, “điều gì đã xảy ra?” trước khi chọn cách bố trí nút.

Các hiện vật thiết kế thường bị nhầm lẫn:

- **Journey map (bản đồ hành trình):** nhìn ở mức rộng, gồm các giai đoạn **trước, trong và sau** khi người dùng sử dụng ứng dụng; có thể đi qua con người, thiết bị, email, hệ thống khác.
- **Task flow (luồng tác vụ):** mô tả chuỗi bước để hoàn thành **một tác vụ xác định**, thường bắt đầu từ đường đi thuận lợi (*happy path*).
- **User flow (luồng người dùng):** mô tả đường đi qua các bước/màn hình và **các quyết định hoặc tình huống thay thế**, chẳng hạn chưa đăng nhập, thiếu quyền, mạng lỗi.
- **Screen flow (luồng màn hình):** nối các màn hình cụ thể, điều hướng, nút bấm và trạng thái giao diện; có thể xây từ user flow sau khi đã rõ hành vi.
- **Wireframe/prototype:** thể hiện bố cục và tương tác để người dùng hoặc nhóm phát triển có thể kiểm tra phương án.

Journey map trả lời **“người dùng đang trải qua điều gì?”**, task flow trả lời **“tác vụ gồm những bước nào?”**, còn user flow trả lời **“ứng dụng xử lý các con đường khác nhau ra sao?”**. Không cần vẽ đầy đủ mọi loại cho mọi tính năng; chọn hiện vật phù hợp với rủi ro và phạm vi cần quyết định.

## 3. Thu thập và chuẩn hóa nhu cầu người dùng

### 3.1. Tìm bằng chứng trước khi viết yêu cầu

Một nhu cầu có thể xuất hiện từ phỏng vấn, quan sát thực địa, ghi âm/bản ghi hỗ trợ khách hàng được phép sử dụng, khảo sát, phân tích sử dụng, nghiên cứu khả năng tiếp cận hoặc kiểm thử ứng dụng hiện tại. Dùng nhiều nguồn để giảm rủi ro chỉ nghe một nhóm người dùng nhiều tiếng nói.

Khi quan sát hoặc phỏng vấn, ưu tiên câu hỏi về **hành vi đã xảy ra**:

- “Lần gần nhất anh/chị gửi báo cáo tại công trình là khi nào? Kể lại từ đầu đến cuối.”
- “Đoạn nào mất nhiều thời gian nhất? Khi kết nối bị ngắt thì anh/chị đã xử lý thế nào?”
- “Lúc nào anh/chị biết chắc bên quản lý đã nhận được báo cáo?”
- “Khi có cuộc gọi giữa lúc điền biểu mẫu, quay lại ứng dụng thì điều gì xảy ra?”
- “Anh/chị đang dùng thiết bị gì, có bật phóng to chữ hoặc công cụ đọc màn hình không?”

Tránh hỏi dẫn dắt như “anh/chị có thích tính năng tự động đồng bộ không?” rồi coi câu trả lời là bằng chứng người dùng thực sự cần chính cách triển khai đó. Quan sát hành vi, hậu quả của lỗi và cách người dùng tự xoay xở thường hữu ích hơn ý kiến về một thiết kế chưa tồn tại.

### 3.2. Ghi riêng sự thật, diễn giải và giả định

Ví dụ minh họa sau đây là tình huống **giả định**, không phải kết quả khảo sát thực tế:

| Ghi nhận | Phân loại | Điều cần làm tiếp |
|---|---|---|
| “Tôi đi xuống tầng hầm thường không tải được biểu mẫu.” | Phát biểu cần xác minh bằng quan sát/bối cảnh | Kiểm tra mức độ mất mạng, thời điểm cần dữ liệu. |
| “Ứng dụng nên lưu được bản nháp mà không có kết nối.” | Giả thuyết giải pháp | Khảo sát dữ liệu cần lưu, yêu cầu an toàn và quy trình đồng bộ. |
| “Nếu nút Gửi không đổi trạng thái, người dùng sẽ bấm nhiều lần.” | Giả thuyết hành vi | Đưa vào thử nghiệm nguyên mẫu và theo dõi thao tác lặp. |

Gắn ghi chú với **nguồn, ngày quan sát, nhóm người dùng và mức độ tin cậy** khi làm việc trên dự án thật. Ẩn danh dữ liệu nghiên cứu, hạn chế thu thập thông tin nhạy cảm và chỉ sử dụng dữ liệu theo sự cho phép của người tham gia.

### 3.3. Chuyển bằng chứng thành phát biểu nhu cầu

Có thể dùng hai mẫu bổ trợ:

**Mẫu tình huống và kết quả (job story):**

> Khi [hoàn cảnh xuất hiện], tôi muốn [hoàn thành công việc], để [đạt kết quả có ý nghĩa].

**Mẫu nhu cầu theo người dùng:**

> [Nhóm người dùng] cần [khả năng/kết quả] vì [lý do đã có bằng chứng].

Ví dụ:

> Khi kiểm tra thiết bị ở khu vực mất sóng, tôi muốn ghi kết quả và ảnh tại chỗ, để sau đó không phải làm lại và có bằng chứng bàn giao.

Từ phát biểu này, nhóm có thể tách thành ba nhu cầu: **ghi nhận thông tin**, **giữ thông tin an toàn qua gián đoạn**, **xác nhận đã chuyển giao thành công**. Chỉ sau đó mới quyết định dùng biểu mẫu nhiều bước, một màn hình hay cơ chế hàng đợi đồng bộ.

### 3.4. Xác định phạm vi bằng người dùng và bối cảnh

Trước khi thiết kế, viết ngắn gọn:

- **Vai trò chính:** ai trực tiếp làm tác vụ; ai kiểm tra hoặc nhận kết quả ở bước sau.
- **Tác nhân khởi phát:** thông báo giao việc, đường dẫn sâu (*deep link*), tác vụ định kỳ, yêu cầu khẩn cấp hoặc nút trong danh sách.
- **Điểm kết thúc:** người dùng rời màn hình, đã lưu trên máy, hay máy chủ đã xác nhận? Đây có thể là ba thời điểm khác nhau.
- **Điều kiện sử dụng:** Android/iOS hỗ trợ, thiết bị phổ biến, mạng, quyền, lưu trữ, ánh sáng, khả năng vận động/nhìn/nghe và kinh nghiệm sử dụng.
- **Phụ thuộc ngoài ứng dụng:** người quản lý, quy trình phê duyệt, API, hệ thống thông báo và chính sách bảo mật.

## 4. Lập bản đồ hành trình từ một nhu cầu cụ thể

### 4.1. Chọn ranh giới và góc nhìn

Một hành trình có **người dùng chính**, **tình huống khởi đầu** và **kết quả cần đạt**. Không nên bắt đầu bằng việc liệt kê mọi màn hình ứng dụng vì hành trình có thể bắt đầu từ lúc người dùng nhận phân công qua người quản lý và kết thúc khi người đó thấy báo cáo được tiếp nhận.

Ví dụ xuyên suốt: **nhân viên kỹ thuật thực hiện kiểm tra thiết bị, tạo biên bản kèm ảnh và bàn giao cho quản lý**. Các giai đoạn và cảm xúc trong bảng là **giả định thiết kế** cần xác minh trong nghiên cứu, không phải kết quả đo thực tế.

### 4.2. Mẫu journey map

| Giai đoạn | Mục tiêu/hành động của người dùng | Điểm chạm | Khó khăn/cảm xúc có thể gặp | Cơ hội thiết kế và câu hỏi xác minh |
|---|---|---|---|---|
| Nhận công việc | Biết thiết bị nào phải kiểm tra, ở đâu và trước khi nào | Lịch phân công, thông báo, danh sách việc | Thiếu bối cảnh hoặc phải tìm lại mã công việc | Hiển thị thông tin nhận diện và hạn xử lý; thử khả năng tìm việc. |
| Chuẩn bị tại địa điểm | Mở chi tiết và xem dữ liệu cần kiểm tra | Màn hình chi tiết, nội dung tải sẵn | Mất mạng hoặc tải lâu | Cho biết dữ liệu đã sẵn sàng ngoại tuyến chưa. |
| Ghi nhận | Điền kết quả, chụp ảnh hư hỏng | Biểu mẫu, camera, thư viện ảnh | Tay bận, thiếu ánh sáng, quyền camera bị từ chối | Giảm nhập lặp; có lựa chọn hợp lệ nếu không cấp quyền. |
| Lưu và rời hiện trường | Giữ bằng chứng, có thể tiếp tục việc khác | Nút lưu, thông báo trạng thái, danh sách nháp | Sợ mất dữ liệu khi tắt ứng dụng | Phân biệt “đã lưu trên máy” và “đã gửi lên hệ thống”. |
| Đồng bộ | Chuyển báo cáo lên máy chủ khi có mạng | Trạng thái đồng bộ, chi tiết báo cáo | Không rõ đang tải, gửi lỗi hay đã gửi; có thể gửi trùng | Hiển thị tiến trình/trạng thái, retry an toàn, nhận xác nhận máy chủ. |
| Theo dõi sau gửi | Biết báo cáo đã được nhận và xử lý tiếp ra sao | Biên nhận, lịch sử, trạng thái duyệt | Không biết có cần sửa hoặc nộp lại | Hiển thị mã biên nhận và hành động tiếp theo nếu có. |

Những câu hỏi cần đặt cho mỗi giai đoạn:

1. Người dùng **đang cố đạt gì**, trong hoàn cảnh nào?
2. Họ **làm gì** và **nghĩ/hiểu gì** ở thời điểm đó?
3. Họ gặp **trở ngại** gì, hậu quả là gì nếu ứng dụng không hỗ trợ?
4. Có **điểm chạm ngoài ứng dụng** nào ảnh hưởng đến kết quả?
5. Nhóm cần **bằng chứng bổ sung** nào trước khi quyết định thiết kế?

Khi có nghiên cứu thực tế, có thể thêm đường cảm xúc và mức công sức theo giai đoạn. Đừng tự tạo điểm số hài lòng hoặc phần trăm rơi rụng cho một hành trình mới chưa được đo.

### 4.3. Từ điểm đau đến cơ hội và yêu cầu

Ví dụ, giai đoạn “Lưu và rời hiện trường” có điểm đau là **không biết dữ liệu đã an toàn hay chưa**. Chuyển hóa theo chuỗi:

```text
Điểm đau: Người dùng lo mất biên bản khi đi khỏi vùng có mạng.
  ↓
Nhu cầu: Giữ được nội dung đã nhập dù ứng dụng bị gián đoạn.
  ↓
Kết quả mong đợi: Biên bản vẫn còn, có trạng thái lưu rõ ràng.
  ↓
Yêu cầu: Lưu bền vững cục bộ và hiển thị trạng thái đồng bộ.
  ↓
Thiết kế luồng: Nhập → kiểm tra → lưu nháp → xem trạng thái.
  ↓
Bằng chứng: Đóng tiến trình rồi mở lại, dữ liệu vẫn nguyên vẹn.
```

Như vậy, hành trình giúp nhóm xác định **chỗ cần giải quyết vấn đề**; luồng tác vụ giúp mô tả **hệ thống và người dùng phối hợp ra sao** để giải quyết vấn đề đó.

## 5. Thiết kế task flow: con đường tối thiểu để hoàn thành việc

**Task flow** thường bắt đầu từ một tác vụ hẹp, một điểm xuất phát và một điều kiện thành công. Với ví dụ báo cáo hiện trường, task flow thuận lợi có thể là:

1. Mở công việc được giao.
2. Xem thiết bị và yêu cầu kiểm tra.
3. Nhập kết quả quan sát và ảnh cần thiết.
4. Xem lại thông tin, sửa lỗi nếu có.
5. Chọn “Lưu báo cáo”.
6. Xem trạng thái “Đã lưu trên thiết bị” hoặc “Đã đồng bộ”, tùy kết nối và xác nhận máy chủ.
7. Trở lại danh sách công việc, vẫn tìm được báo cáo vừa tạo.

Điểm cuối của task flow này là **hoàn thành bước ghi nhận an toàn**; nếu nghiệp vụ yêu cầu **nộp thành công lên máy chủ**, cần mở rộng tiêu chí hoàn tất đến lúc có xác nhận từ dịch vụ. Cần thống nhất điểm cuối trước khi đo tỷ lệ hoàn thành tác vụ.

Task flow tốt hạn chế thao tác thừa, giảm ghi nhớ, dùng tên hành động theo ngôn ngữ người dùng và duy trì khả năng sửa sai. Tuy nhiên, đường đi thuận lợi chưa thể hiện các trường hợp gián đoạn; để giao cho kỹ sư phát triển di động, cần mở rộng thành user flow.

## 6. Thiết kế user flow: nhánh quyết định, lỗi và phục hồi

### 6.1. Những thành phần của một user flow

Một user flow rõ nghĩa cần có:

- **Điểm vào:** mở từ danh sách, thông báo hoặc deep link; nếu chưa xác thực thì dẫn về đâu.
- **Bước hành động:** người dùng nhập, chọn, lưu, sửa, quay lại.
- **Quyết định:** dữ liệu hợp lệ chưa, có mạng không, quyền được cấp không, máy chủ xác nhận chưa.
- **Trạng thái hệ thống:** đang lưu, đã lưu cục bộ, chờ đồng bộ, lỗi, đã đồng bộ.
- **Đường lui và khôi phục:** sửa thông tin mà không mất bản nháp, thử lại an toàn, rời ứng dụng rồi tiếp tục.
- **Điểm kết thúc:** kết quả hoàn tất, hoàn tất tạm thời, người dùng hủy, hoặc cần can thiệp tiếp.

### 6.2. Sơ đồ luồng ví dụ

```mermaid
flowchart TD
    A([Mở công việc được giao]) --> B{Đã xác thực?}
    B -- Chưa --> C[Đăng nhập hoặc xác thực lại]
    C --> D[Hiển thị chi tiết công việc]
    B -- Rồi --> D
    D --> E[Nhập kết quả kiểm tra]
    E --> F{Có cần ảnh?}
    F -- Có --> G{Cho phép camera?}
    G -- Có --> H[Chụp ảnh]
    G -- Không --> I[Chọn ảnh có sẵn hoặc xem hướng dẫn]
    H --> J[Kiểm tra biểu mẫu]
    I --> J
    F -- Không --> J
    J --> K{Dữ liệu hợp lệ?}
    K -- Không --> L[Chỉ rõ lỗi, giữ nội dung đã nhập]
    L --> E
    K -- Có --> M[Lưu bản nháp bền vững trên thiết bị]
    M --> N{Lưu thành công?}
    N -- Không --> O[Hiển thị lỗi lưu, cho sửa và thử lại]
    O --> E
    N -- Có --> P{Có kết nối khả dụng?}
    P -- Không --> Q[Hiển thị Chờ đồng bộ]
    P -- Có --> R[Gửi dữ liệu với mã yêu cầu ổn định]
    R --> S{Máy chủ xác nhận?}
    S -- Không --> T[Giữ bản nháp, cho thử lại an toàn]
    T --> Q
    S -- Có --> U([Hiển thị Đã đồng bộ và biên nhận])
    Q --> V([Kết thúc tạm thời: dữ liệu đã lưu cục bộ])
```

**Cách đọc sơ đồ:** từ nút hình thoi, đi theo nhãn trên mũi tên; các nhánh trả về bước sửa hoặc chuyển sang trạng thái chờ phải giữ được dữ liệu. “Đã lưu cục bộ” là kết quả có giá trị khi người dùng mất mạng, nhưng **không được gọi là “đã gửi thành công”** khi máy chủ chưa xác nhận.

Nếu nghiệp vụ yêu cầu ảnh bắt buộc nhưng không cho phép truy cập camera, ứng dụng có thể cung cấp đường chọn ảnh sẵn có hoặc hướng dẫn cấp quyền, tùy chính sách sản phẩm. Nếu không có lựa chọn thay thế hợp lệ, luồng phải chỉ rõ **không thể hoàn tất** và cách xử lý. Không được tự ý bỏ qua một yêu cầu nghiệp vụ bắt buộc chỉ để làm ngắn sơ đồ.

### 6.3. Ma trận tình huống dễ bị bỏ quên

| Tình huống | Hành vi mong đợi trong luồng | Điều cần kiểm tra |
|---|---|---|
| Người dùng chưa đăng nhập, mở deep link công việc | Xác thực rồi trở về đúng công việc nếu còn quyền truy cập | Không mở nhầm công việc; không lộ dữ liệu khi chưa xác thực. |
| Camera bị từ chối hoặc không hoạt động | Giải thích ngắn gọn; đưa lựa chọn hợp lệ hoặc chỉ rõ cách tiếp tục | Không yêu cầu quyền liên tục; xử lý cả khi quyền bị thu hồi trong Settings. |
| Bỏ trống trường bắt buộc | Chỉ lỗi cạnh trường, giữ dữ liệu đã điền và đưa focus phù hợp | Người dùng biết sửa ở đâu; trình đọc màn hình thông báo lỗi. |
| Nhấn Back, có cuộc gọi hoặc ứng dụng vào nền | Giữ hoặc hỏi cách xử lý phần chưa lưu, theo quy tắc đã thống nhất | Không mất dữ liệu, không mở hai lần cùng một giao dịch. |
| Mạng mất trong lúc tải ảnh | Giữ bản nháp, ghi trạng thái chờ/lỗi và cho gửi lại | Tải lại không tạo báo cáo trùng; ảnh và nội dung khớp. |
| Hệ điều hành kết thúc tiến trình | Sau khi khởi động lại, mở được phần đã xác nhận lưu | Không dựa vào callback thoát ứng dụng để lưu dữ liệu quan trọng. |
| Bộ nhớ thiết bị đầy hoặc cơ sở dữ liệu lỗi | Không xác nhận “Đã lưu” khi chưa lưu thành công; có cách xử lý phù hợp | Người dùng nhận được cảnh báo chính xác. |
| Máy chủ đã nhận nhưng phản hồi bị mất | Gửi lại an toàn và truy vấn/trả kết quả theo mã yêu cầu | Không sinh hai báo cáo; trạng thái cuối nhất quán. |
| Xung đột thay đổi từ thiết bị khác | Thông báo hoặc tự giải quyết theo quy tắc nghiệp vụ được duyệt | Không âm thầm ghi đè dữ liệu quan trọng. |

Ở mức luồng UX, chưa cần quyết định chi tiết thuật toán đồng bộ hoặc hệ quản trị cơ sở dữ liệu. Tuy vậy, nhóm phải **nêu rõ trạng thái và cam kết trải nghiệm** để kỹ sư thiết kế cơ chế tương ứng.

## 7. Đặc điểm di động làm thay đổi hành trình và luồng

### 7.1. Màn hình nhỏ, thao tác ngắn và khả năng tiếp cận

Tổ chức biểu mẫu thành nhóm thông tin có thứ tự tự nhiên; ưu tiên nội dung quan trọng, nhãn trường rõ ràng và bàn phím phù hợp kiểu dữ liệu. Giữ hành động chính dễ tìm, có phản hồi khi nhấn, tránh phụ thuộc hoàn toàn vào cử chỉ khó nhận biết. Thiết kế cho trường hợp phóng to chữ, chế độ tối, tương phản, điều hướng bằng bàn phím/hỗ trợ và trình đọc màn hình **TalkBack** (Android), **VoiceOver** (iOS).

Trong tài liệu luồng, đánh dấu chỗ cần **thông báo trạng thái bằng chữ hoặc hỗ trợ đọc màn hình**, không chỉ đổi màu. Đánh dấu điểm có thao tác không thể hoàn tác (xóa biên bản, gửi yêu cầu quan trọng) để thiết kế xác nhận hoặc hoàn tác phù hợp.

### 7.2. Điều hướng Android và iOS

Người dùng có kỳ vọng khác nhau về điều hướng quay lại, cử chỉ, thanh dưới, modal, chuyển màn hình và bàn phím theo nền tảng. Đối với Android, cần định nghĩa tác động của **Back** ở các trạng thái đang nhập, có dialog, đang chờ lưu và khi mở từ deep link. Đối với iOS, cần nêu đường **Back/Cancel/Done**, cách đóng sheet và hành vi quay về sau xác thực.

Không cần ép hai nền tảng có giao diện giống hệt nhau. Một luồng có thể giữ **cùng mục tiêu, dữ liệu và điều kiện thành công** nhưng dùng thành phần điều hướng đúng thói quen nền tảng. Với Flutter, React Native hoặc giải pháp đa nền tảng khác, vẫn phải kiểm thử hành vi Back, gesture, bàn phím, quyền và vùng an toàn trên từng hệ điều hành.

### 7.3. Quyền hệ điều hành là một nhánh tương tác

Quyền camera, vị trí hoặc thông báo chỉ nên được yêu cầu trong ngữ cảnh khi tính năng thật sự cần. Luồng phải chứa cả:

1. Giải thích ngắn lý do cần quyền và lợi ích cụ thể cho tác vụ.
2. Lời nhắc xin quyền theo cơ chế hệ điều hành.
3. Đường đi khi **được cấp**, **bị từ chối**, **bị giới hạn** hoặc **bị thu hồi** nếu nền tảng hỗ trợ trạng thái đó.
4. Khả năng tiếp tục với chức năng thay thế, nếu nghiệp vụ cho phép.

Không giả định hộp thoại hệ thống xuất hiện lại vô hạn hoặc ứng dụng có thể tự bật quyền thay người dùng. Trạng thái quyền có thể thay đổi khi người dùng rời ứng dụng vào Settings rồi quay lại.

### 7.4. Vòng đời, ngoại tuyến và tác vụ nền

Thiết kế ít nhất ba mốc dữ liệu: **chưa lưu**, **đã lưu trên thiết bị**, **máy chủ đã xác nhận**. Khi người dùng rời màn hình, ứng dụng vào nền hoặc bị hệ điều hành dừng, luồng cần chỉ rõ dữ liệu nào có thể khôi phục và khi nào được phép thông báo “Đã lưu”. Nếu cần gửi dữ liệu khi không mở ứng dụng, phải xét giới hạn lập lịch của Android và iOS; không nên hứa đồng bộ nền tức thời trong mọi hoàn cảnh.

WorkManager trên Android và BackgroundTasks trên iOS có thể hỗ trợ tổ chức công việc nền theo ràng buộc nền tảng, nhưng hệ điều hành có quyền trì hoãn tác vụ. Luồng trải nghiệm vì thế phải có cách **xem tiến độ**, **thử lại khi mở ứng dụng** và **phân biệt trạng thái thật**. Bảo vệ dữ liệu cục bộ, bí mật đăng nhập và quyền truy cập từ khâu thiết kế luồng.

## 8. Từ user flow sang đặc tả màn hình và bàn giao kỹ thuật

Để user flow trở thành công việc có thể triển khai, chuyển mỗi bước/nhánh thành một **trạng thái giao diện hoặc điều kiện hệ thống**. Ví dụ:

| Màn hình / trạng thái | Hành động chính | Phản hồi và quy tắc | Tình huống cần thử |
|---|---|---|---|
| Chi tiết công việc | “Bắt đầu kiểm tra” | Hiển thị mã việc, thiết bị, dữ liệu đã tải sẵn và khả năng hoạt động offline | Mở từ danh sách/deep link; chưa đăng nhập; hết quyền xem. |
| Biểu mẫu kiểm tra | Điền trường, thêm ảnh, lưu | Cảnh báo trường chưa hợp lệ; giữ nội dung khi rời/được gọi điện | Xoay màn hình, nhập dài, chữ lớn, camera bị từ chối. |
| Đang lưu cục bộ | Chờ kết quả ghi dữ liệu | Không báo thành công trước khi ghi xong; xử lý lỗi thiếu dung lượng | Gián đoạn ứng dụng trong lúc ghi; dữ liệu lớn. |
| Đã lưu / chờ đồng bộ | Xem báo cáo, thử lại khi khả thi | Nhãn trạng thái rõ, không dùng từ “Đã gửi” | Mất mạng, ứng dụng chạy nền, khởi động lại. |
| Đã đồng bộ | Mở biên nhận, trở về danh sách | Hiển thị kết quả nhận từ máy chủ và thời điểm/trạng thái nếu có | Phản hồi chậm, đồng bộ lặp, dữ liệu đổi ở thiết bị khác. |

Thông tin bàn giao tối thiểu cho mỗi trạng thái gồm:

- **Tên và mục đích:** trạng thái phục vụ nhu cầu nào trong hành trình.
- **Điều kiện xuất hiện:** sự kiện người dùng, phản hồi API, dữ liệu cục bộ, quyền hoặc mạng.
- **Nội dung/điều khiển:** nhãn, hành động chính/phụ, trạng thái bận, rỗng, lỗi và hỗ trợ tiếp cận.
- **Dữ liệu và quy tắc:** trường bắt buộc, nguồn dữ liệu, quy tắc lưu, xác nhận máy chủ và hạn chế quyền truy cập.
- **Chuyển tiếp:** hành động nào sang trạng thái nào; Back/Cancel/Retry hoạt động ra sao.
- **Bằng chứng nghiệm thu:** kịch bản kiểm thử và quan sát xác định thành công.

Có thể dùng **mã trạng thái** để giảm hiểu nhầm giữa thiết kế, Android, iOS và backend. Ví dụ bảng dưới là **quy ước minh họa**, không phải bắt buộc của nền tảng:

| Mã | Ý nghĩa nghiệp vụ | Dòng chữ hiển thị gợi ý |
|---|---|---|
| `EDITING` | Nội dung đang được chỉnh sửa, chưa xác nhận lưu | “Chưa lưu thay đổi” |
| `SAVING_LOCAL` | Đang ghi dữ liệu xuống bộ nhớ bền vững | “Đang lưu trên thiết bị…” |
| `PENDING_SYNC` | Đã lưu cục bộ, chưa nhận xác nhận máy chủ | “Đã lưu trên thiết bị · Chờ đồng bộ” |
| `SYNCING` | Đang gửi hoặc xác minh trạng thái phía máy chủ | “Đang đồng bộ…” |
| `SYNC_FAILED` | Gửi thất bại, bản cục bộ vẫn còn | “Chưa đồng bộ · Thử lại” |
| `SYNCED` | Máy chủ xác nhận thành công | “Đã đồng bộ” |

Người dùng không cần biết mã nội bộ. Họ cần thông điệp **đúng sự thật, ngắn và có bước tiếp theo**. Mỗi mã trạng thái nên có quy tắc lưu, chuyển tiếp và phản hồi trực quan thống nhất giữa ứng dụng và dịch vụ.

## 9. Kiểm chứng hành trình và luồng trước khi triển khai rộng

### 9.1. Thử nghiệm với nguyên mẫu

Một nguyên mẫu có thể ở mức giấy, wireframe tương tác hoặc bản dựng thử. Hãy đưa cho người dùng **mục tiêu và bối cảnh** thay vì hướng dẫn từng cú chạm:

> “Bạn đang ở tầng hầm, đã kiểm tra xong thiết bị và không có kết nối mạng. Hãy ghi kết quả có ảnh, bảo đảm thông tin không mất khi bạn rời ứng dụng và xác định cách biết báo cáo đã đến hệ thống khi có mạng lại.”

Quan sát họ có tìm đúng công việc không, có nhận ra nút lưu không, có hiểu trạng thái “Chờ đồng bộ” không, có mất định hướng khi quay lại sau gián đoạn không và có biết phục hồi khi gặp lỗi không. Hỏi người dùng **họ nghĩ điều gì vừa xảy ra** sau những màn hình quan trọng để phát hiện hiểu nhầm.

Thử nghiệm định tính với nhóm nhỏ giúp tìm vấn đề và nguyên nhân, nhưng không nên dùng tỷ lệ từ vài người tham gia để khẳng định chính xác hiệu quả cho toàn bộ khách hàng. Nếu cần quyết định dựa vào tỷ lệ, thiết kế đo lường phù hợp với quy mô và đặc trưng của người dùng mục tiêu.

### 9.2. Tạo tiêu chí đánh giá theo mục tiêu

| Mục tiêu | Dấu hiệu cần quan sát | Phương pháp |
|---|---|---|
| Tìm đúng công việc | Chọn đúng thiết bị mà không cần người thử nghiệm nhắc | Bài thử tìm kiếm và điều hướng. |
| Ghi nhận không bị gián đoạn | Biểu mẫu còn đủ nội dung khi quay lại sau cuộc gọi hoặc đóng ứng dụng | Kiểm thử trên thiết bị thật Android/iOS. |
| Hiểu trạng thái gửi | Người dùng phân biệt được “đã lưu trên máy” và “đã gửi lên hệ thống” | Yêu cầu giải thích trạng thái bằng lời của họ. |
| Xử lý lỗi và quyền | Có thể tiếp tục bằng phương án hợp lệ, không mất thông tin | Kịch bản quyền camera bị từ chối và mất mạng. |
| Hoàn thành tác vụ | Tỷ lệ hoàn thành, số lỗi nhập và thời gian theo nhóm người dùng | Quan sát tác vụ có tiêu chí bắt đầu/kết thúc rõ. |
| Khả năng tiếp cận | Nội dung có thể đọc, focus hợp lý, lỗi được thông báo | TalkBack, VoiceOver, phóng to chữ, điều hướng hỗ trợ. |

Đánh giá cả các đường ngoài happy path: đăng nhập hết hạn, thiếu quyền, mạng chập chờn, ảnh lớn, bộ nhớ thấp và nhấn gửi nhiều lần. Sau khi đưa ứng dụng vào sử dụng, có thể đo các sự kiện theo bước (`task_opened`, `draft_saved`, `sync_queued`, `sync_confirmed`) và kiểm tra tỷ lệ bỏ dở theo thiết bị/phiên bản; các sự kiện phải tránh chứa thông tin nhạy cảm và tuân thủ lựa chọn quyền riêng tư.

### 9.3. Tiêu chí chấp nhận minh họa

```gherkin
Feature: Hoàn thành báo cáo kiểm tra trong môi trường di động

  Scenario: Lưu báo cáo khi không có mạng
    Given người dùng đang mở công việc được phân quyền truy cập
    And thiết bị không có kết nối mạng
    When người dùng điền dữ liệu hợp lệ và chọn "Lưu trên thiết bị"
    Then ứng dụng xác nhận dữ liệu đã được lưu cục bộ
    And báo cáo hiển thị trạng thái "Chờ đồng bộ"
    When người dùng đóng ứng dụng rồi mở lại
    Then báo cáo và ảnh đã lưu vẫn có thể xem được

  Scenario: Không nhầm trạng thái lưu với trạng thái gửi
    Given một báo cáo đã lưu cục bộ đang chờ đồng bộ
    When người dùng xem danh sách và chi tiết báo cáo
    Then ứng dụng không hiển thị "Đã đồng bộ" trước khi máy chủ xác nhận
    When máy chủ xác nhận việc đồng bộ thành công
    Then ứng dụng hiển thị "Đã đồng bộ" theo trạng thái mới nhất

  Scenario: Quyền camera bị từ chối
    Given người dùng đang nhập báo cáo cần đính kèm ảnh
    When người dùng từ chối quyền camera
    Then ứng dụng giải thích cách tiếp tục được nghiệp vụ cho phép
    And dữ liệu biểu mẫu đã nhập vẫn còn
```

Các kịch bản trên mô tả hành vi có thể kiểm chứng, chưa thay thế kiểm thử bảo mật, lưu trữ, idempotency, API và vòng đời ứng dụng. Nếu ảnh là điều kiện bắt buộc, việc “tiếp tục” khi camera bị từ chối cần được thiết kế rõ: chọn ảnh sẵn có nếu được phép, hướng dẫn cấp quyền, hoặc tạm lưu báo cáo chưa hoàn tất.

## 10. Quy trình thực hành: từ phát hiện nhu cầu đến bộ tài liệu có thể giao việc

Áp dụng quy trình dưới đây cho một tác vụ quan trọng trước khi bắt đầu thiết kế toàn bộ giao diện:

1. **Chọn một mục tiêu người dùng:** viết một câu kết quả cần đạt, phân biệt với tính năng được đề xuất.
2. **Thu thập bằng chứng:** ghi lại bối cảnh, hành vi, trở ngại, hậu quả; đánh dấu điều chưa xác minh.
3. **Viết kịch bản và điểm thành công:** ai làm, khi nào, dữ liệu gì, điều kiện nào mới coi là hoàn tất.
4. **Vẽ journey map:** bắt đầu từ động lực ban đầu, qua các điểm chạm đến sau khi kết thúc tác vụ.
5. **Khoanh một tác vụ:** mô tả happy path ngắn gọn bằng động từ từ góc nhìn người dùng.
6. **Mở rộng user flow:** thêm quyết định về xác thực, quyền, dữ liệu không hợp lệ, kết nối, lỗi, rời ứng dụng và quay lại.
7. **Liên kết trạng thái và màn hình:** gắn hành động, dữ liệu, thông báo, điều hướng và khả năng tiếp cận với từng bước.
8. **Kiểm chứng bằng nguyên mẫu:** quan sát người dùng thực hiện tác vụ, sửa các điểm khó hiểu và nhánh bị bỏ sót.
9. **Bàn giao và kiểm thử trên Android/iOS:** làm rõ các ràng buộc SDK, quyền, vòng đời, lưu trữ và nền tảng; tạo tiêu chí nghiệm thu có thể chạy thử.
10. **Đo và cải tiến sau phát hành:** theo dõi điểm rơi rụng, lỗi phục hồi và phản hồi thực tế để cập nhật journey map.

Một bộ bàn giao gọn có thể gồm: **phát biểu nhu cầu + giả định/bằng chứng + journey map + task flow + user flow + bảng trạng thái/màn hình + kịch bản nghiệm thu**. Đây là các tài liệu liên kết với nhau; khi một yêu cầu thay đổi, cần cập nhật những nhánh luồng chịu ảnh hưởng.

## 11. Sai lầm phổ biến và cách tránh

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Bắt đầu từ danh sách màn hình do đội kỹ thuật đề xuất | Chỉ tối ưu thao tác trên màn hình, bỏ qua mục tiêu và bối cảnh | Viết nhu cầu, điểm bắt đầu và kết quả trước. |
| Vẽ journey map như sitemap | Không thấy giai đoạn trước/sau ứng dụng hoặc điểm đau thật | Thêm mục tiêu, điểm chạm ngoài sản phẩm và trở ngại theo thời gian. |
| Chỉ vẽ happy path | Tính năng khó sử dụng khi mạng yếu, thiếu quyền, lỗi nhập | Liệt kê nhánh lỗi, khôi phục, hủy và tiếp tục. |
| Đánh đồng “đã lưu” với “đã gửi” | Người dùng tưởng công việc được bàn giao dù chỉ nằm trên thiết bị | Tách trạng thái lưu cục bộ và xác nhận máy chủ. |
| Tự coi suy đoán là phát hiện nghiên cứu | Nhóm ra quyết định dựa trên bằng chứng giả | Gắn nhãn quan sát/giả thuyết/giải pháp, kiểm chứng bằng nghiên cứu. |
| Bỏ qua Back, vòng đời và quyền của OS | Lỗi xuất hiện khi thử trên thiết bị thật | Đưa các nhánh nền tảng vào luồng và bài kiểm thử. |
| Ép Android và iOS có tương tác giống hệt | Hành vi trái kỳ vọng nền tảng, khó điều hướng | Giữ kết quả đồng nhất, cho phép khác biệt điều khiển theo nền tảng. |
| Không quy định điểm kết thúc tác vụ | Đo lường sai tỷ lệ thành công; nghiệm thu thiếu nhất quán | Định nghĩa hoàn tất cục bộ và hoàn tất trên hệ thống tách biệt. |

## 12. Bài thực hành tự đánh giá

**Đề bài:** thiết kế hành trình và luồng tác vụ cho ứng dụng đặt lịch hỗ trợ kỹ thuật trên Android/iOS. Người dùng cần chọn một khung giờ, thêm mô tả sự cố, gửi yêu cầu và nhận xác nhận. Giả sử thiết bị có thể mất mạng trong lúc bấm “Đặt lịch”, người dùng có thể nhận cuộc gọi giữa chừng và thông báo hệ thống có thể bị từ chối quyền.

Hãy thực hiện:

1. Viết một **job story** nêu tình huống, mục tiêu và lý do; phân biệt “đã nhập yêu cầu” với “lịch đã được máy chủ xác nhận”.
2. Lập journey map ít nhất **năm giai đoạn** từ lúc phát sinh sự cố đến khi xem được kết quả đặt lịch; có mục tiêu, điểm chạm, trở ngại và cơ hội ở mỗi giai đoạn.
3. Viết task flow thuận lợi bắt đầu từ danh sách dịch vụ đến khi lịch được xác nhận.
4. Vẽ user flow có ít nhất **bốn nhánh**: chưa đăng nhập, khung giờ hết chỗ, mất mạng lúc gửi và người dùng quay lại sau gián đoạn.
5. Chỉ rõ những trạng thái phải hiển thị, cách phòng tránh gửi lịch trùng và hai bài kiểm thử trên thiết bị thật Android/iOS.

**Gợi ý tự đối chiếu:** bài làm đạt mục tiêu khi nhu cầu được viết theo góc nhìn người dùng, hành trình bao gồm điểm chạm ngoài ứng dụng, luồng có điều kiện vào/ra rõ ràng, trạng thái “Đang gửi” khác “Đã xác nhận”, và đường khôi phục không làm mất dữ liệu hoặc tạo đơn đặt lịch trùng. Các ngưỡng thời gian, quyền thông báo và quy tắc giữ chỗ phải được xác định theo yêu cầu nghiệp vụ cụ thể, không tự giả định thành cam kết phổ quát.

## 13. Ghi nhớ

Nhu cầu người dùng là **lý do phải tạo ra trải nghiệm**; hành trình là **bức tranh các giai đoạn người dùng đi qua**; task flow và user flow là **cách mô tả những hành động, quyết định và trạng thái để đạt kết quả**. Một luồng tốt cho ứng dụng di động phải diễn đạt cả đường thuận lợi lẫn tình huống gián đoạn, quyền bị từ chối, mất mạng, lưu cục bộ và xác nhận thực sự từ máy chủ. Khi các hiện vật này được kiểm chứng và chuyển thành tiêu chí nghiệm thu, đội ngũ thiết kế, Android, iOS, backend và kiểm thử có chung một cách hiểu về trải nghiệm cần xây dựng.
