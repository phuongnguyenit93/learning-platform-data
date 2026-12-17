# Lập ma trận quyết định với tiêu chí, trọng số và bằng chứng

**Chương: Lựa chọn công nghệ** · **Phạm vi: Phát triển ứng dụng di động Android và iOS**

Khi phải chọn công nghệ cho ứng dụng di động, câu hỏi “Native, Flutter, React Native hay Kotlin Multiplatform tốt hơn?” quá rộng để có câu trả lời đúng. Một dự án cần truy cập sâu SDK gốc, quản lý quyền, lưu trữ ngoại tuyến và đồng bộ khi chạy nền có ưu tiên khác với một ứng dụng trình bày danh mục sản phẩm đơn giản. Nhóm cần quyết định dựa trên **yêu cầu cụ thể, mức quan trọng của từng yêu cầu và bằng chứng kiểm chứng được**.

**Ma trận quyết định có trọng số** (*weighted decision matrix*) là bảng biến một lựa chọn nhiều chiều thành quy trình có thể giải thích, kiểm tra, phản biện và cập nhật. Điểm tổng hỗ trợ ra quyết định; nó không thay thế các điều kiện bắt buộc, thử nghiệm trên thiết bị hoặc trách nhiệm của người phê duyệt.

## 1. Tách câu hỏi quyết định khỏi sở thích công nghệ

Trước khi mở bảng tính, viết một **tuyên bố quyết định** gồm:

| Thành phần | Câu hỏi cần chốt | Ví dụ cho ứng dụng di động |
| --- | --- | --- |
| Quyết định | Chọn điều gì, ở cấp độ nào? | Kiến trúc và công nghệ cho ứng dụng Android/iOS mới trong 24 tháng đầu. |
| Phạm vi | Bao gồm và không bao gồm gì? | UI, logic nghiệp vụ, lưu trữ, tích hợp hệ điều hành, kiểm thử và phát hành; API máy chủ đã có. |
| Ràng buộc | Điều gì bắt buộc đạt? | Chạy trên cả Android và iOS, hoạt động ngoại tuyến, lưu dữ liệu trước khi đồng bộ, xử lý quyền đúng chính sách. |
| Ưu tiên | Những mục tiêu nào có thể đánh đổi? | Chất lượng tích hợp SDK gốc, độ tin cậy nền, tốc độ đưa MVP ra thị trường, chi phí 24 tháng. |
| Phương án | Các lựa chọn có phạm vi tương đương không? | Native riêng cho mỗi hệ điều hành; Flutter; React Native; Kotlin Multiplatform chia sẻ logic với UI native. |
| Người quyết định | Ai chịu trách nhiệm kết luận? | Tech lead cùng product owner; security, QA và vận hành cung cấp bằng chứng. |
| Thời hạn và điều kiện xem lại | Khi nào kết luận cần được cập nhật? | Trước khi bắt đầu phát triển sản phẩm; xem lại nếu yêu cầu, nhân sự hoặc SDK thay đổi đáng kể. |

**Không nên đưa “dùng Flutter”, “dùng Kotlin” hoặc “công nghệ phổ biến” thành mục tiêu nghiệp vụ.** Đây thường là phương án hoặc tín hiệu phụ. Mục tiêu cần đo được như “mất tối đa một bản nháp trong tình huống đã quy định”, “hoàn thành quy trình thanh toán với hỗ trợ trợ năng” hay “có bản beta trên hai nền tảng trước hạn”.

### 1.1. Xác định các phương án ở cùng mức so sánh

| Mã | Phương án | Ranh giới chia sẻ mã và trách nhiệm nền tảng |
| --- | --- | --- |
| **N** | **Native riêng:** Kotlin/Jetpack Compose (Android) và Swift/SwiftUI (iOS) | Hai ứng dụng giao diện và logic chủ yếu độc lập; tích hợp API, vòng đời, quyền và tác vụ nền bằng SDK gốc. |
| **F** | **Flutter** | Phần lớn UI/logic bằng Dart; phần cần SDK riêng có thể dùng plugin, FFI hoặc mã nền tảng thông qua cơ chế interop. |
| **R** | **React Native** | Chia sẻ UI/logic JavaScript hoặc TypeScript; phân nhánh theo nền tảng và dùng native modules/components khi cần. |
| **K** | **Kotlin Multiplatform (KMP), chỉ chia sẻ logic** | Chia sẻ domain/network/data bằng Kotlin; UI Android và iOS vẫn xây bằng công nghệ native của từng nền tảng. |

**Định nghĩa “K” là quan trọng:** Kotlin Multiplatform còn có lựa chọn chia sẻ UI bằng Compose Multiplatform, nhưng đó là **một phương án kiến trúc khác**, cần thêm dòng riêng nếu thực sự nằm trong phạm vi. Tương tự, một ứng dụng WebView/PWA có thể là phương án khác nếu yêu cầu sản phẩm cho phép. Không nhập nhằng giữa **chia sẻ logic** và **chia sẻ toàn bộ UI** khi chấm điểm.

Khả năng gọi API gốc **không phải đặc quyền tuyệt đối của ứng dụng Native**: Flutter và React Native vẫn có cơ chế tích hợp mã native; KMP cũng cho phép viết mã riêng theo nền tảng. Điều cần đo là **chi phí tích hợp, chất lượng hỗ trợ, khả năng bảo trì và bằng chứng hoạt động trên thiết bị**, bên cạnh việc API có thể truy cập hay không.

## 2. Quy trình quyết định: cổng bắt buộc trước, chấm điểm sau

