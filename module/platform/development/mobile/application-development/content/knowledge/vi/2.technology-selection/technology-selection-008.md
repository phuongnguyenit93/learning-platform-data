# Thiết kế proof of concept cho các tính năng rủi ro cao

## Mục tiêu và bối cảnh

Trong phát triển ứng dụng di động, một lựa chọn công nghệ có thể trông hợp lý trên tài liệu nhưng gặp trở ngại lớn khi chạy trên thiết bị thật: hệ điều hành giới hạn tác vụ nền, quyền truy cập bị từ chối, SDK bên thứ ba không hỗ trợ một phiên bản iOS, hoặc plugin đa nền tảng không cung cấp đầy đủ API gốc. Trước khi cam kết kiến trúc và lịch triển khai, nhóm cần thử nghiệm nhỏ, có mục tiêu và có tiêu chí đánh giá rõ ràng.

Bài học thuộc chương **Lựa chọn công nghệ** trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên **Android và iOS**, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời xác định trường hợp phù hợp với giải pháp đa nền tảng.

Sau bài học, người học có thể:

- Phân biệt **proof of concept (PoC)** với nguyên mẫu giao diện, nghiên cứu kỹ thuật ngắn (*spike*) và phiên bản sản phẩm tối thiểu (*MVP*).
- Phát hiện các giả định kỹ thuật có **tác động lớn nhưng chưa có bằng chứng**, từ đó chọn đúng tính năng cần PoC.
- Biến một rủi ro thành giả thuyết kiểm chứng được, phép đo, ngưỡng chấp nhận và điều kiện dừng.
- Thiết kế PoC công bằng giữa SDK gốc và framework đa nền tảng, trong các điều kiện Android/iOS thực tế.
- Ghi nhận kết quả, giới hạn thử nghiệm và ra quyết định **chấp nhận / thay đổi phương án / dừng** có thể truy vết.

## 1. PoC giải quyết câu hỏi nào?

**Proof of concept** là một thử nghiệm có phạm vi giới hạn nhằm kiểm tra **một hoặc một nhóm nhỏ giả định mang tính quyết định**: giải pháp có khả thi trong điều kiện dự kiến hay không, và giới hạn nằm ở đâu. Kết quả của PoC là **bằng chứng hỗ trợ quyết định**, không nhất thiết là mã nguồn có thể đưa thẳng vào sản phẩm.

Ví dụ, một đội phát triển muốn hỗ trợ đồng bộ công việc ngoại tuyến trên Android và iOS. Câu hỏi cần PoC không phải "chúng ta vẽ được màn hình danh sách không?", mà là:

> Khi ứng dụng bị chuyển nền hoặc tiến trình bị hệ điều hành kết thúc, dữ liệu nhập có còn an toàn không? Sau khi thiết bị có mạng trở lại, cơ chế đồng bộ có tiếp tục đúng quy tắc mà không nhân bản bản ghi không?

| Hình thức | Câu hỏi chính | Đầu ra thường gặp | Điều không nên suy ra |
|---|---|---|---|
| **PoC** | Công nghệ hoặc cơ chế này có vượt được rủi ro cốt lõi? | Kịch bản thử nghiệm, mã kiểm chứng tối thiểu, số đo, quyết định | "PoC chạy" đồng nghĩa sản phẩm hoàn chỉnh |
| **Prototype** | Người dùng hiểu và thao tác được luồng này? | Wireframe, bản tương tác, phản hồi người dùng | Giao diện bấm được nghĩa là backend/cơ chế nền khả thi |
| **Technical spike** | Cần tìm hiểu API/thư viện nào, có lựa chọn nào? | Ghi chú nghiên cứu, ví dụ ngắn, ước lượng sơ bộ | Một đoạn demo đã kiểm chứng mọi rủi ro |
| **MVP** | Sản phẩm tối thiểu có mang lại giá trị thật cho người dùng? | Một phiên bản sử dụng được, có chất lượng vận hành cần thiết | Mọi rủi ro đều được phép bỏ qua vì là MVP |

Một PoC có thể sử dụng giao diện rất sơ sài, backend giả lập có kiểm soát và dữ liệu thử. Ngược lại, nếu câu hỏi liên quan đến hiệu năng plugin, lưu trữ bền vững, quyền truy cập hay công việc nền, PoC phải sử dụng **đúng API và điều kiện hệ thống liên quan**. Thay hệ điều hành bằng một bộ giả lập hoàn toàn có thể làm kết luận sai lệch.

## 2. Chọn tính năng rủi ro cao để thử nghiệm

### 2.1. Rủi ro đến từ bất định nhân với hậu quả

Một tính năng có nhiều dòng mã chưa chắc cần PoC hơn một tính năng chỉ gọi vài API. Cần ưu tiên **những giả định chưa được chứng minh mà nếu sai sẽ ảnh hưởng đáng kể đến kiến trúc, chi phí, trải nghiệm hoặc lịch phát hành**.

Các nguồn rủi ro điển hình:

| Nhóm rủi ro | Biểu hiện trên Android/iOS | Câu hỏi PoC có giá trị |
|---|---|---|
| **Khả năng SDK/hệ điều hành** | API camera, Bluetooth Low Energy (BLE), vị trí, cảm biến, sinh trắc học có khác biệt | SDK/framework có cung cấp đủ tính năng cần dùng và hoạt động trên phiên bản mục tiêu? |
| **Vòng đời và tác vụ nền** | Ứng dụng chuyển nền, bị hệ thống thu hồi, có giới hạn pin và lịch chạy | Có đảm bảo dữ liệu không mất và tái xử lý đúng khi được hệ thống cho phép chạy? |
| **Quyền truy cập và chính sách** | Quyền chỉ cấp một phần, bị từ chối/thu hồi; yêu cầu khai báo khác nhau | Có luồng sử dụng hợp lệ và phù hợp khi không được cấp quyền? |
| **Dữ liệu ngoại tuyến** | Thiết bị không có mạng, đồng bộ gửi lặp, xung đột hai thiết bị | Ghi cục bộ có bền vững; dữ liệu sau đồng bộ có nhất quán không? |
| **Hiệu năng/tài nguyên** | Camera xử lý ảnh nặng, danh sách dài, máy ít RAM, nóng máy | Độ trễ, bộ nhớ, pin có đạt tiêu chí trên máy đại diện? |
| **Tích hợp bên thứ ba** | SDK thanh toán, bản đồ, nhận dạng, thiết bị ngoại vi, plugin nền tảng | SDK có tương thích toolchain, kiến trúc, ký ứng dụng và cách phân phối dự kiến? |
| **Bảo mật/riêng tư** | Token, dữ liệu ảnh/vị trí, vùng lưu trữ và log | Cơ chế bảo vệ, xin quyền và xử lý dữ liệu có triển khai được đúng yêu cầu? |
| **Khả năng bảo trì** | Plugin cần tự sửa mã gốc khi OS cập nhật; nâng cấp SDK phá API | Nhóm có kiểm soát được lỗi, nâng cấp và thay thế phụ thuộc không? |

### 2.2. Ma trận sàng lọc rủi ro

Một phương pháp đơn giản là chấm **độ bất định** và **mức tác động** từ 1 đến 5, rồi tính điểm sàng lọc = bất định × tác động. Đây là **thang thứ bậc để ưu tiên thảo luận**, không phải xác suất hoặc giá trị thiệt hại được đo chính xác. Nhóm phải giải thích vì sao cho từng điểm.

Ví dụ cho một ứng dụng kiểm tra hiện trường:

| Tính năng/giả định | Bất định (1–5) | Tác động (1–5) | Điểm sàng lọc | Hành động |
|---|---:|---:|---:|---|
| Lưu biểu mẫu ngoại tuyến, không mất dữ liệu khi hệ thống đóng ứng dụng | 4 | 5 | 20 | **PoC trước khi chốt kiến trúc** |
| Đồng bộ ảnh lớn khi kết nối chập chờn | 4 | 4 | 16 | PoC về tải lên tiếp tục/khôi phục và chi phí mạng |
| Tự động đồng bộ chính xác mỗi 5 phút khi ứng dụng không mở | 5 | 5 | 25 | **Xem lại yêu cầu ngay**; cần kiểm tra giới hạn OS, có thể bất khả thi với cam kết thời điểm chính xác |
| Chuyển màu nút theo trạng thái hoàn thành | 1 | 1 | 1 | Triển khai và UI test thông thường |
| Hiển thị danh sách 20 mục tĩnh | 1 | 2 | 2 | Không cần PoC chuyên biệt |

Điểm cao **không** tự động có nghĩa phải thử mọi giải pháp. Nếu tài liệu nền tảng đã xác nhận một yêu cầu không thể bảo đảm, hãy sửa yêu cầu trước: chẳng hạn, chuyển từ "bảo đảm đồng bộ sau đúng 5 phút khi app bị đóng" sang "đồng bộ khi hệ thống cho phép, và kiểm tra ngay khi người dùng mở app trở lại". Không tiêu tốn PoC để chứng minh lời hứa hệ thống vốn không cung cấp.

### 2.3. Dừng sớm với những điều kiện không thể thỏa

Trước khi viết mã, cần đối chiếu các ràng buộc không thương lượng: phải hỗ trợ Android/iOS hay chỉ một hệ, bản OS tối thiểu nào, có bắt buộc hoạt động không mạng không, có cần thao tác ngoại vi đặc thù không, dữ liệu có nhạy cảm không, thời điểm xử lý có phải là cam kết nghiệp vụ không.

Nếu một phương án không có API hoặc cơ chế hợp lệ để đáp ứng một điều kiện bắt buộc, nó bị **loại trước khi chấm điểm tiện dụng hoặc chi phí**. Một thử nghiệm kỹ thuật có thể giúp xác nhận biên giới của API, nhưng không biến một hành vi *best effort* thành bảo đảm thời gian.

## 3. Chuyển rủi ro thành giả thuyết có thể bác bỏ

Mô tả kiểu "Flutter có đồng bộ tốt không?" không đủ để thiết kế thí nghiệm. Một giả thuyết có thể kiểm chứng cần có:

1. **Phương án cụ thể:** phiên bản framework, thư viện và cơ chế lưu trữ/đồng bộ dự kiến.
2. **Điều kiện:** OS, thiết bị, trạng thái quyền, trạng thái mạng, kích cỡ dữ liệu và chuyển đổi vòng đời.
3. **Hành vi quan sát được:** dữ liệu được lưu, không bị nhân bản, API được gọi, UI phản hồi hoặc tác vụ tiếp tục.
4. **Ngưỡng đạt/trượt:** thế nào là chấp nhận được và ai phê duyệt ngưỡng.
5. **Phương pháp lặp và chứng cứ:** log được khử dữ liệu nhạy cảm, đồng hồ, mã bản dựng, số lần chạy, cách tái hiện.

Mẫu câu:

> Với **[phương án]**, khi **[điều kiện cụ thể]**, hệ thống sẽ **[hành vi đo được]** đạt **[ngưỡng]**, được xác minh bằng **[phương pháp và số lượt thử]**.

Ví dụ giả thuyết tốt cho ứng dụng **FieldNote** (ứng dụng ghi biên bản hiện trường trên Android/iOS, hỗ trợ biểu mẫu và ảnh khi mất mạng):

| Mã | Giả thuyết | Điều kiện đo | Ngưỡng minh họa |
|---|---|---|---|
| H1 | Biểu mẫu đã lưu cục bộ sống sót qua lần hệ điều hành kết thúc tiến trình | Máy thật, không mạng; lưu rồi mở lại sau khi tiến trình không còn | Không mất dữ liệu ở **30/30** lượt thử trên mỗi nền tảng |
| H2 | Gửi lại một thao tác sau khi mất phản hồi không tạo bản ghi trùng | Máy chủ nhận lần đầu nhưng thiết bị không nhận ACK; gửi lại cùng ID thao tác | **0** bản ghi nhân bản và trạng thái kết thúc chính xác ở **30/30** lượt |
| H3 | Ứng dụng có thể hoàn tất đồng bộ khi người dùng trở lại app với mạng ổn định | 10 biểu mẫu đang chờ, mỗi biểu mẫu không kèm ảnh; app ở foreground | P95 thời gian đồng bộ **dưới 10 giây** trong bộ thử nghiệm quy định |
| H4 | Khi người dùng không cấp quyền vị trí, vẫn ghi được biên bản không kèm tọa độ | Từ chối quyền; lưu biểu mẫu thông thường | **100%** thao tác chính được phép thực hiện, không crash |