```mermaid
flowchart TD
    A["Chốt câu hỏi, phạm vi, các phương án"] --> B["Liệt kê điều kiện bắt buộc"]
    B --> C{"Qua cổng khả thi?"}
    C -->|"Không"| X["Loại / thử phương án khắc phục"]
    C -->|"Có"| D["Chọn tiêu chí và trọng số"]
    D --> E["Thu bằng chứng cùng kịch bản thử"]
    E --> F["Chấm 1–5 theo rubric"]
    F --> G["Tính điểm và độ nhạy"]
    G --> H{"Bằng chứng đủ tin cậy?"}
    H -->|"Chưa"| E
    H -->|"Rồi"| I["ADR: quyết định, điều kiện và kế hoạch kiểm chứng"]
```

Một phương án có điểm cao vẫn **không hợp lệ nếu không vượt điều kiện bắt buộc** (*must-have*, *gate*, *veto*). Ví dụ, hợp đồng yêu cầu một SDK đặc thù được nhà cung cấp hỗ trợ chính thức trên cả hai hệ điều hành: nếu một phương án không thể tích hợp trong phạm vi hỗ trợ chấp nhận được, nó có thể bị loại trước khi tổng hợp điểm. Đừng dùng điểm cao ở mục “chi phí” để bù cho việc thiếu yêu cầu bảo mật bắt buộc.

### 2.1. Cổng khả thi mẫu cho dự án Android/iOS

- **G1 – Khả năng phát hành:** tạo được bản dựng cài đặt và ký phù hợp trên cả Android lẫn iOS, đáp ứng chính sách phân phối có liên quan.
- **G2 – Nghiệp vụ ngoại tuyến:** tạo, sửa và lưu bản nháp không có mạng; sau khi khởi động lại không mất dữ liệu đã xác nhận lưu.
- **G3 – Quyền và SDK:** luồng xin/từ chối/cấp lại quyền camera/vị trí vận hành đúng trên các phiên bản OS mục tiêu; có kế hoạch xử lý quyền hạn chế.
- **G4 – Công việc nền:** thực hiện được kịch bản **có cơ hội đồng bộ khi mạng trở lại**, với cơ chế lập lịch phù hợp, retry và chống lặp. Không đặt điều kiện “OS phải chạy chính xác lúc 08:00” khi nền tảng không bảo đảm.
- **G5 – An toàn dữ liệu:** thông tin nhạy cảm được lưu và truyền theo yêu cầu bảo mật của dự án, kể cả trường hợp mất thiết bị, đăng xuất hoặc thu hồi quyền.
- **G6 – Năng lực vận hành:** nhóm có phương án kiểm thử, gỡ lỗi lỗi native và phát hành bản sửa lỗi trên cả hai nền tảng.

**Trạng thái gate:** `PASS` (đã thử và đạt), `FAIL` (không đạt), `UNKNOWN` (chưa có đủ bằng chứng), cùng người xác nhận và đường dẫn phép thử. `UNKNOWN` **không được tự động coi là PASS**. Khi phương án FAIL, ghi rõ lý do và điều kiện có thể mở lại đánh giá; khi chưa rõ, làm PoC trước khi chấm điểm.

## 3. Chọn tiêu chí đánh giá theo kết quả mong muốn

Tiêu chí cần **liên quan đến yêu cầu, có cách đo và ít trùng lặp**. Nếu “hiệu năng”, “độ mượt” và “FPS” đều chấm từ cùng một phép đo, ta đang đếm một lợi ích ba lần. Nếu “tốc độ ra MVP” đã bao gồm toàn bộ chi phí nhân công triển khai, cần định nghĩa “chi phí sở hữu” theo **toàn bộ vòng đời** để tránh chấm lặp lợi ích một cách tùy tiện.

Ví dụ bảy tiêu chí cho module phát triển ứng dụng Android/iOS:

| Mã | Tiêu chí | Điểm cao có nghĩa gì? | Bằng chứng đo được |
| --- | --- | --- | --- |
| **C1** | Tích hợp SDK gốc và quyền truy cập | Cài đặt, cập nhật và gỡ lỗi tương tác camera/vị trí/thông báo/OS dễ, ít lớp tích hợp khó duy trì. | Demo trên thiết bị thật; số đoạn mã riêng cho nền tảng; tình huống từ chối/cấp lại quyền. |
| **C2** | Độ tin cậy lưu trữ ngoại tuyến và tác vụ nền | Bản nháp không mất sau process death; công việc retry đúng và không gửi trùng. | Bộ thử offline → online, app bị hệ thống kết thúc, khởi động lại, gián đoạn mạng, kiểm tra idempotency. |
| **C3** | UX và khả năng tiếp cận | Trải nghiệm nhất quán với từng OS, hỗ trợ screen reader, cỡ chữ lớn, điều hướng và thiết bị yếu. | Kịch bản UX/QA trên Android+iOS; thời gian phản hồi và lỗi trợ năng. |
| **C4** | Thời gian làm MVP | Đạt phạm vi chốt với thời gian thực tế ngắn hơn, kể cả tích hợp native và kiểm thử. | Ước lượng từ nhiệm vụ WBS, lịch PoC và năng suất team; không chỉ tốc độ dựng màn hình demo. |
| **C5** | Kiểm thử và phát hành | Build, test, ký, beta release và chẩn đoán lỗi lặp lại được. | CI pipeline chạy thử; bản beta cài thực tế; tỷ lệ bước tự động hóa. |
| **C6** | Tổng chi phí sở hữu (TCO) | Chi phí phát triển, vận hành, nâng cấp SDK/framework và sửa lỗi trong 24 tháng thấp hơn. | Ước tính ngày công, hạ tầng CI/macOS, phí công cụ, bảo trì tích hợp và rủi ro nâng cấp. |
| **C7** | Khả năng duy trì với đội ngũ | Người hiện có có thể code review, sửa lỗi native và bàn giao, ít rủi ro phụ thuộc một cá nhân. | Ma trận năng lực, thử nghiệm làm việc thực tế, kế hoạch tuyển/đào tạo và người backup. |