Các con số trên là **tiêu chí thử nghiệm giả định** để minh họa cách thiết kế PoC, **không phải số đo thực tế** hoặc ngưỡng chuẩn cho mọi sản phẩm. Nhóm chọn số liệu theo SLA, trải nghiệm mục tiêu, khối lượng dữ liệu và tính nghiêm trọng của mất mát. Đối với dữ liệu không được phép mất, đếm **0 lỗi trên 30 lượt** chỉ hỗ trợ một kết luận có giới hạn, không chứng minh xác suất lỗi bằng 0.

### 3.1. Phân biệt yêu cầu hệ thống với điều mình có thể kiểm soát

Trên Android, **WorkManager** thường phù hợp với công việc nền có điều kiện và cần được hệ thống lên lịch, nhưng thời điểm chạy có thể bị trì hoãn. Trên iOS, **BGTaskScheduler** và các chế độ chạy nền hợp lệ cũng phụ thuộc quyết định của hệ điều hành và điều kiện thiết bị. Không có quyền mặc định để chạy mã tùy ý liên tục sau khi app bị đóng. Người dùng chủ động buộc dừng ứng dụng cũng có thể ảnh hưởng mạnh đến việc chạy lại.

Vì vậy, cần đặt hai loại kiểm thử riêng:

- **Đúng đắn:** khi tác vụ *được phép chạy*, dữ liệu có lưu an toàn, gửi lặp không trùng và khôi phục được sau gián đoạn không? Có thể đặt tiêu chí bắt buộc.
- **Cơ hội chạy/độ trễ:** trong các điều kiện điện thoại đại diện, lịch chạy nền xảy ra thế nào? Ghi kết quả quan sát và giới hạn; **không** chuyển số đo từ vài điện thoại thành cam kết chắc chắn trên mọi thiết bị.

Tương tự, thông báo đẩy (push notification) phụ thuộc dịch vụ và hệ thống, còn thông báo cục bộ (local notification) có điều kiện kích hoạt khác. PoC cần chọn đúng loại thông báo và quyền cần thiết, thay vì gom mọi "nhắc việc" thành một phép thử.

## 4. Thiết kế phạm vi PoC: lát cắt nhỏ nhưng đại diện

Một PoC tốt giữ lại **đường đi kỹ thuật tạo ra rủi ro** và loại bỏ những thứ không giúp trả lời câu hỏi. Nếu rủi ro là đồng bộ ngoại tuyến, cần có ghi dữ liệu thật, trạng thái vòng đời và một đầu nhận xác nhận thao tác; có thể chưa cần thiết kế giao diện hoàn chỉnh, đăng ký tài khoản thật hoặc hệ thống phân tích người dùng.

### 4.1. Ví dụ kiến trúc thử nghiệm FieldNote

```mermaid
flowchart TD
    U["Màn hình tối giản: tạo / lưu / xem trạng thái"] --> D["Repository và logic đồng bộ"]
    D --> L["Cơ sở dữ liệu cục bộ"]
    D --> Q["Outbox: thao tác chưa xác nhận"]
    Q --> S["Sync worker khi đủ điều kiện"]
    S --> N["API kiểm chứng có thể mô phỏng lỗi"]
    N --> B["Kho dữ liệu phía server"]
    S --> T["Bộ ghi số đo và trạng thái thí nghiệm"]
    D --> T
```

Thành phần **bắt buộc** nếu muốn kiểm chứng dữ liệu ngoại tuyến:

- **Cơ sở dữ liệu cục bộ bền vững**, có thao tác ghi dữ liệu và outbox trong cùng giao dịch.
- **Mã thao tác duy nhất** (*operation ID*) để phía server xử lý gửi lại an toàn (*idempotency*).
- **Máy chủ thử nghiệm hoặc stub có trạng thái** với chức năng trả lỗi, làm chậm và giả lập mất phản hồi sau khi ghi thành công.
- **Bộ điều khiển tình huống** cho phép mất mạng, mở lại ứng dụng và cho chạy thử thao tác gửi lại.
- **Công cụ ghi bằng chứng**: thời gian bắt đầu/kết thúc, OS, phiên bản ứng dụng, số record trước/sau, mã thao tác và trạng thái lỗi.

Tùy mục đích, có thể thêm ảnh thật từ camera/album, một màn hình xin quyền vị trí hoặc bộ lập lịch nền của nền tảng. Nếu đang kiểm chứng khả năng chạy nền, **không thay bộ lập lịch OS bằng vòng lặp timer chạy foreground**; điều đó bỏ qua chính điều cần khảo sát.

### 4.2. Ranh giới thử nghiệm và phần cố ý lược bỏ

| Giữ lại trong PoC | Có thể lược bỏ nếu không ảnh hưởng giả thuyết |
|---|---|
| API cấp quyền và trường hợp từ chối/thu hồi quyền | Thiết kế thương hiệu, animation hoàn chỉnh |
| Lưu trữ thật và kịch bản khởi động lại | Hệ thống phân vai người dùng phức tạp |
| Tác vụ nền của Android/iOS khi đánh giá lịch chạy nền | Mọi tính năng báo cáo và quản trị |
| Luồng mạng, timeout, gửi lặp, xung đột theo mục tiêu PoC | Backend production có khả năng mở rộng toàn diện |
| Thiết bị/OS mục tiêu và cách đo có thể lặp | Toàn bộ dải thiết bị trước khi biết tính khả thi |

Lược bỏ có lý do: nếu sử dụng API giả thay camera thật, không thể kết luận gì về tích hợp camera; nếu chỉ dùng cơ sở dữ liệu trong bộ nhớ, không thể kết luận khả năng sống sót sau khi tiến trình kết thúc. Mọi kết luận phải nằm trong phạm vi thành phần và điều kiện đã thử.

### 4.3. Chuẩn bị cấu hình có thể tái hiện

Ghi trước khi chạy:

| Thông tin | Ví dụ cần ghi |
|---|---|
| Nền tảng và phiên bản | Android/iOS; mã OS chính xác từng thiết bị |
| Thiết bị | Model, dung lượng RAM nếu liên quan, tình trạng pin và tiết kiệm pin |
| Toolchain | Phiên bản Android SDK/Xcode, bộ công cụ build, framework và plugin |
| Bản dựng | Commit, build ID, build debug/release, ký/cấu hình quyền |
| API và dữ liệu | Phiên bản endpoint, dataset khởi tạo, số lượng record, kích thước ảnh |
| Mạng và điều kiện | Wi-Fi/di động, đo độ trễ, mất mạng có chủ đích, thời gian chờ |
| Mục tiêu đo | Mốc bắt đầu/kết thúc, phương thức tính, ngưỡng đã định trước |

Build debug tiện để quan sát logic nhưng có thể sai lệch đáng kể về hiệu năng, kích thước, biên dịch hoặc hành vi plugin. Khi giả thuyết liên quan tới hiệu năng, ký ứng dụng, tích hợp SDK hoặc cơ chế release, hãy đo trên **bản dựng đại diện cho phát hành** và ghi đúng cách cấu hình.

## 5. Thiết kế phép so sánh công nghệ công bằng

Giả sử nhóm đang cân nhắc:

- **Native Android/iOS:** Kotlin với Android SDK và Swift với iOS SDK.
- **Flutter:** chia sẻ phần lớn UI và logic, cần plugin hoặc code gốc nếu API chưa có.
- **React Native:** dùng JavaScript/TypeScript cùng lớp tích hợp native cho phần phụ thuộc thiết bị.
- **Chia sẻ logic, giao diện gốc:** ví dụ Kotlin Multiplatform, khi mục tiêu chính là tái sử dụng domain/data mà vẫn dùng UI riêng nền tảng.

Đây là những **ứng viên**, không phải khẳng định một phương án luôn nhanh hơn hoặc tốt hơn. Không nhất thiết dựng PoC cho tất cả: loại những phương án không đáp ứng điều kiện bắt buộc, rồi so sánh 2–3 lựa chọn thật sự có cơ hội.

### 5.1. Giữ giống nhau những gì quyết định kết quả

Để so sánh có giá trị:

1. Dùng **cùng hợp đồng chức năng**: tạo/sửa biểu mẫu, lưu cục bộ, gửi outbox, xử lý timeout và duplicate.
2. Dùng **cùng dataset và API server**, cùng hành vi mô phỏng lỗi, cùng cách tính thời gian.
3. Đánh giá trên **cùng bộ thiết bị và OS** hoặc bộ tương đương đã được ghi rõ.
4. Dùng cấu hình build tương đương với mục tiêu đo; ghi chú các điểm không tương đương.
5. Giao cho người có đủ năng lực với từng stack và ghi thời gian làm quen riêng. Chênh lệch do một đội mới học framework không phải bằng chứng framework kém về mặt kỹ thuật.
6. Giữ **cùng ranh giới**: nếu phương án A có tính năng xử lý xung đột mà B không có thì không được tuyên bố B triển khai nhanh hơn cho cùng một yêu cầu.

So sánh chi phí kỹ thuật cũng cần ghi số đoạn mã native phải viết riêng, số plugin phụ thuộc, nơi cần chỉnh mã khi nâng cấp OS, khả năng debug và test tự động. Một phương án chạy demo nhanh nhưng buộc fork một plugin thiếu bảo trì có thể làm tăng đáng kể chi phí vận hành sau này.

### 5.2. Ma trận phân tích khả năng tích hợp

| Hạng mục | Câu hỏi với từng ứng viên |
|---|---|
| SDK gốc | API cần dùng có hiện diện, nằm trong phần public/được hỗ trợ, và có ví dụ chính thức không? |
| Plugin/bridge | Có hỗ trợ Android và iOS, phiên bản OS mục tiêu, xử lý lỗi và callback vòng đời không? |
| Quyền | Có xin quyền đúng thời điểm và hỗ trợ hạn chế/thu hồi quyền theo từng OS không? |
| Lưu trữ | Có transaction, migration và cơ chế khóa/chống ghi trùng phù hợp không? |
| Chạy nền | Tích hợp đúng cơ chế OS; dữ liệu đầu vào còn khi tiến trình được khởi động lại không? |
| Hiệu năng | Có đo trên bản release, máy thật và tải dữ liệu đại diện không? |
| Build/phát hành | Có xung đột dependency, signing, entitlement hoặc cấu hình build không? |
| Bảo trì | SDK/plugin còn được duy trì, có cách thay thế hoặc tự sửa an toàn khi cần không? |

Đánh giá plugin nên dựa vào bằng chứng kiểm thử trên phiên bản đang dùng và tài liệu/nguồn mã của chính plugin, không kết luận chỉ từ số lượng sao hoặc ví dụ chạy trên một hệ điều hành.

## 6. Ma trận thí nghiệm theo rủi ro và hệ điều hành

Không cần tổ hợp tất cả với tất cả ngay từ đầu. Chọn **đường đi quan trọng nhất**, **điểm dễ hỏng nhất** và **tình huống có mức hậu quả cao**. Sau khi một phương án vượt điều kiện chặn, mới mở rộng kiểm tra biến thể.

| Rủi ro | Kịch bản chủ yếu | Bằng chứng cần thu | Ghi chú nền tảng |
|---|---|---|---|
| Lưu dữ liệu ngoại tuyến | Lưu → đóng/mở lại → kiểm tra record và outbox | ID, checksum hoặc nội dung, số record trước/sau | Dùng lưu trữ bền vững của stack được chọn |
| Gửi lại khi mất ACK | Server ghi thành công → cố ý chặn phản hồi → gửi lại | ID thao tác, số bản ghi server, trạng thái sync | Phải có hỗ trợ idempotency phía server |
| Xung đột | Hai máy sửa cùng phiên bản dữ liệu → đồng bộ nối tiếp | Version, chính sách giải quyết và kết quả cuối | Không tự mặc định "ghi cuối thắng" cho dữ liệu quan trọng |
| Chạy nền | Gửi task, chuyển nền, thử với điều kiện mạng/pin khác nhau | Lần thực thi, độ trễ, lý do chưa thực thi nếu quan sát được | WorkManager và cơ chế nền iOS có quy tắc khác nhau |
| Quyền thiết bị | Chưa cấp → từ chối → cấp → thu hồi; thử lại chức năng | Trạng thái quyền, hành vi UI, crash/log lỗi | Kiểm thử riêng từng loại quyền và bản OS |
| Camera hoặc BLE | Mở/đóng liên tục; đổi app; ngắt kết nối ngoại vi | Lỗi callback, thời gian kết nối, tệp dữ liệu | Mô phỏng không thay thế được thử nghiệm thiết bị thật |
| Hiệu năng | Tải danh sách lớn hoặc xử lý ảnh ở tải cố định | P50/P95 độ trễ, RAM, tình trạng nóng/giật | Cần thiết bị và bản build đại diện |
| Nâng cấp SDK | Tăng phiên bản plugin/SDK trong nhánh thử nghiệm | Build, test, thay đổi API và công sửa | Một lần build được chưa đủ để chứng minh khả năng bảo trì |

### 6.1. Những trạng thái vòng đời dễ tạo kết luận sai

Phân biệt tối thiểu:

- **Foreground:** người dùng đang tương tác; dễ chủ động khởi chạy tác vụ.
- **Background:** app không còn trước mặt; hệ điều hành có thể giới hạn thời gian thực thi và tài nguyên.
- **Tiến trình bị hệ thống thu hồi:** dữ liệu ở RAM không còn; app cần phục hồi từ lưu trữ bền vững khi được chạy lại.
- **Người dùng chủ động buộc dừng:** hành vi cho phép chạy lại và các loại công việc được khởi động lại khác nhau giữa Android/iOS; không được suy ra từ ca background thông thường.

Kết luận phải nói rõ đã kiểm thử trạng thái nào. "Đã thử app ở nền" **không** đủ để khẳng định tình huống người dùng force-stop hoặc khởi động lại điện thoại đều hoạt động giống nhau.

### 6.2. Quyền truy cập, tính riêng tư và tính khả thi

Android có quyền khai báo trong manifest và, với các quyền nguy hiểm, luồng xin cấp quyền ở thời điểm chạy theo phiên bản OS; thông báo trên các bản Android mới có cơ chế cấp quyền riêng. iOS yêu cầu khai báo lý do truy cập phù hợp và luồng xin quyền hệ thống, đồng thời có thể cung cấp phạm vi cấp quyền hạn chế. Những quyền liên quan vị trí nền, camera, ảnh, microphone và Bluetooth có những điều kiện riêng.

Một PoC liên quan đến quyền cần kiểm thử **cả trường hợp bị từ chối và bị thu hồi**, đồng thời kiểm tra:

1. Tính năng không cần quyền vẫn dùng được khi quyền bị từ chối.
2. UI giải thích vì sao quyền cần thiết ở đúng thời điểm sử dụng; không ép xin quyền vô cớ.
3. Dữ liệu thu được chỉ dùng cho mục đích đã nêu; không ghi ảnh, vị trí, token vào log thử nghiệm.
4. Ứng dụng xử lý trường hợp quyền thay đổi trong khi đang chạy.
5. Nếu tính năng đòi hỏi quyền hoặc chế độ nền mà nền tảng không cho phép trong phạm vi sản phẩm, phương án phải đổi.

PoC chỉ xác nhận được **tính khả thi kỹ thuật trong phạm vi thử nghiệm**. Việc phê duyệt ứng dụng ở cửa hàng và đáp ứng mọi chính sách hiện hành cần được kiểm chứng riêng trước phát hành; một PoC không phải chứng nhận đã tuân thủ chính sách.

## 7. Đo đạc và đánh giá kết quả

### 7.1. Chọn chỉ số theo câu hỏi, không theo thứ sẵn đo

| Câu hỏi | Chỉ số | Cách đo và cảnh báo |
|---|---|---|
| Có mất dữ liệu không? | Số record thất lạc hoặc sai checksum | Đối chiếu cơ sở dữ liệu cục bộ và dữ liệu kỳ vọng sau đóng/mở |
| Có tạo trùng không? | Số ID nghiệp vụ bị nhân bản sau gửi lại | Kiểm tra phía server sau các lần giả lập mất ACK |
| Người dùng phải đợi bao lâu? | Thời gian P50/P95 từ thao tác đến trạng thái hoàn tất | Định nghĩa rõ mốc bắt đầu/kết thúc; đo nhiều lần, ghi thiết bị và mạng |
| App có ổn định không? | Crash/ANR, lỗi API, timeout | Phân loại lỗi; đừng chỉ đếm nếu không biết nguyên nhân |
| Có ảnh hưởng tài nguyên không? | RAM, CPU, pin, số byte truyền | Dùng công cụ profiler phù hợp; thiết lập cùng điều kiện đo |
| Có khó bảo trì không? | Số bản vá native, dependency phải fork, công sửa khi nâng SDK | Đo bằng thay đổi thật, ghi cùng thời điểm/độ khó tương đối |

Độ trễ trung vị **P50** cho biết một lần chạy điển hình; **P95** phản ánh phần chậm hơn trong mẫu nhưng cần đủ lần thử và điều kiện ổn định để có ý nghĩa. Nếu chỉ chạy 3 lần rồi lấy P95, kết luận rất yếu. Với lỗi hiếm như mất dữ liệu hay thất bại khi khởi động từ nền, 30 lượt không đủ để khẳng định tin cậy trên toàn bộ thiết bị và thời gian sử dụng.

**Thử nghiệm có thể lặp:** reset dataset về cùng trạng thái, dùng cùng cấu hình mạng, ghi mốc thời gian nhất quán, lưu mã bản dựng, xác định số lần lặp trước khi chạy, và ghi cả lần thất bại. Chỉ công bố "30/30 thành công" mà không chỉ ra 30 lần ở điều kiện nào là bằng chứng chưa đầy đủ.

### 7.2. Ví dụ bảng kết quả — dữ liệu minh họa

Giả sử hai phương án giả định **A** và **B** được thử trên cùng một bộ thiết bị. Dữ liệu dưới đây **do bài học đặt ra để minh họa cách đọc**, không phản ánh hiệu năng thực tế của framework nào:

| Chỉ số | Ngưỡng yêu cầu minh họa | Phương án A | Phương án B |
|---|---:|---:|---:|
| Lưu cục bộ sau khởi động lại | 30/30 lượt đạt trên từng hệ | 30/30 Android, 30/30 iOS | 30/30 Android, 28/30 iOS |
| Không nhân bản sau gửi lại | 0 bản ghi trùng | 0 | 0 |
| Đồng bộ 10 biểu mẫu ở foreground | P95 < 10 giây | 6,8 giây | 7,1 giây |
| Từ chối quyền vị trí vẫn dùng luồng chính | 100% kịch bản đạt | Đạt | Đạt |
| Plugin phải vá mã gốc | Ghi nhận công sức bảo trì | Không cần | 1 điểm phải vá và tự quản lý |