Định nghĩa ranh giới cho từng tiêu chí:

- **C1** xét **chi phí và rủi ro truy cập API hệ điều hành**, không chấm lại tỷ lệ đồng bộ thành công thuộc **C2**.
- **C3** xét **chất lượng UX/trợ năng**, không gộp thời gian phát triển UI vốn thuộc **C4**.
- **C4** chỉ xét **thời gian đến mốc MVP**, trong khi **C6** xét **chi phí trong 24 tháng**, bao gồm bảo trì sau phát hành; cần công khai phần ngày công xuất hiện ở cả hai dự báo nếu có.
- **C7** xét **năng lực và rủi ro tổ chức**, không đơn giản lặp lại thời gian hoặc tiền đã tính ở C4/C6.

Dự án khác có thể cần thêm tiêu chí hiệu năng khởi động, pin, kích thước app, yêu cầu Web, tính chủ quyền dữ liệu, khả năng thuê nhân sự, giấy phép, yêu cầu accessibility đặc biệt hoặc khóa nhà cung cấp. Chỉ đưa thêm khi chúng thực sự có ý nghĩa đối với quyết định.

## 4. Chốt trọng số trước khi nhìn bảng điểm

Trọng số biểu diễn **mức quan trọng tương đối** đối với *dự án này*, không phải độ mạnh tuyệt đối của công nghệ. Một cách làm thực tế:

1. Product owner, tech lead, QA, bảo mật và vận hành xác nhận tiêu chí cùng ràng buộc.
2. Mỗi bên xếp ưu tiên theo kịch bản rủi ro: “Nếu buộc hy sinh một mục tiêu, nên hy sinh mục tiêu nào?”.
3. Chốt trọng số và ghi lý do; **tổng bằng 100%**.
4. Khóa phiên bản trọng số trước khi nhập điểm công nghệ; mọi chỉnh sửa sau đó phải có lý do, người phê duyệt và bản tính mới.

**Bộ trọng số minh họa cho ứng dụng khảo sát hiện trường:**

| Tiêu chí | Trọng số | Vì sao ưu tiên như vậy? |
| --- | ---: | --- |
| C1. SDK/permission | 20% | Phụ thuộc camera, vị trí và tương tác với OS. |
| C2. Offline/background | 20% | Mất bản nháp làm gián đoạn nghiệp vụ và mất lòng tin. |
| C3. UX/accessibility | 15% | Nhân viên sử dụng liên tục trên thiết bị đa dạng. |
| C4. Tiến độ MVP | 15% | Có cam kết phát hành bản đầu theo lịch. |
| C5. QA/release | 10% | Cần kiểm thử và phát hành trên hai store ổn định. |
| C6. TCO 24 tháng | 10% | Cần dự kiến chi phí thay đổi và bảo trì. |
| C7. Team fit | 10% | Đội hiện tại ít người, phải có phương án bàn giao. |
| **Tổng** | **100%** | **Đúng điều kiện chuẩn hóa.** |

Trọng số không nên là “ý kiến trung bình” khi hai bên hiểu tiêu chí khác nhau. Hãy làm rõ định nghĩa và có thể giữ **hai bộ trọng số theo hai kịch bản nghiệp vụ khác nhau**, thay vì tạo ra một con số có vẻ khách quan nhưng không ai thật sự chấp nhận.

## 5. Thu thập bằng chứng: điểm số cần truy nguyên được

Một URL giới thiệu tính năng cho biết công nghệ **có cơ chế hỗ trợ**; nó chưa chứng minh cơ chế đó **đáp ứng yêu cầu ứng dụng của nhóm trên thiết bị mục tiêu**. Ví dụ, tài liệu của nền tảng cho biết Android có cách lập lịch công việc nền hoặc iOS có `BGTaskScheduler`, nhưng không thể suy ra OS đảm bảo chạy ở thời điểm cố định.

Phân cấp bằng chứng thực hành:

| Cấp | Loại bằng chứng | Có thể dùng để kết luận gì? |
| --- | --- | --- |
| **E0 – Ý kiến/chưa xác minh** | Cảm nhận, thảo luận không kiểm chứng, demo do nhóm khác kể lại. | Chỉ dùng tạo giả thuyết; **không được coi là kết quả đo**. |
| **E1 – Tài liệu chính thức** | API reference, giới hạn OS, tài liệu SDK/framework, chính sách phân phối. | Xác định hỗ trợ, ràng buộc và đường triển khai; chưa chứng minh chất lượng dự án cụ thể. |
| **E2 – PoC/đo trên thiết bị mục tiêu** | Bản chạy thử cùng yêu cầu, cùng thiết bị/OS và cùng bộ test. | So sánh khả năng thực hiện và chi phí tích hợp thực tế; cần ghi cả lỗi còn tồn tại. |
| **E3 – Dữ liệu vận hành tương đương** | Tỷ lệ lỗi, thời gian sửa, chi phí từ ứng dụng có độ phức tạp tương tự. | Ước lượng rủi ro dài hạn; phải kiểm tra mức tương đồng về team và sản phẩm. |

Một bản ghi bằng chứng nên có đủ các trường:

```yaml
evidenceId: EV-02
criterion: C2
requirement: "Bản nháp giữ nguyên qua process death; job retry khi có mạng"
alternatives: ["N", "F", "R", "K"]
sourceType: "E2 - proof of concept"
method: "12 bài thử như nhau, gồm 6 bài bắt buộc"
environment: "Android/iOS theo danh sách thiết bị và phiên bản OS của dự án"
rawResults: "Đường dẫn test run, log đã ẩn thông tin nhạy cảm, video và lỗi mở"
owner: "QA lead"
observedAt: "Ngày chạy thử"
limitations: "Mẫu nhỏ; chưa xác nhận mọi tình huống battery optimization"
confidence: "Trung bình"
nextAction: "Lặp lại trên thiết bị cấu hình thấp và phiên bản OS cũ nhất hỗ trợ"
```

Nên gắn **mỗi điểm `score(alternative, criterion)` với ID bằng chứng**. Ghi rõ phiên bản SDK, framework, thư viện, thiết bị, OS, mạng, cấu hình pin và số lần lặp; cùng một demo chạy trên flagship Android không đủ để kết luận ứng dụng sẽ chạy tốt trên iPhone đời thấp. Nếu bằng chứng có xung đột, giữ cả hai và giải thích nguyên nhân có thể.

Một số nguồn E1 hữu ích khi khảo sát:

- [Android Developers – Background tasks overview](https://developer.android.com/develop/background-work/background-tasks): lựa chọn cơ chế xử lý nền trên Android.
- [Apple Developer – Background Tasks](https://developer.apple.com/documentation/backgroundtasks): điều phối công việc nền trên iOS.
- [Flutter – Write platform-specific code with platform channels](https://docs.flutter.dev/platform-integration/platform-channels): đường tích hợp mã nền tảng từ Flutter.
- [React Native – Platform-Specific Code](https://reactnative.dev/docs/platform-specific-code): cách tách triển khai theo Android/iOS.
- [React Native – Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction): cách tích hợp native platform code.
- [Kotlin Multiplatform – Share code between platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms): phạm vi và cách chia sẻ mã giữa các nền tảng.

Các liên kết này giúp xác nhận **cơ chế**, không được dùng để tự gán sẵn điểm 5 cho bất kỳ công nghệ nào.

## 6. Chuẩn hóa thang điểm trước khi chấm

Chọn thang **1–5, càng cao càng tốt** cho mọi tiêu chí; riêng số đo “tuần” và “đồng” vốn càng thấp càng tốt phải **được chuyển về thang 1–5**. Không cộng trực tiếp số tuần với số lỗi hoặc tỷ lệ phần trăm.

| Điểm | Ý nghĩa chung |
| ---: | --- |
| **5** | Đáp ứng rất tốt yêu cầu với bằng chứng mạnh; rủi ro còn lại nhỏ. |
| **4** | Đáp ứng tốt; còn ít tích hợp/thử nghiệm/bảo trì chấp nhận được. |
| **3** | Đạt yêu cầu cơ bản; còn việc bổ sung hoặc rủi ro đáng theo dõi. |
| **2** | Đạt một phần; nhiều công sức bổ sung hoặc độ bất định cao. |
| **1** | Rất bất lợi ở tiêu chí này; nếu vi phạm điều kiện bắt buộc thì phải **FAIL gate** thay vì cho điểm để bù trừ. |

Các từ “tốt”, “ít” và “nhiều” phải được **neo bằng số đo hoặc tiêu chí kỹ thuật** trước khi đánh giá. Ví dụ quy định riêng cho bài tập dưới đây:

- **C2 – 12 tình huống offline/background:** điểm 5 nếu đạt 12/12; điểm 4 nếu đạt 11/12; điểm 3 nếu đạt 10/12; kết quả thấp hơn phải được phân tích riêng. **6/6 bài bắt buộc vẫn phải đạt ở mọi trường hợp**, nếu không là FAIL gate.
- **C3 – 10 nhiệm vụ UX/accessibility:** điểm 5 cho 10/10, điểm 4 cho 9/10; các lỗi chặn người dùng hoàn thành nhiệm vụ bắt buộc làm gate không đạt bất kể tổng.
- **C4 – Dự báo MVP:** `≤ 10` tuần → 5; 11–12 tuần → 4; 13–14 tuần → 3; 15–16 tuần → 2; `> 16` tuần → 1. Các ngưỡng này được dựng **riêng cho bài tập**, không phải quy luật ngành.
- **C6 – Dự báo TCO 24 tháng:** `< 2,2` tỷ đồng → 5; 2,2 đến dưới 2,7 tỷ → 4; 2,7 đến dưới 3,2 tỷ → 3; 3,2 đến 3,8 tỷ → 2; trên 3,8 tỷ → 1. Cần thống nhất giá năm, phạm vi bảo trì và giả định chi phí.
- **C1, C5, C7:** dùng rubric ký xác nhận của nhóm, ví dụ tính trực tiếp của SDK và chi phí glue code (C1), mức tự động hóa pipeline cùng khả năng chẩn đoán (C5), bài làm thực tế/độ phủ người có thể bảo trì (C7).

Khi không có bằng chứng, sử dụng trạng thái **`UNKNOWN`** và lập hành động thu thập. Không tự điền “3 điểm cho trung lập”: đó là biến thiếu dữ liệu thành kết luận trung bình. Chỉ tính bảng chốt sau khi các ô cần thiết có điểm và bằng chứng đủ chất lượng.

## 7. Ví dụ trọn vẹn: chọn công nghệ cho ứng dụng khảo sát hiện trường

> **Toàn bộ số liệu PoC, thời gian, chi phí và điểm số từ đây đến hết phần phân tích độ nhạy là GIẢ ĐỊNH nhằm dạy cách lập ma trận.** Chúng không phải benchmark thực tế và không phải nhận định khách quan rằng Native/Flutter/React Native/KMP có thứ hạng cố định.

### 7.1. Bối cảnh và cổng của bài tập

Một nhóm 6 kỹ sư cần triển khai ứng dụng khảo sát hiện trường chạy trên Android/iOS. Chức năng gồm đăng nhập, lưu phiếu khảo sát kèm ảnh và vị trí, làm việc ngoại tuyến, đẩy dữ liệu lên máy chủ khi có mạng, hỗ trợ screen reader và phát hành bản beta cho nhân viên. Sản phẩm cần bản MVP trong **không quá 18 tuần**; mục tiêu tổng chi phí sở hữu được theo dõi trong **24 tháng**.

Nhóm có kinh nghiệm không đồng đều: TypeScript/React phổ biến, một số người biết Flutter, số người có chuyên môn Android và iOS gốc ít hơn; không ai từng vận hành KMP production. Đội có thể viết mô-đun native khi cần. Trong PoC giả định, **cả bốn lựa chọn đã đạt sáu bài thử bắt buộc G1–G6**, dù chất lượng và chi phí triển khai khác nhau.

### 7.2. Sổ bằng chứng giả định

| Mã | Nội dung kiểm chứng giả định | N | F | R | K | Hạn chế và độ tin cậy |
| --- | --- | --- | --- | --- | --- | --- |
| **EV-01 (C1)** | Demo camera/vị trí/quyền trên hai OS; đánh giá số lớp tích hợp native phải duy trì | API trực tiếp, ít glue | Có phần plugin/platform code | Có native module | UI native, tích hợp trực tiếp | E2; mới thử các quyền phổ biến. |
| **EV-02 (C2)** | 12 bài thử offline, process death, retry; **6/6 bắt buộc đạt ở cả bốn** | 12/12 | 10/12 | 10/12 | 11/12 | E2; chưa bao trùm mọi thiết bị/pin. |
| **EV-03 (C3)** | 10 kịch bản thao tác/trợ năng trên hai OS | 10/10 | 9/10 | 9/10 | 10/10 | E2; nhóm người dùng thử còn nhỏ. |
| **EV-04 (C4)** | Dự báo hoàn thành MVP tính cả tích hợp và kiểm thử | 16 tuần | 10 tuần | 11 tuần | 13 tuần | Ước lượng từ WBS; khoảng bất định chưa loại bỏ. |
| **EV-05 (C5)** | Bốn hạng mục tự động hóa CI/release | 4/4 | 4/4 | 3/4 | 3/4 | Bản beta ký và cài được; một số bước còn làm tay. |
| **EV-06 (C6)** | Dự báo TCO gồm phát triển, bảo trì, CI/tooling, nâng cấp trong 24 tháng | 3,6 tỷ đồng | 2,4 tỷ đồng | 2,5 tỷ đồng | 3,0 tỷ đồng | Giả định năng lực team và phạm vi sản phẩm; cần làm ±25% khi khảo sát thật. |
| **EV-07 (C7)** | Bài tập sửa bug, review và bàn giao thử | Trung bình | Khá | Rất phù hợp | Cần học thêm | E2; đánh giá theo team này, không áp dụng phổ quát. |

Sổ bằng chứng thực tế phải có liên kết file kết quả, người đo, ngày giờ, thiết bị, độ lệch và bug còn mở. Bảng trên rút gọn chỉ để minh họa mối quan hệ giữa **dữ kiện → điểm**, không thay thế bằng chứng gốc. Chấm **C1=3** cho Flutter/React Native ở ví dụ này vì khối lượng tích hợp phải duy trì *đã xuất hiện trong PoC giả định*, **không phải** vì hai framework không truy cập được API gốc. Điểm C7 là của **đội ngũ cụ thể**, không phải xếp hạng mức khó học cố hữu của ngôn ngữ.

### 7.3. Ma trận điểm có trọng số

Áp dụng rubric đã chốt và mã bằng chứng ở phần trên:

| Tiêu chí (bằng chứng) | Trọng số (%) | **N – Native** | **F – Flutter** | **R – React Native** | **K – KMP logic + native UI** |
| --- | ---: | ---: | ---: | ---: | ---: |
| C1 – SDK/permission (EV-01) | 20 | 5 | 3 | 3 | 5 |
| C2 – Offline/background (EV-02) | 20 | 5 | 3 | 3 | 4 |
| C3 – UX/accessibility (EV-03) | 15 | 5 | 4 | 4 | 5 |
| C4 – Tiến độ MVP (EV-04) | 15 | 2 | 5 | 4 | 3 |
| C5 – QA/release (EV-05) | 10 | 4 | 4 | 3 | 3 |
| C6 – TCO 24 tháng (EV-06) | 10 | 2 | 4 | 4 | 3 |
| C7 – Team fit (EV-07) | 10 | 3 | 4 | 5 | 2 |
| **Tổng trọng số** | **100** | | | | |
| **Điểm quy đổi (1–5)** | | **3,95** | **3,75** | **3,60** | **3,80** |
| **Quy đổi sang thang 100** | | **79** | **75** | **72** | **76** |
| **Xếp theo điểm cơ sở** | | **1** | **3** | **4** | **2** |

**Công thức** cho phương án `a`, với `w_i` là trọng số nguyên theo phần trăm và `s_{ia}` là điểm 1–5:

\[
S_a = \frac{\sum_{i=1}^{n} w_i s_{ia}}{100},
\qquad
\sum_{i=1}^{n} w_i = 100,
\qquad
\mathrm{Score100}_a = 20 S_a.
\]

Cụ thể với Native:

\[
S_N =
\frac{20(5)+20(5)+15(5)+15(2)+10(4)+10(2)+10(3)}{100}
=\frac{395}{100}
=\mathbf{3{,}95}.
\]

Điểm Flutter là 3,75; React Native 3,60; KMP (logic chung, UI native) 3,80. Khoảng cách **Native – KMP chỉ 0,15 điểm** và **Native – Flutter là 0,20 điểm** trên thang 5. Các chênh lệch này cần được xem cùng chất lượng bằng chứng và sai số ước lượng, không được diễn giải thành Native “nhanh hơn/ổn hơn x%”.

### 7.4. Công thức trong bảng tính

Giả sử bảng tính có **cột B = trọng số nhập dưới dạng số 20, 15, 10** (không định dạng phần trăm), các cột **C–F = điểm các phương án**, và hàng 2–8 là bảy tiêu chí:

```text
B9: =SUM(B2:B8)                    // Phải bằng 100
C9: =SUMPRODUCT($B$2:$B$8,C2:C8)/100
D9: =SUMPRODUCT($B$2:$B$8,D2:D8)/100
E9: =SUMPRODUCT($B$2:$B$8,E2:E8)/100
F9: =SUMPRODUCT($B$2:$B$8,F2:F8)/100
C10: =C9*20                      // Điểm trên thang 100
```

Nếu nhập trọng số dưới dạng `20%` (ô có giá trị 0,2) thì công thức `SUMPRODUCT` **không chia 100**. Tùy dấu phân cách đối số và cài đặt locale, Excel/Sheets có thể yêu cầu dấu chấm phẩy thay dấu phẩy. Nên thêm Data Validation cho điểm chỉ nhận số nguyên 1–5; báo lỗi nếu tổng trọng số khác 100 hoặc có ô thiếu bằng chứng.

**Không áp dụng công thức cho phương án FAIL gate**: hiển thị “KHÔNG ĐỦ ĐIỀU KIỆN” thay vì một số điểm có thể bị hiểu nhầm là lựa chọn hợp lệ.

## 8. Phân tích độ nhạy: kết luận có đổi khi ưu tiên đổi?

Ma trận phản ánh **giả định**. Phân tích độ nhạy (*sensitivity analysis*) cho biết kết luận ổn định đến đâu khi trọng số hoặc dữ liệu thay đổi. Cần thử ít nhất một kịch bản hợp lý khác, không chỉ đổi trọng số tùy tiện để hợp thức hóa công nghệ mình thích.

### 8.1. Ưu tiên tốc độ MVP hơn mức thuận tiện tích hợp SDK

Giữ các tiêu chí khác như cũ; chuyển **10 điểm phần trăm từ C1 sang C4**: C1 từ 20% xuống 10%, C4 từ 15% lên 25%. Tổng vẫn bằng 100%.

| Phương án | Điểm cơ sở | Điểm khi ưu tiên tiến độ | Thứ hạng mới |
| --- | ---: | ---: | ---: |
| Native | 3,95 | 3,65 | 3 |
| Flutter | 3,75 | **3,95** | **1** |
| React Native | 3,60 | 3,70 | 2 |
| KMP logic + native UI | 3,80 | 3,60 | 4 |

Ví dụ này cho thấy Native đứng đầu ở bộ trọng số ban đầu, nhưng **Flutter đứng đầu khi ưu tiên tiến độ cao hơn**. Không có sự mâu thuẫn: nhóm đang tối ưu **hai mục tiêu khác nhau**.

### 8.2. Ưu tiên mạnh hơn cho offline và tác vụ nền

Chuyển **10 điểm phần trăm từ C4 sang C2**: C4 từ 15% còn 5%, C2 từ 20% lên 30%.

| Phương án | Điểm khi ưu tiên offline/background | Thứ hạng |
| --- | ---: | ---: |
| Native | **4,25** | **1** |
| KMP logic + native UI | 3,90 | 2 |
| Flutter | 3,55 | 3 |
| React Native | 3,50 | 4 |

Kết quả vẫn là **hệ quả của các điểm giả định EV-02**. Nếu thử nghiệm mới cho kết quả khác thì phải sửa điểm, tính lại và ghi lịch sử thay đổi.

### 8.3. Phân tích độ nhạy của chính bằng chứng

Bên cạnh trọng số, kiểm tra trường hợp:

- Dự báo MVP lệch **±2–4 tuần** làm thay đổi thang điểm C4 không?
- TCO lệch **±25%** làm thay đổi C6 bao nhiêu bậc?
- Kết quả offline 10/12 tăng lên 11/12 sau khi sửa lỗi có khiến F hoặc R đổi vị trí?
- Một bản cập nhật SDK/OS khiến một plugin dùng để truy cập API chưa tương thích thì gate C1/G3 có còn PASS không?
- Nếu chuyên gia iOS chính nghỉ, mức sẵn sàng của team cho N/K thay đổi đến đâu?

Làm **kịch bản tốt nhất, cơ sở, xấu nhất**; ưu tiên khảo sát những bất định có thể đảo ngược lựa chọn. Không cần gán “xác suất chính xác” khi dữ liệu chưa đủ.

## 9. Xử lý bất định, bằng chứng thiếu và rủi ro bị che bởi điểm tổng

Có bốn loại thông tin khác nhau cần giữ riêng:

| Loại | Cách trình bày | Ví dụ |
| --- | --- | --- |
| **Điểm đánh giá** | 1–5 theo rubric đã chốt | Flutter: 3 ở C2 từ kết quả giả định 10/12. |
| **Độ tin cậy bằng chứng** | Cao/trung bình/thấp và lý do | C2 mới thử 2 thiết bị nên chưa đủ đại diện. |
| **Mức quan trọng của tiêu chí** | Trọng số đã duyệt | C2 chiếm 20%. |
| **Điều kiện bắt buộc** | PASS/FAIL/UNKNOWN | Cả 6 bài offline bắt buộc phải qua. |

Đừng tự nhân điểm với “độ tin cậy 0,6” nếu chưa thống nhất ý nghĩa: cách đó có thể tạo thiên lệch khi bằng chứng yếu khiến phương án bị điểm thấp mà không phản ánh năng lực thật. Cách dễ giải trình hơn là đánh dấu **khoảng điểm ước lượng** (ví dụ 3–4), chọn phần cần thử thêm và tính các kịch bản cực trị.

**Rủi ro thường gặp cần ghi bên cạnh bảng:**

1. **Bù trừ sai:** phương án vi phạm yêu cầu bảo mật nhưng có điểm chi phí cao vẫn đứng đầu; khắc phục bằng gate.
2. **Chấm hai lần:** cùng hiện tượng “plugin khó bảo trì” bị trừ ở C1, C5, C6, C7 không có ranh giới rõ; khắc phục bằng định nghĩa tiêu chí và dữ liệu độc lập.
3. **Ngụy chính xác:** tổng 3,95 so với 3,80 nhưng dữ liệu chỉ là ước đoán cảm tính; khắc phục bằng báo cáo khoảng bất định.
4. **Thiên kiến nhóm:** người quen một framework vừa tự đặt trọng số vừa tự cho điểm; khắc phục bằng bằng chứng gắn ID, chấm độc lập và phản biện chéo.
5. **Công nghệ thay đổi:** SDK iOS/Android, quyền, store policy, framework và plugin có thể thay đổi; khắc phục bằng ngày kiểm chứng và điều kiện đánh giá lại.
6. **Sai ngữ cảnh thiết bị:** benchmark chỉ trên giả lập hoặc flagship; khắc phục bằng thiết bị/OS đại diện, mạng chập chờn và giới hạn pin thực.
7. **Nhầm năng lực nền tảng với năng lực framework:** Flutter/RN/KMP không xóa bỏ các ràng buộc của Android/iOS về quyền và công việc nền; khắc phục bằng PoC native integration đúng chính sách OS.

## 10. Thiết kế PoC tối thiểu để biến giả định thành bằng chứng

Một PoC có giá trị nhất khi tập trung vào **rủi ro có thể đảo ngược quyết định**, cùng đầu vào, điều kiện và kết quả chấp nhận cho mọi phương án.

**Bài thử T1 – Quyền và SDK gốc:** Mở camera, chụp ảnh và gắn vị trí sau khi xin quyền hợp lệ; thử khi từ chối quyền, cấp lại trong Settings, cấp quyền giới hạn và quay về app. Thu video test, bug và lượng mã riêng cho nền tảng.

**Bài thử T2 – Lưu trữ ngoại tuyến:** Tạo phiếu có ảnh khi mất mạng; đóng app/khởi chạy lại và thử tình huống process bị hệ thống thu hồi. So sánh dữ liệu với bản nháp mong đợi, tệp đính kèm và thời gian khôi phục. Không dùng `Activity recreation` để thay thế hoàn toàn kiểm tra process death.

**Bài thử T3 – Đồng bộ nền và idempotency:** Ghi hàng đợi công việc bền vững, tắt mạng giữa khi gửi, bật lại, kiểm tra retry và ngăn tạo hai phiếu trùng trên máy chủ. Trên Android xem xét WorkManager/cơ chế phù hợp; trên iOS xem xét BackgroundTasks hoặc background URLSession tùy loại công việc. Ghi nhận việc **hệ điều hành chọn thời điểm chạy** thay vì giả định scheduler bảo đảm SLA tuyệt đối.

**Bài thử T4 – UI và accessibility:** Kiểm tra screen reader, Dynamic Type/font scaling, thay đổi hướng màn hình, điều hướng quay lại, màn hình nhỏ và mạng yếu.

**Bài thử T5 – Pipeline phát hành:** Từ commit tạo build có thể kiểm thử, ký, chạy smoke test và phát hành beta trên thiết bị Android/iOS; lưu log, thời gian build và thao tác thủ công.

**Bài thử T6 – Bảo trì:** Cho một kỹ sư không viết mã PoC sửa lỗi quyền hoặc đồng bộ có chủ ý, đo thời gian tìm nguyên nhân và khả năng review; xác định phụ thuộc vào kỹ sư chuyên biệt.

Với mỗi bài thử, ghi **Given / When / Then**, kết quả thực, môi trường, số lần lặp, mức nghiêm trọng lỗi và link artefact. PoC không cần đầy đủ chức năng sản phẩm; nó cần đủ sát các tình huống có thể khiến lựa chọn kiến trúc thất bại.

## 11. Ra quyết định cuối cùng: ghi cả điều kiện và lý do

Một ma trận hoàn chỉnh cần dẫn tới một bản ghi quyết định kỹ thuật, thường gọi là **ADR (Architecture Decision Record)**. Với dữ liệu giả định ở mục 7, có thể viết:

> **Bối cảnh:** ứng dụng khảo sát hiện trường Android/iOS, ưu tiên tích hợp SDK, ngoại tuyến và xử lý nền; bốn phương án đã qua gate.  
> **Đề xuất tạm thời:** chọn **Native riêng Android/iOS** theo bộ trọng số cơ sở (3,95/5), với KMP chia sẻ logic ở vị trí thứ hai (3,80/5).  
> **Lý do:** trong PoC giả định, Native có kết quả cao nhất ở các tiêu chí được ưu tiên; đổi trọng số theo mục tiêu tiến độ khiến Flutter đứng đầu, nên kết luận nhạy với ưu tiên kinh doanh.  
> **Điều kiện chốt:** xác nhận ngân sách và nhân sự native, lặp thử trên thiết bị cấu hình thấp, kiểm tra tình huống đồng bộ và đo lại TCO; không suy kết quả này thành thứ hạng chung của các framework.  
> **Kích hoạt đánh giá lại:** mục tiêu MVP rút ngắn, thay đổi yêu cầu nền, đội ngũ thay đổi hoặc bằng chứng mới khiến thứ hạng đảo chiều.  
> **Người phê duyệt/ngày:** điền theo quyết định thực tế của dự án.

**Cần lưu đồng thời:** phiên bản ma trận, danh sách lựa chọn, bản định nghĩa tiêu chí, trọng số, rubric, sổ bằng chứng, bảng điểm, kết quả phân tích độ nhạy, rủi ro chưa khép và bản ghi quyết định. Nhờ vậy, khi có thay đổi người phê duyệt biết **cần sửa giả định nào**, không phải tranh luận lại từ đầu theo sở thích.

## 12. Mẫu dùng lại cho quyết định khác

Có thể copy bảng sau sang tài liệu hoặc bảng tính; **chỉ điền sau khi thống nhất gate và rubric**.

| ID | Tiêu chí/kết quả mong muốn | Trọng số (%) | Phép đo và ngưỡng chấm | Bằng chứng ID | A (1–5) | B (1–5) | C (1–5) |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| C1 | … | … | … | EV-… | … | … | … |
| C2 | … | … | … | EV-… | … | … | … |
| C3 | … | … | … | EV-… | … | … | … |
| **Tổng** | | **100** | | | **Σ(w×s)/100** | **Σ(w×s)/100** | **Σ(w×s)/100** |

**Checklist trước khi trình duyệt:**

- [ ] Các phương án được định nghĩa cùng phạm vi và có ít nhất một phương án baseline.
- [ ] Gate bắt buộc có trạng thái, người xác nhận và bằng chứng; không có `UNKNOWN` bị hiểu thành `PASS`.
- [ ] Tiêu chí tương đối độc lập, định nghĩa đo được; trọng số cộng đúng 100%.
- [ ] Rubric được khóa **trước khi** nhìn bảng điểm; điểm có bằng chứng truy nguyên được.
- [ ] Thời gian, tiền, tỷ lệ và thang 1–5 được chuẩn hóa đúng, không đảo dấu “càng thấp càng tốt”.
- [ ] Có phân tích độ nhạy và rủi ro quan trọng, đặc biệt với điểm số sát nhau.
- [ ] Có người phê duyệt, kết luận có điều kiện và mốc đánh giá lại.

## 13. Bài tập áp dụng

**Bài A – Tính ma trận.** Dùng bảng ở mục 7, tự tính lại điểm của KMP và Flutter theo công thức. Trình bày từng số hạng và xác nhận trọng số 100%.

**Bài B – Phản biện.** Một người bổ sung “công nghệ nhiều người dùng” với trọng số 20% mà không điều chỉnh các tiêu chí khác; tổng trọng số thành 120%. Hãy chỉ ra lỗi phương pháp, nêu bằng chứng phù hợp nếu thực sự cần đo khả năng tuyển dụng/bảo trì và đề xuất cách sửa.

**Bài C – Bằng chứng thiếu.** Một phương án chưa thử tình huống người dùng từ chối quyền vị trí và chưa có log đồng bộ khi app bị hệ thống kết thúc. Có nên mặc định cho 3/5 rồi chọn phương án có tổng cao nhất? Thiết kế hai PoC tối thiểu để lấp lỗ hổng.

**Bài D – Thay đổi chiến lược.** Product owner quyết định tăng trọng số tiến độ từ 15% lên 25% và giảm C1 từ 20% xuống 10%. Tính lại bảng, giải thích vì sao thứ hạng thay đổi mà không có bằng chứng kỹ thuật mới.

<details>
<summary>Tự đối chiếu</summary>

- **A:** `S_K = (20×5 + 20×4 + 15×5 + 15×3 + 10×3 + 10×3 + 10×2)/100 = 3,80`; `S_F = (20×3 + 20×3 + 15×4 + 15×5 + 10×4 + 10×4 + 10×4)/100 = 3,75`.
- **B:** Tổng trọng số sai 100%. Cần xác định “nhiều người dùng” có liên hệ với rủi ro tuyển dụng/thư viện hay không, tránh đếm trùng C7; nếu có, tách mục tiêu đo, thiết kế phép đo và phân bổ lại trọng số để tổng đúng 100%, có phê duyệt.
- **C:** Không gán số trung bình cho `UNKNOWN`. Thử luồng deny/allow/reopen permission trên Android+iOS; sau đó tạo bản nháp và queue sync, cho hệ thống kết thúc app/thay đổi mạng theo tình huống hỗ trợ, kiểm tra lưu dữ liệu, retry và log. Gate chưa xác minh phải giữ `UNKNOWN`.
- **D:** Flutter 3,95; React Native 3,70; Native 3,65; KMP 3,60. Thay đổi là **giá trị ưu tiên của dự án**, nên công nghệ dẫn đầu đổi dù điểm theo tiêu chí giữ nguyên.

</details>

## 14. Kết luận thực hành

Một ma trận tốt phải trả lời được **vì sao chọn**, **bằng chứng nào hỗ trợ**, **yếu tố nào có thể làm đổi kết luận** và **khi nào cần thử lại**. Đối với phát triển ứng dụng di động, hãy đặt điều kiện Android/iOS và giới hạn của OS lên trước, sau đó mới đánh đổi giữa tích hợp SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền, trải nghiệm, tiến độ, chi phí và đội ngũ.

**Công thức dễ nhớ:** *Gate khả thi → Tiêu chí đo được → Trọng số được duyệt → Bằng chứng truy nguyên → Điểm nhất quán → Độ nhạy → Quyết định có điều kiện.*