**Kết luận hợp lý:** B **không đạt** yêu cầu không mất dữ liệu cục bộ ở điều kiện đã thử; chưa được chọn cho phạm vi bắt buộc dù thời gian đồng bộ có vẻ chấp nhận được. Nhóm cần truy tìm nguyên nhân, sửa và chạy lại đầy đủ phép thử trước khi xét tiếp. A đạt các ngưỡng *trong mẫu thử nghiệm*, nhưng vẫn phải kiểm tra rủi ro còn lại và điều kiện chạy thực tế.

Không được chọn phương án bằng điểm trung bình nếu một phương án vi phạm **điều kiện chặn** như mất dữ liệu, không hỗ trợ OS mục tiêu hoặc không thể xử lý quyền hợp lệ.

### 7.3. Phân loại kết quả: đạt, trượt, chưa đủ bằng chứng

Một kết quả có ích không bắt buộc là "thành công":

- **PASS:** đạt tiêu chí đã định trong điều kiện được ghi; phạm vi kết luận giới hạn đúng điều kiện đó.
- **FAIL:** có bằng chứng bác bỏ giả thuyết; nêu lỗi, điều kiện tái hiện và ảnh hưởng.
- **INCONCLUSIVE:** phép đo bị nhiễu, môi trường không đại diện, thiếu quyền/thành phần bắt buộc hoặc số liệu không đủ; cần sửa thiết kế đo trước khi quyết định.
- **NOT APPLICABLE:** giả thuyết không phù hợp với phương án hoặc yêu cầu đã chính thức được đổi; phải ghi lý do.

Không chuyển FAIL thành PASS bằng cách loại những lượt chạy thất bại khỏi báo cáo; cũng không tự biến INCONCLUSIVE thành kết luận có khả năng đạt.

## 8. Quy trình triển khai PoC theo từng bước

```mermaid
flowchart TD
    A["Chọn giả định có tác động cao"] --> B["Xác định điều kiện bắt buộc và giả thuyết"]
    B --> C["Chọn 2–3 phương án đủ điều kiện"]
    C --> D["Định nghĩa phép đo, ngưỡng, thiết bị, dữ liệu"]
    D --> E["Dựng lát cắt kỹ thuật tối thiểu"]
    E --> F["Chạy kịch bản bình thường và lỗi"]
    F --> G{"Bằng chứng đủ tin cậy?"}
    G -- "Chưa" --> H["Sửa phép đo / bổ sung tình huống"]
    H --> F
    G -- "Đủ" --> I["Đánh giá cổng chặn và chi phí"]
    I --> J["Ghi quyết định, giới hạn và bước tiếp theo"]
```

**Bước 1 — Viết tài liệu giả định ngắn.** Mô tả người dùng, hành vi bắt buộc, điều chưa chắc, hệ điều hành mục tiêu, hậu quả nếu giả định sai. Ví dụ: "Điều chưa rõ là có giữ dữ liệu biểu mẫu sau khi tiến trình bị thu hồi trên cả hai hệ không".

**Bước 2 — Gắn tiêu chí chấp nhận và người quyết định.** Tách tiêu chí cổng chặn (*must-have*) khỏi tiêu chí tối ưu (*nice-to-have*). Thống nhất ngưỡng với người chịu trách nhiệm kỹ thuật và sản phẩm **trước** khi biết kết quả.

**Bước 3 — Chọn một lát cắt đại diện.** Dùng schema nhỏ, màn hình đơn giản, repository, lưu trữ cục bộ, API thử và cơ chế tác vụ nền phù hợp. Khi tích hợp SDK thiết bị, sử dụng API thật trong đường đi đang được kiểm chứng.

**Bước 4 — Xây môi trường tạo lỗi có kiểm soát.** Cho phép bật/tắt mạng, trả timeout, làm rơi ACK sau ghi, tạo dữ liệu xung đột, từ chối quyền, chuyển nền và khởi động lại. Các lỗi ngẫu nhiên khó tái hiện cần được tách khỏi lỗi có chủ đích.

**Bước 5 — Chạy theo kịch bản và ghi mọi lần thử.** Chụp bằng chứng kỹ thuật cần thiết, xuất log đã loại dữ liệu nhạy cảm, ghi mã build và số liệu. Chạy cả tình huống thuận lợi lẫn khó khăn.

**Bước 6 — Phân tích và phản biện.** Xác định phương án có thật sự không đáp ứng hay do code PoC, môi trường, dữ liệu, cách đo; kiểm tra khả năng lặp lại. Khi sửa lỗi, chạy lại kiểm chứng và ghi rõ bản thay đổi.

**Bước 7 — Đưa ra quyết định có điều kiện.** Chọn, chờ bổ sung bằng chứng, đổi công nghệ, giảm yêu cầu hoặc dừng tính năng. Ghi trường hợp nào buộc xem xét lại quyết định nếu OS, SDK hoặc sản phẩm thay đổi.

### 8.1. Timeline mẫu cho PoC năm ngày làm việc

Đây là **ví dụ phân bổ**, không phải cam kết thời gian cố định:

| Ngày | Công việc trọng tâm | Kết quả mong đợi |
|---|---|---|
| 1 | Chốt giả thuyết, tiêu chí, kịch bản, ma trận thiết bị | Tài liệu thử nghiệm được phê duyệt |
| 2 | Dựng lát cắt API/lưu trữ và công cụ ghi trạng thái | Bản kiểm chứng hoạt động với dữ liệu giả lập |
| 3 | Kiểm chứng permission, vòng đời, ngoại tuyến và gửi lặp | Log có khả năng tái hiện, danh sách lỗi |
| 4 | Đo trên thiết bị thật, tập trung tình huống cổng chặn | Kết quả và giới hạn đo |
| 5 | Điều tra lỗi quan trọng, đánh giá và ghi quyết định | Báo cáo PoC, ADR, backlog bước tiếp |

Nếu tới ngày cuối vẫn thiếu bằng chứng cho điều kiện chặn, báo **INCONCLUSIVE** và nêu nhu cầu thử bổ sung; không điều chỉnh ngưỡng sau khi thấy số liệu nhằm giữ lịch.

## 9. Kịch bản kiểm chứng có thể tái hiện: ngoại tuyến và xử lý nền

### 9.1. Điều kiện tiền kiểm

Thiết lập ứng dụng FieldNote với 10 biểu mẫu thử, mỗi biểu mẫu có ID duy nhất. Phía client lưu biểu mẫu trong database và một yêu cầu gửi trong outbox. Backend có thể trả kết quả thành công, timeout trước khi xử lý, hoặc xử lý thành công rồi cố tình làm mất phản hồi. Trước mỗi lượt, đặt lại dữ liệu về trạng thái xác định và ghi mã bản dựng.

Đường đi tối giản để kiểm chứng **tính đúng đắn**, không phải mã sản phẩm:

```text
onSave(form):
    validate(form)
    transaction {
        upsertLocal(form)                 // ghi bền vững
        enqueueOutbox(operationId, form) // cùng giao dịch
    }
    showLocalState(form, "pending")

whenSyncCanRun():
    for operation in pendingOutbox():
        response = send(operation.id, operation.payload)
        if response.isSuccess:
            markAcknowledged(operation.id)
        else if response.isTemporaryFailure:
            keepPendingForLater(operation.id)
        else if response.isConflict:
            recordConflict(operation.id, response.serverVersion)
        else:
            recordPermanentFailure(operation.id)
```

**Lưu ý:** đây là giả mã. Tùy giao thức, một lần gửi có thể thất bại mà server vẫn đã xử lý; do đó chỉ dựa vào "client chưa nhận ACK" để tạo operation ID mới sẽ gây duplicate. Cần thiết kế idempotency ở server và quy tắc xử lý xung đột rõ ràng. Nếu có ảnh lớn, phải kiểm chứng riêng việc tải lên theo phần, tiếp tục sau lỗi và xử lý tài nguyên.

### 9.2. Một bài thử với điều kiện rõ ràng

| Bước | Tác động | Quan sát bắt buộc |
|---|---|---|
| 1 | Bật chế độ máy bay, mở ứng dụng, tạo biểu mẫu X | Form X xuất hiện cục bộ, có trạng thái chờ |
| 2 | Đưa app ra nền, sau đó kết thúc tiến trình theo kịch bản đã định | Không giả định bộ nhớ RAM còn tồn tại |
| 3 | Mở app trở lại khi vẫn ngoại tuyến | Form X và thao tác outbox vẫn còn, không phải tạo lại |
| 4 | Bật mạng, cấu hình server ghi thành công nhưng không trả ACK | Client giữ trạng thái có thể gửi lại |
| 5 | Kích hoạt lần đồng bộ tiếp theo khi điều kiện cho phép | Cùng operation ID được gửi lại; server chỉ có một bản ghi X |
| 6 | Xem kết quả trên server và client | Dữ liệu nhất quán, outbox hoàn tất, không có duplicate |

Chạy riêng biến thể "người dùng chủ động buộc dừng" và "hệ thống thu hồi tiến trình". Hai hành vi này không đồng nhất; tài liệu kết quả phải ghi chi tiết cách kích hoạt và giới hạn của từng phép thử.

### 9.3. Ví dụ ghi một lần thử

```json
{
  "testId": "OFFLINE-ACK-LOSS-01",
  "run": 12,
  "platform": "ios",
  "osVersion": "<ghi phiên bản thực tế>",
  "device": "<ghi model thực tế>",
  "buildId": "<ghi build thực tế>",
  "scenario": "server-commits-response-dropped",
  "expectedServerRecords": 1,
  "actualServerRecords": 1,
  "localRecordPresent": true,
  "outboxState": "acknowledged",
  "result": "PASS"
}
```

Đoạn JSON là **mẫu cấu trúc bản ghi**, không phải kết quả đã chạy. Trong thực tế cần ghi phiên bản, mã build và thời điểm thật; không ghi token, nội dung biểu mẫu cá nhân hoặc tọa độ thật. Giữ liên kết giữa test ID, giả thuyết H1–H4 và file chứng cứ.

## 10. Đưa bằng chứng thành quyết định lựa chọn công nghệ

### 10.1. Cổng chặn đi trước bảng chấm điểm

Thứ tự ra quyết định:

1. Phương án có đáp ứng **mọi yêu cầu bắt buộc** đã kiểm chứng không?
2. Có rủi ro chưa kiểm chứng nào mà nếu sai sẽ khiến dự án không thể triển khai không?
3. Phương án còn lại khác nhau thế nào về chi phí triển khai, khả năng gỡ lỗi, phụ thuộc, năng lực nhóm và bảo trì?
4. Quyết định có điều kiện áp dụng và trường hợp cần mở PoC mới không?

Sau khi vượt cổng chặn, có thể dùng điểm có trọng số để so sánh. Chẳng hạn, nhóm thống nhất chất lượng kỹ thuật 30%, công bảo trì 25%, công tích hợp SDK 20%, năng lực đội 15%, thời gian đưa tính năng ra thử nghiệm 10%. Cho điểm 1–5 theo **quy tắc định nghĩa trước** rồi tính:

```text
Điểm tổng = 0,30 × điểm kỹ thuật
          + 0,25 × điểm bảo trì
          + 0,20 × điểm tích hợp
          + 0,15 × điểm năng lực nhóm
          + 0,10 × điểm thời gian
```

Ví dụ nếu một phương án có các điểm tương ứng 5, 4, 3, 4, 3 thì điểm tổng là **4,0/5**. Đây là minh họa phép tính theo giả định, không phải kết quả xếp hạng Flutter/React Native/native. **Điểm tổng không được dùng để bù cho việc thất bại ở yêu cầu cổng chặn**.

### 10.2. Mẫu quyết định kiến trúc (*Architecture Decision Record*, ADR)

```text
ADR: Chọn giải pháp cho lưu trữ và đồng bộ ngoại tuyến FieldNote
Ngày / chủ sở hữu: ...
Trạng thái: đề xuất | chấp nhận | cần thêm bằng chứng | hủy

Bối cảnh:
  Android + iOS; tạo biểu mẫu ngoại tuyến là yêu cầu bắt buộc.

Phương án:
  A: ...
  B: ...

Giả thuyết / cổng chặn:
  H1: ...
  H2: ...

Bằng chứng:
  Kịch bản, build ID, thiết bị/OS, số lượt, bảng số đo, lỗi đã tái hiện.

Quyết định:
  Chọn / chưa chọn phương án ... vì ...

Giới hạn:
  Chưa thử tải ảnh lớn; chưa có dữ liệu về chạy nền lâu dài trên toàn bộ máy.

Điều kiện xem xét lại:
  Thay đổi min OS, plugin/SDK, nhu cầu truy cập ngoại vi hoặc yêu cầu SLA.

Việc tiếp theo:
  Owner ..., công việc ..., tiêu chí hoàn tất ...
```

ADR giúp nhóm phân biệt **bằng chứng đã thu được** với **niềm tin đang giả định**. Đừng ghi "đã được kiểm chứng trên cả Android và iOS" nếu mới chạy mô phỏng iOS hoặc thử ở một phiên bản OS.

## 11. Cách nhận biết một PoC không đáng tin

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Viết demo lớn nhưng không có giả thuyết | Tốn công mà không giải quyết bất định chính | Viết câu hỏi kỹ thuật, điều kiện và ngưỡng trước khi code |
| Chỉ thử trên simulator/emulator | Không phản ánh đầy đủ hiệu năng, quyền, radio, pin và hành vi máy thật | Bổ sung thiết bị thật đại diện với kịch bản có rủi ro |
| Đo bản debug rồi kết luận hiệu năng release | Chênh lệch cấu hình gây sai số lớn | Đo bản dựng đại diện phát hành, ghi cấu hình |
| Test đồng bộ khi mạng luôn tốt | Không kiểm chứng gửi lặp, mất ACK và ngoại tuyến | Cố ý tiêm lỗi mạng và so sánh dữ liệu client/server |
| Dùng timer foreground thay tác vụ nền của OS | Che mất giới hạn thực thi nền | Dùng cơ chế lịch chạy thực sự và ghi độ trễ quan sát |
| Chỉ thử khi quyền đã cấp | Bỏ qua phần lớn luồng lỗi thực tế | Thử chưa cấp, từ chối và thu hồi quyền |
| Đổi ngưỡng sau khi nhìn kết quả | Kết luận trở nên thiên lệch | Khóa tiêu chí trước khi chạy; ghi lý do nếu thay yêu cầu |
| So sánh hai stack với chức năng khác nhau | Chênh lệch thời gian không còn ý nghĩa | Cùng hợp đồng, dataset, thiết bị và điều kiện |
| Không lưu phiên bản plugin/OS | Không thể tái hiện hoặc đánh giá tác động nâng cấp | Ghi commit, build, SDK, plugin, thiết bị, OS |
| Chỉ báo "thành công" mà không nêu giới hạn | Lãnh đạo dễ hiểu thành đã loại hết rủi ro | Báo PASS/FAIL/INCONCLUSIVE cùng phạm vi áp dụng |

## 12. Bài tập áp dụng và tự đối chiếu

### Đề bài

Một nhóm phát triển ứng dụng quản lý kiểm kê cho Android/iOS đang cân nhắc **phương án native** và **một framework đa nền tảng**. Ứng dụng phải quét mã bằng camera, lưu 200 phiếu kiểm kê ngoại tuyến, sau đó đồng bộ khi có mạng. Người dùng có thể từ chối quyền camera nhưng vẫn cần nhập mã thủ công. Khách hàng đề nghị "mọi phiếu phải được gửi lên server trong vòng 3 phút ngay cả khi app đã bị buộc dừng".

Hãy tự thiết kế PoC trước khi viết ứng dụng:

1. Chỉ ra ít nhất **ba giả định rủi ro cao** và nêu hệ quả nếu mỗi giả định sai.
2. Phân biệt yêu cầu nào là **cổng chặn**, yêu cầu nào có thể điều chỉnh vì giới hạn OS.
3. Viết **hai giả thuyết có điều kiện đo và ngưỡng**, trong đó có một giả thuyết về dữ liệu ngoại tuyến.
4. Vẽ lát cắt tối thiểu của PoC và nêu phần có thể bỏ khỏi thử nghiệm.
5. Đề xuất **ít nhất bốn kịch bản thử**, có thử nghiệm trên cả Android và iOS và một kịch bản từ chối quyền camera.
6. Xác định bằng chứng cần ghi và ba kết luận khả dĩ: **chọn công nghệ, đổi yêu cầu, chưa đủ bằng chứng**.

### Gợi ý tự đối chiếu

- Rủi ro camera: plugin có cung cấp API, xử lý vòng đời và trạng thái bị từ chối quyền tốt trên các phiên bản OS được hỗ trợ hay không? Nếu không, thử bridge/native hoặc thay phương án.
- Rủi ro offline: việc lưu 200 phiếu và outbox có chịu được đóng/mở ứng dụng, đầy bộ nhớ hoặc lỗi ghi? Hệ thống có bảo đảm không mất và không tạo duplicate khi gửi lại?
- Rủi ro chạy nền: lời hứa **tự động hoàn tất trong 3 phút sau khi người dùng buộc dừng** có thể không được nền tảng bảo đảm. Cần thương lượng yêu cầu vận hành thực tế, tách thời gian đồng bộ khi app mở khỏi lịch chạy nền *best effort*.
- Lát cắt phù hợp có màn hình quét/nhập mã, cơ sở dữ liệu, outbox, API thử mô phỏng timeout/mất ACK và các API camera/quyền thật; không cần quản lý kho đầy đủ.
- Kịch bản tối thiểu: camera cấp quyền; camera từ chối và nhập mã thủ công; 200 phiếu tạo offline rồi khởi động lại; server xử lý nhưng mất ACK và client gửi lại; quan sát chạy nền riêng trên từng hệ.
- Bằng chứng cần ghi: mã build, OS/thiết bị, phiên bản plugin, số phiếu cục bộ/server, số bản ghi trùng, trạng thái quyền, độ trễ, lỗi tái hiện và giới hạn kiểm thử.

Một PoC được thiết kế tốt là PoC **có thể thất bại một cách hữu ích**: bằng chứng chỉ ra phương án nào không đáp ứng yêu cầu, điều kiện nào cần điều chỉnh và đầu tư tiếp theo có đáng thực hiện hay không.
