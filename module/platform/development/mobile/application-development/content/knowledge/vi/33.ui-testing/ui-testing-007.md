# Kiểm thử với TalkBack, VoiceOver và công cụ accessibility

## Mục tiêu học tập

Trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, có quyền truy cập thiết bị, lưu trữ offline, vòng đời và tác vụ nền — khả năng tiếp cận (*accessibility*, thường viết **a11y**) phải được kiểm chứng như **một tính năng có hành vi**, không chỉ là điểm số của công cụ quét. Kết thúc bài học, người đọc có thể:

1. Dùng **TalkBack** trên Android và **VoiceOver** trên iOS để kiểm thử bằng nghe, thao tác và khám phá màn hình mà không phụ thuộc hoàn toàn vào thị giác.
2. Kiểm **tên (label/name), vai trò (role), giá trị (value), trạng thái (state), gợi ý (hint), thứ tự focus và hành động (actions)** của các thành phần tương tác.
3. Lập kịch bản kiểm thử cho **điều hướng, biểu mẫu, tìm kiếm, modal, bottom sheet, lỗi mạng, quyền camera/vị trí, đồng bộ nền** và trạng thái offline.
4. Hiểu **semantic tree** trong Jetpack Compose/Android Views và **accessibility elements** của SwiftUI/UIKit; sửa nhãn mà không tạo nội dung lặp hoặc mất hành động.
5. Dùng **Android Accessibility Scanner, Layout Inspector, Compose UI tests, Espresso/UI Automator**, và **Xcode Accessibility Inspector, Accessibility Audit** đúng phạm vi từng công cụ.
6. Kiểm các chế độ ngoài trình đọc màn hình: **Dynamic Type/font scaling, độ tương phản, phóng đại, giảm chuyển động, bàn phím, Switch Access/Switch Control, chạm đích, phụ đề**.
7. Phân biệt **khuyết tật của UI**, **giới hạn của công cụ quét**, **lỗi hệ điều hành/SDK bên thứ ba** và **chưa có bằng chứng kiểm thử**.
8. Viết báo cáo lỗi có **Given–When–Then, thiết bị/OS, bước tái hiện, kết quả đọc bằng lời và expected behavior** để kỹ sư Android/iOS có thể sửa và nghiệm thu.
9. Phân loại việc có thể tự động hóa và việc **vẫn phải xác nhận thủ công trên thiết bị**.
10. Hoàn thiện checklist phát hành và ma trận hồi quy đa nền tảng, không tuyên bố đạt WCAG chỉ từ một lần chạy scanner.

## 1. Accessibility là tính đúng đắn của hành trình sử dụng

### 1.1. Không chỉ là màu sắc và font chữ

Một màn hình nhìn có vẻ rõ ràng vẫn không tiếp cận được nếu:

- Nút chỉ có biểu tượng, trình đọc màn hình nói “Button” mà không biết chức năng.
- Label hiển thị “Lưu” nhưng **focus** đi qua nút vô hình phía sau dialog.
- Cảnh báo “Không có mạng” xuất hiện bằng màu đỏ nhưng người dùng TalkBack không được thông báo.
- Một trường nhập có lỗi nhưng VoiceOver chỉ đọc “Text field” thay vì tên trường và cách sửa.
- Mọi tính năng chỉ sử dụng được bằng thao tác kéo/thả, không có lựa chọn điều khiển thay thế.
- Phóng to chữ 200% làm nút “Tiếp tục” biến mất hoặc che dữ liệu đang cần nhập.
- Một hàng dữ liệu có 6 thành phần đọc lặp và không có hành động phù hợp.
- App phát video hướng dẫn nhưng thiếu phụ đề hoặc không tôn trọng giảm chuyển động.

Accessibility vì vậy là **chất lượng của toàn bộ tương tác**: nhận biết, hiểu, điều khiển, nhận phản hồi, phục hồi sau lỗi và hoàn thành mục tiêu.

### 1.2. Nguyên tắc quan sát được

| Thuộc tính | Câu hỏi người kiểm thử phải trả lời |
| --- | --- |
| Tên | Người dùng có biết đối tượng này là gì không? |
| Vai trò | Đây là nút, ô nhập, công tắc, tiêu đề, danh sách hay văn bản? |
| Giá trị | Ô nhập đang chứa gì? Thanh kéo đang ở mức nào? |
| Trạng thái | Có đang chọn, tắt, bật, không khả dụng, đang tải không? |
| Hành động | Người dùng có kích hoạt/chỉnh giá trị mà không cần nhìn không? |
| Quan hệ | Label, lỗi, hint và điều khiển có thuộc về nhau không? |
| Thứ tự | Thứ tự đi qua focus có theo logic nhiệm vụ không? |
| Phản hồi | Sau một hành động, người dùng được báo trạng thái mới không? |
| Khôi phục | Có thể quay lại/sửa lỗi/không mất dữ liệu khi thay đổi chế độ trợ năng không? |

Không chỉ assert một cây node có `contentDescription`: **trình đọc màn hình thực sự phát biểu thế nào, focus đến đâu và hành động có làm đúng việc** mới là tiêu chí nghiệm thu.

### 1.3. Người dùng không phải một tập “thiết lập accessibility” duy nhất

Một người dùng có thể cần:

- Trình đọc màn hình kết hợp điều hướng bằng cử chỉ.
- Chữ lớn/zoom/độ tương phản cao nhưng **không bật screen reader**.
- Điều khiển bằng bàn phím, nút chuyển (*switch*) hoặc thiết bị trợ năng.
- Hạn chế chuyển động, nhấp nháy, âm thanh hoặc giới hạn thời gian.
- Hỗ trợ nhận thức: nội dung rõ, hành động dự đoán được, lỗi dễ sửa.

**TalkBack/VoiceOver là hai luồng kiểm thử quan trọng nhưng không đại diện toàn bộ accessibility.**

### 1.4. Phân biệt accessibility với usability

Một nút có label đúng nhưng được đặt cách xa vùng chức năng có thể vẫn khó dùng. Một nút to 48dp nhưng mọi hành động đều yêu cầu mật khẩu không hỗ trợ password manager có thể vẫn là vấn đề UX. Bài này tập trung kiểm **mức tiếp cận**, đồng thời ghi nhận các lỗi usability ảnh hưởng trực tiếp việc hoàn thành nhiệm vụ.

## 2. Tình huống xuyên suốt: Field Inspection

Ứng dụng **Field Inspection** giả định phục vụ nhân viên kiểm tra thiết bị tại công trường. Một kỹ thuật viên có thể mở danh sách phiếu đã lưu, chọn phiếu, nhập kết quả, đính kèm ảnh và đồng bộ khi có mạng. Để kiểm thử, ta định nghĩa dữ kiện *synthetic* cố định sau:

| Thành phần | Dữ kiện mẫu |
| --- | --- |
| Tài khoản được đăng nhập | `U7` |
| Phiếu thứ nhất | `INSP-204` — “Kiểm tra bơm số 4” — trạng thái “Chưa đồng bộ” |
| Phiếu thứ hai | `INSP-310` — “Kiểm tra van số 2” — trạng thái “Đã đồng bộ” |
| Màn danh sách | Có tiêu đề “Phiếu kiểm tra”, tìm kiếm và hai hàng phiếu |
| Chi tiết INSP-204 | Trường “Áp suất”, “Ghi chú”, nút “Thêm ảnh”, nút “Lưu” |
| Dữ liệu lỗi hợp lệ | “Áp suất phải lớn hơn 0” nếu nhập 0 |
| Khi lưu offline | Thông báo “Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng” |
| Khi thử camera chưa được cấp quyền | Giải thích trước khi mở hệ thống xin quyền |
| Khi đồng bộ thành công | “INSP-204 đã đồng bộ” và trạng thái item đổi tương ứng |

**Tất cả dữ liệu chỉ là tình huống học tập, không phải dữ liệu của hệ thống thật.** Các bài tập ở cuối độc lập khi đề nêu dữ kiện riêng; không tự cộng kết quả của các tình huống.

### 2.1. Hành trình phải có thể hoàn tất bằng trình đọc màn hình

~~~mermaid
flowchart TD
    A["Mở danh sách phiếu"] --> B["Nghe tiêu đề và trạng thái"]
    B --> C["Tìm INSP-204"]
    C --> D["Mở chi tiết"]
    D --> E["Nhập áp suất hợp lệ"]
    E --> F["Lưu ngoại tuyến"]
    F --> G["Nghe trạng thái đã lưu"]
    G --> H["Quay về danh sách"]
    H --> I["Nghe trạng thái chưa đồng bộ"]
    I --> J["Kết nối mạng / đồng bộ"]
    J --> K["Nghe trạng thái đã đồng bộ"]
~~~

Hành trình PASS khi người dùng có thể thực hiện **tất cả bước cần thiết** bằng cùng phương thức nhập liệu, được biết kết quả và không bị kẹt trong UI overlay. Một màn đạt scanner nhưng hành trình trên không thể hoàn tất **vẫn FAIL**.

### 2.2. Năm câu hỏi sau mỗi tương tác

1. **Tôi đang ở đâu?** Tên màn, heading hoặc ngữ cảnh hiện tại có rõ không?
2. **Tôi đang focus vào đâu?** Node được đọc có đúng điều khiển không?
3. **Tôi có thể làm gì?** Hành động được công bố đúng và thực thi được?
4. **Đã xảy ra chuyện gì?** Thay đổi, tải dữ liệu hoặc lỗi được thông báo?
5. **Tôi có thể tiếp tục không?** Có đường thoát, quay lại, sửa nhập liệu và không mất trạng thái?

### 2.3. Tránh kịch bản quá hẹp

Chỉ mở app, swipe 2 lần và tuyên bố “TalkBack PASS” là không đủ. Cần bao phủ ít nhất **hành trình chính, trạng thái rỗng, lỗi mạng, form validation, dialog, permissions, kết quả đến muộn và dữ liệu đã lưu**.

## 3. Những công nghệ đang được kiểm

### 3.1. Android: View system và Jetpack Compose

| Tầng | Khái niệm thường gặp |
| --- | --- |
| Android Views | `contentDescription`, `labelFor`, `accessibilityHeading`, `importantForAccessibility`, `AccessibilityNodeInfo` |
| Jetpack Compose | `semantics`, `contentDescription`, `stateDescription`, `role`, `heading()`, `clearAndSetSemantics`, `mergeDescendants` |
| Trình đọc | **TalkBack** dùng thông tin accessibility service nhận từ Android |
| Kiểm tự động | Compose test semantics, Espresso/UI Automator, Accessibility Scanner, lint |

Compose có **semantic tree** dành cho dịch vụ trợ năng và kiểm thử. Cây **merged** phục vụ thông tin tổng hợp và cây **unmerged** hữu ích để chẩn đoán những node con bị gộp/ẩn. Gắn `testTag` cho tự động hóa không tự tạo label có nghĩa cho người dùng TalkBack.

### 3.2. iOS: SwiftUI và UIKit

| Tầng | Khái niệm thường gặp |
| --- | --- |
| SwiftUI | `accessibilityLabel`, `accessibilityValue`, `accessibilityHint`, traits, grouping, adjustable actions |
| UIKit | `isAccessibilityElement`, `accessibilityLabel`, `accessibilityTraits`, `accessibilityValue`, custom actions, `UIAccessibility.post` |
| Trình đọc | **VoiceOver** dùng các accessibility elements |
| Kiểm tự động | Xcode Accessibility Inspector, SwiftUI/UIKit accessibility audit, XCTest/XCUITest |

Không map từng modifier Compose sang SwiftUI theo kiểu một-một. **Platform API và hành vi hỗ trợ thay đổi theo control/phiên bản**, nên cần kiểm thật trên cả hai nền tảng.

### 3.3. Một khái niệm, hai hệ quy chiếu

Một checkbox “Cần kiểm tra lại” có thể được Android/TalkBack và iOS/VoiceOver diễn đạt khác thứ tự từ, chẳng hạn **tên – loại điều khiển – trạng thái – gợi ý**. Không bắt hai trình đọc phát **chuỗi lời nói y hệt nhau**; so những thuộc tính có nghĩa: nhãn đúng, role tương ứng, checked state đúng, action có thể thực hiện.

### 3.4. WCAG và hướng dẫn nền tảng

**WCAG 2.2** cung cấp các success criteria về text alternatives, keyboard, contrast, focus, status messages, target size và các nhóm nhận thức. Trong mobile app, cần **diễn giải cùng Android Accessibility guidelines và Apple Human Interface Guidelines**. Ví dụ:

- Text thường thường có mục tiêu **4.5:1**; text lớn **3:1** theo SC 1.4.3 với ngoại lệ và định nghĩa kích thước riêng.
- Các thành phần UI/đối tượng đồ họa thiết yếu thường cần **3:1** theo SC 1.4.11, với ngoại lệ.
- Android thường khuyến nghị vùng chạm ít nhất **48 × 48 dp**; Apple HIG thường khuyến nghị khoảng **44 × 44 pt** cho mục tiêu chạm.
- WCAG 2.2 SC 2.5.8 có chuẩn **24 × 24 CSS px** với ngoại lệ; **không đánh đồng CSS px với Android dp hay iOS pt** hoặc suy điểm scanner = chứng nhận WCAG.

Các mốc này cần đối chiếu guideline và success criterion khi triển khai; đây không phải tuyên bố mọi thành phần đều phải có cùng kích thước vật lý trong mọi hệ điều hành.

## 4. Chuẩn bị môi trường kiểm thử và chứng cứ

### 4.1. Thiết bị cần có

Ưu tiên ít nhất một **Android device cài TalkBack** và một **iPhone/iPad bật VoiceOver** có cấu hình đủ giống người dùng. Emulator/simulator hữu ích để tái hiện nhanh, nhưng hành vi cử chỉ, bàn phím vật lý, âm thanh, haptic, quyền thiết bị và tốc độ nói cần được xác minh lại trên **thiết bị thực** khi ảnh hưởng release.

### 4.2. Cấu hình cần ghi

| Loại | Cần ghi khi báo lỗi |
| --- | --- |
| Build | App version, commit/build number, debug/release, feature flag |
| Hệ điều hành | Android/iOS version, thiết bị và form factor |
| Trình đọc | TalkBack/VoiceOver version khi có thể, ngôn ngữ/giọng nói, tốc độ đọc |
| Font và display | Font scale/Dynamic Type, display zoom, orientation, brightness/contrast mode |
| Input | Touch, external keyboard, switch, gesture navigation nếu có |
| Locale | Tiếng Việt/tiếng Anh, cách đọc số, ngày, đơn vị |
| Network | Online, offline, mạng chập chờn, thời gian đồng bộ giả lập |
| Account/data | Test account/fixture không có thông tin cá nhân thật |

**Không đưa mật khẩu, access token, ảnh nhạy cảm hoặc dữ liệu cá nhân thật vào bản ghi thử nghiệm.**

### 4.3. Baseline

Trước khi bật screen reader:

1. Xác nhận build đang kiểm, danh sách phiếu đúng fixture.
2. Đặt locale, định hướng màn hình và kích thước chữ.
3. Reset dữ liệu/permission chỉ bằng test fixture được phép, không xóa dữ liệu người dùng thật.
4. Bắt đầu tại trạng thái màn xác định, tránh focus sót từ phiên trước.
5. Ghi cách có thể tái tạo kết quả: cùng phiên bản, cùng màn và cùng thứ tự thao tác.

### 4.4. Sử dụng hai đường kiểm song song

- **Thủ công:** nghe nội dung, di chuyển focus, kích hoạt, quay lại, phóng to, đổi cỡ chữ.
- **Công cụ:** quét label/tap target/contrast, xem semantic hierarchy, chạy assertion bằng test framework, lấy ảnh/screenshot và log có kiểm soát.

Một lỗi scanner có thể là **false positive** do custom control hoặc overlay; một màn không có cảnh báo scanner vẫn có thể thiếu lời báo động khi lưu thất bại. **Không dùng một phương pháp để phủ nhận phương pháp kia.**

## 5. Android TalkBack: vận hành và kiểm theo hành trình

### 5.1. Bật và tắt TalkBack

Trên nhiều thiết bị Android, đường dẫn tương tự **Settings → Accessibility → TalkBack**. Tên menu, phím tắt, phiên bản TalkBack và cách bật nhanh thay đổi theo hãng/Android version; dùng chính menu **Accessibility** trên thiết bị thử. Khi bật, một lần chạm có thể chỉ **đưa accessibility focus**, còn **chạm hai lần** kích hoạt đối tượng đang focus.

Trước khi thực hiện trên thiết bị dùng chung, bảo đảm người kiểm thử biết cách tắt lại bằng Settings/phím tắt được cấu hình. Không giả mọi thiết bị dùng một shortcut hoặc cử chỉ giống hệt.

### 5.2. Thao tác cơ bản

| Thao tác TalkBack thường gặp | Mục đích kiểm thử |
| --- | --- |
| Vuốt sang phải/trái bằng một ngón | Di chuyển accessibility focus tới node kế/trước |
| Chạm khám phá | Xác nhận node dưới vị trí được chạm và vùng nhận focus |
| Chạm hai lần | Kích hoạt mục đang accessibility-focus |
| Điều hướng theo heading/control qua TalkBack reading controls | Tìm tiêu đề, nút và thành phần có ý nghĩa |
| Cuộn danh sách bằng cử chỉ phù hợp chế độ TalkBack | Đảm bảo item và trạng thái ngoài viewport có thể đến được |
| Tăng/giảm slider hoặc control adjustable bằng thao tác TalkBack hỗ trợ | Kiểm khả năng chỉnh giá trị mà không cần kéo chính xác |
| Quay lại bằng navigation gesture/button theo thiết bị | Không bị kẹt overlay hoặc mất dữ liệu |

Cử chỉ cuộn/chuyển reading controls có thể thay đổi giữa Android/TalkBack versions và cấu hình người dùng. Hãy kiểm hướng dẫn TalkBack của **thiết bị thử thực tế** thay vì biến một mô tả cử chỉ thành pass/fail tuyệt đối.

### 5.3. Đọc màn danh sách Field Inspection

Kiểm thủ công:

1. Mở màn “Phiếu kiểm tra” với TalkBack đang bật.
2. Lần lượt swipe qua các node từ đầu màn.
3. Ghi chính xác **lời nói được nghe**, thứ tự và node được viền focus.
4. Kiểm heading “Phiếu kiểm tra” có được nhận biết là heading hoặc mang vai trò điều hướng phù hợp.
5. Tới ô tìm kiếm: tên “Tìm phiếu kiểm tra”, trạng thái editable và gợi ý nếu cần.
6. Tới row INSP-204: nghe ID, tiêu đề, trạng thái “Chưa đồng bộ” và hành động mở chi tiết.
7. Tới row INSP-310: nghe “Đã đồng bộ” đúng vị trí, không gộp trạng thái của hai item.
8. Cuộn tới cuối màn; quay ngược lại bằng swipe trái.
9. Kích hoạt INSP-204 bằng chạm hai lần và kiểm màn chi tiết nhận focus đúng ngữ cảnh.

Ghi nhận: **Có node không thể focus? Có nội dung thừa được đọc lặp? Focus nhảy sang hàng kế tiếp giữa lúc thao tác? Có item nhìn thấy nhưng chỉ khám phá chạm mới tới được?**

### 5.4. Kỳ vọng đọc một hàng phiếu

Ví dụ lời đọc mang ý nghĩa tương đương:

~~~text
"INSP-204. Kiểm tra bơm số 4. Chưa đồng bộ. Nút."
~~~

Không cứng nhắc buộc thứ tự/đúng từng dấu câu: TalkBack có thể nói role/trạng thái theo ngôn ngữ phiên bản. Điều quan trọng là **tên – trạng thái – khả năng kích hoạt** đều rõ. Đừng gắn `contentDescription` dài thành một đoạn khó hiểu kiểu “rowbuttonidinspection204statusthree”.

### 5.5. Tương tác với ô tìm kiếm

Ghi các yếu tố:

- Accessible name có nghĩa, không chỉ placeholder biến mất khi gõ.
- Text nhập hiện hành được đọc bằng giọng phù hợp và có thể chọn/xóa.
- Nút “Xóa tìm kiếm” có label và kích hoạt được.
- Khi kết quả rỗng, thông điệp “Không có phiếu phù hợp” được tiếp cận được.
- Khi nhập bằng trình đọc màn hình và bàn phím ảo, không vô tình focus vào nút ngoài màn.
- Thao tác bàn phím IME “Tìm” được hiểu đúng và không gửi request trùng không cần thiết.

### 5.6. Form kiểm tra áp suất

Kiểm chuỗi:

~~~text
Screen heading: "INSP-204 — Chi tiết phiếu"
Field: "Áp suất", nhập số, đơn vị kPa
Input: 0
Action: Lưu
Validation: "Áp suất phải lớn hơn 0"
Focus/announcement: lỗi được phát hiện và có đường tới trường cần sửa
Input: 120
Action: Lưu
Status: "Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng"
~~~

Không cần bắt lỗi tự động đưa focus về input trong **mọi** trường hợp; nhưng phải **bảo đảm người dùng nhận biết, định vị và sửa được lỗi**, không chỉ tô viền đỏ. Nếu ứng dụng quyết định chuyển focus vào trường đầu tiên có lỗi, cần test focus không gây nhảy bàn phím hoặc làm mất input.

### 5.7. Modal và bottom sheet

Với dialog “Hủy thay đổi chưa lưu?”:

1. Khi mở, TalkBack focus nên chuyển vào **nội dung dialog hoặc điều khiển đầu tiên phù hợp**.
2. Điều hướng không được tiếp tục tới các nút nền bên dưới dialog đang chặn tương tác.
3. Nút “Tiếp tục chỉnh sửa” và “Bỏ thay đổi” phải có tên riêng, đúng hành động.
4. Sau khi dismiss, focus trở về **vị trí có ý nghĩa** (thường là nút mở dialog hoặc control liên quan).
5. Back gesture phải có hành vi xác định; không đóng dialog rồi thực hiện ngay một hành động nguy hiểm.

Test cả dialog xuất hiện sau một network response, khi bàn phím còn mở, ở font scale lớn.

### 5.8. Cuộn danh sách và node ngoài viewport

Một danh sách lazy/RecyclerView có thể tạo nodes theo viewport. Không xem “không có 100 items trong accessibility tree cùng lúc” là lỗi: user vẫn phải **cuộn tới từng item** được phép, nghe trạng thái item, và không bị vòng focus lặp không thể thoát.

### 5.9. Accessibility focus khác keyboard focus

TalkBack dùng **accessibility focus**, còn EditText/TextField có thể nhận **input focus** để nhập; một bàn phím ngoài dùng keyboard focus. Hai loại focus có thể liên quan nhưng **không đồng nhất**. Một test Compose `requestFocus()` không tự chứng minh TalkBack đang đọc đúng node.

### 5.10. Cách kết thúc phiên kiểm

Ghi pass/fail cho từng bước, capture minh chứng đã được che dữ liệu, tắt TalkBack nếu được yêu cầu, và test nhanh không bật screen reader để bảo đảm các thay đổi semantics không phá touch UX. Nếu lỗi phụ thuộc version/giọng nói, ghi rõ môi trường thay vì đánh giá là ngẫu nhiên.

## 6. iOS VoiceOver: vận hành và kiểm theo hành trình

### 6.1. Bật VoiceOver

Trên iPhone/iPad, đường dẫn thường **Settings → Accessibility → VoiceOver**. Có thể dùng Accessibility Shortcut/Siri nếu đã cấu hình, nhưng không giả người dùng hoặc thiết bị thử nào cũng có shortcut. VoiceOver thay cách một số touch gestures được diễn giải.

### 6.2. Thao tác cơ bản

| Thao tác VoiceOver thường gặp | Mục đích |
| --- | --- |
| Vuốt phải/trái một ngón | Di chuyển accessibility focus |
| Chạm khám phá | Tìm accessibility element dưới ngón tay |
| Chạm hai lần | Kích hoạt element đang focus |
| Xoay **Rotor** bằng hai ngón theo cử chỉ VoiceOver | Chọn loại điều hướng như headings, links, controls nếu khả dụng |
| Vuốt lên/xuống khi Rotor đã chọn | Đi tới thành phần theo loại Rotor hoặc điều chỉnh control |
| Cuộn ba ngón | Di chuyển content trong nhiều màn cuộn |
| Lệnh Back/dismiss phù hợp với VoiceOver và app | Trở lại mà không mất focus hoặc dữ liệu |

Rotor settings và hành vi cuộn phụ thuộc hệ điều hành, tùy chọn và control. Trong test report, ghi **đã chọn mục Rotor gì**, không chỉ viết “vuốt lên không chạy”.

### 6.3. Kịch bản VoiceOver trên Field Inspection

1. Bật VoiceOver, vào màn danh sách.
2. Tìm heading “Phiếu kiểm tra” bằng điều hướng thông thường hoặc Rotor Headings nếu có.
3. Di chuyển đến row INSP-204, nghe tên/role/status.
4. Double-tap mở chi tiết; xác nhận VoiceOver focus đặt ở title hoặc nội dung mới hợp lý.
5. Nhập “Áp suất” bằng keyboard/speech interactions, không mất label.
6. Lưu với giá trị 0; nghe nội dung lỗi và có cách quay lại field.
7. Sửa thành 120; lưu offline; thông báo đã lưu không bị mất vì VoiceOver đang ở nút “Lưu”.
8. Điều hướng quay lại và kiểm trạng thái “Chưa đồng bộ”.
9. Sau khi sync test giả thành công, nghe trạng thái item thay đổi mà không lặp announcement liên tục.

### 6.4. Rotor không phải phép kiểm duy nhất

Một heading có thể không xuất hiện trong Rotor vì không được đánh dấu heading trait, dù nó được vẽ bằng font lớn. Tương tự, role/element của SwiftUI có thể ảnh hưởng Rotor. Test **cả traversal thường và Rotor**, nhưng nếu version Rotor không có một mục cụ thể, nêu đúng điều kiện thay vì coi app hoàn toàn inaccessible.

### 6.5. Accessibility label, value và hint

Một control chỉnh “Mức ưu tiên” có thể cần:

~~~text
Label: "Mức ưu tiên"
Value: "Cao"
Trait: Adjustable / control tương ứng
Hint: "Vuốt lên hoặc xuống để thay đổi" (nếu thật sự cần)
~~~

Không nhét value vào label rồi giữ label cố định “Mức ưu tiên cao”, khiến sau khi đổi trạng thái VoiceOver vẫn đọc “Cao”. Không lặp “button” trong label nếu VoiceOver tự công bố button trait.

### 6.6. Dialog, sheet và focus

Khi một sheet “Chọn ảnh” được trình bày, kiểm:

- Element nền có bị lộ/được focus không khi sheet đang modal?
- Heading của sheet được đọc và các lựa chọn được truy cập?
- Có hành động hủy/đóng rõ ràng?
- Khi đóng sheet, focus có trở về điều khiển có nghĩa?
- Với iPad Split View/rotation, thứ tự focus và khung hiển thị có còn đúng?

Không tùy tiện phát `UIAccessibility.post(.screenChanged, ...)` sau **mọi** state update: thông báo này có thể kéo focus khỏi chỗ user đang nhập. Chọn signal phù hợp theo thay đổi thực tế.

### 6.7. Điều hướng với external keyboard và Switch Control

VoiceOver gesture không tự kiểm được keyboard navigation hoặc Switch Control. Nếu app hỗ trợ hardware keyboard/iPad, cần test Tab/Shift+Tab hoặc các lệnh platform cho focused items; với Switch Control, kiểm các controls và nhóm quét được truy cập, hành động tùy chỉnh không yêu cầu drag duy nhất.

### 6.8. Kiểm locale và lời đọc số

“120 kPa”, “15/12/2026” và giá trị phần trăm có thể bị đọc khác nhau giữa ngôn ngữ. Test với locale tiếng Việt và một locale thứ hai nếu sản phẩm hỗ trợ. Sử dụng locale-aware formatting và **đơn vị rõ ràng**; đừng ép một chuỗi phiên âm cố định cho mọi VoiceOver voice.

### 6.9. Tắt VoiceOver không làm mất state

Sau hành trình, thoát VoiceOver, tiếp tục dùng app; nội dung đã nhập, save state và focus touch thông thường phải còn phù hợp. Accessibility không nên cần một “bản app riêng” tách state khiến dữ liệu không nhất quán.

## 7. Ma trận so sánh TalkBack và VoiceOver

| Mục tiêu | Android TalkBack | iOS VoiceOver | Tiêu chí nghiệm thu chung |
| --- | --- | --- | --- |
| Đi node kế/trước | Vuốt trái/phải một ngón | Vuốt trái/phải một ngón | Thứ tự theo tác vụ, không kẹt |
| Kích hoạt | Chạm hai lần vào node focus | Chạm hai lần vào node focus | Kết quả đúng, không double-submit |
| Tìm headings | Reading controls/headings | Rotor Headings | Tiêu đề có cấu trúc |
| Chỉnh control | Cử chỉ phù hợp TalkBack/control | Rotor/cử chỉ adjustable | Có phương thức không cần kéo chính xác |
| Danh sách cuộn | Gestures/scroll actions phù hợp | Cuộn ba ngón hoặc container scroll | Mọi item đều truy cập được |
| Dialog | Accessibility focus và accessibility modal semantics | Focus/sheet/modal accessibility | Không rơi xuống nền |
| Status mới | `announceForAccessibility`/live region theo trường hợp | `UIAccessibility.post` theo notification phù hợp | Thông báo đúng lúc, không spam |
| Semantics | `AccessibilityNodeInfo` / Compose tree | Accessibility element/traits | Label, role, value, state, action |
| Scanner | Android Accessibility Scanner | Xcode Accessibility Inspector/audit | Chỉ hỗ trợ phát hiện, không thay manual |
| UI automation | Compose/Espresso/UI Automator | XCTest/XCUITest | Assertions node/action có giới hạn |

**Điểm phân biệt:** “Hai nền tảng cùng đạt” không có nghĩa phải cùng phát âm một chuỗi, có cùng số lần swipe, cùng menu hoặc cùng cây semantics. Tiêu chí tương đồng nằm ở **khả năng hiểu và hoàn tất tác vụ**.

## 8. Android Jetpack Compose: semantic tree và accessible controls

### 8.1. Nguyên tắc thiết kế

Ưu tiên **Compose components có semantics mặc định** như `Button`, `Checkbox`, `Switch`, `Slider`, `TextField` trước khi tạo custom click target từ `Box`/`Canvas`. Thành phần tích hợp sẵn thường cung cấp role, state, focus và tương tác trợ năng nhất quán hơn.

### 8.2. Nút chỉ biểu tượng: lỗi thường gặp

Ví dụ chưa đủ:

~~~kotlin
@Composable
fun BadSaveIcon(onSave: () -> Unit) {
    IconButton(onClick = onSave) {
        Icon(
            imageVector = Icons.Default.Check,
            contentDescription = null
        )
    }
}
~~~

Icon được đánh dấu decorative, và IconButton không được cung cấp tên từ nội dung con, nên button có thể thiếu accessible name. Tránh sửa bằng cách ghi “Save button button” vào label.

### 8.3. Sửa nút có tên rõ

~~~kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.IconButton
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveIconButton(onSave: () -> Unit) {
    IconButton(
        onClick = onSave,
        modifier = Modifier.semantics {
            contentDescription = "Lưu phiếu kiểm tra"
        }
    ) {
        Icon(
            imageVector = Icons.Default.Check,
            contentDescription = null
        )
    }
}
~~~

Tên phải dịch bằng `stringResource(R.string.save_inspection)` trong sản phẩm đa ngôn ngữ; literal tiếng Việt ở đây minh họa. Giữ icon child decorative vì button parent đã có name; nếu cả parent và icon cùng có description, TalkBack có thể đọc trùng.

### 8.4. Nội dung mang ý nghĩa phải có semantic đúng

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.ui.semantics.heading

@Composable
fun InspectionHeading() {
    Text(
        text = "Phiếu kiểm tra",
        modifier = Modifier.semantics { heading() }
    )
}
~~~

Heading semantics cho phép điều hướng cấu trúc; **font đậm, cỡ 26sp không tự biến Text thành heading**. Tránh đánh dấu mọi label của mỗi card thành heading nếu làm Rotor/reading controls thành danh sách quá dài.

### 8.5. StateDescription cho trạng thái phiếu

~~~kotlin
import androidx.compose.ui.semantics.stateDescription

@Composable
fun SyncStatusChip(synced: Boolean) {
    Text(
        text = if (synced) "Đã đồng bộ" else "Chưa đồng bộ",
        modifier = Modifier.semantics {
            stateDescription =
                if (synced) "Đã đồng bộ" else "Chưa đồng bộ"
        }
    )
}
~~~

Lưu ý: ví dụ này cố tình cho thấy **nguy cơ lặp** nếu node đọc cả text và stateDescription cùng nội dung. Với một chip chỉ biểu diễn trạng thái, text đã có thể đủ; dùng `stateDescription` khi nó bổ sung thông tin cho **một control có trạng thái** như toggle hoặc khi cần semantics có nghĩa. Test TalkBack để không đọc “Chưa đồng bộ, Chưa đồng bộ”.

### 8.6. Compose Switch: dùng control mặc định

~~~kotlin
import androidx.compose.material3.Switch

@Composable
fun WifiOnlySwitch(
    enabled: Boolean,
    onEnabledChange: (Boolean) -> Unit
) {
    Row {
        Text("Chỉ đồng bộ khi có Wi-Fi")
        Switch(
            checked = enabled,
            onCheckedChange = onEnabledChange,
            modifier = Modifier.semantics {
                contentDescription = "Chỉ đồng bộ khi có Wi-Fi"
            }
        )
    }
}
~~~

Switch phải công bố **đúng on/off state** theo `checked`. Nếu toàn hàng có click behavior, tránh tạo **hai vùng click độc lập** làm TalkBack tab qua label và switch thành các hành động lặp. Với Material components, có thể dùng `Row.toggleable`/`Role.Switch` đúng cách nếu muốn toàn hàng tương tác, đồng thời bảo đảm Switch child không có handler/semantics xung đột.

### 8.7. Merge semantics cho một hàng có một hành động

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.ui.semantics.Role

@Composable
fun InspectionRow(
    id: String,
    title: String,
    syncStatus: String,
    onOpen: () -> Unit
) {
    Column(
        modifier = Modifier.clickable(
            role = Role.Button,
            onClick = onOpen
        )
    ) {
        Text(id)
        Text(title)
        Text(syncStatus)
    }
}
~~~

`clickable` thường có semantics cho action và có thể merge descendants phù hợp, nhưng cần kiểm cây thật và lời đọc. Nếu hàng chứa **hai actions** (“Mở” và “Thêm vào yêu thích”), không gộp thành một control duy nhất khiến action thứ hai bị ẩn. Có thể dùng `CustomAccessibilityAction` hoặc cấu trúc riêng tùy yêu cầu.

### 8.8. clearAndSetSemantics: công cụ mạnh nhưng nguy hiểm

~~~kotlin
Modifier.clearAndSetSemantics {
    contentDescription = "Mở phiếu INSP-204"
    role = Role.Button
}
~~~

`clearAndSetSemantics` xóa semantics của descendants dưới góc nhìn accessibility/test services rồi thay bằng thông tin mới. Nếu bỏ `onClick` action hoặc các state cần thiết, node có thể trông “được đặt tên” nhưng **không điều khiển được**. Chỉ dùng khi đã xác định chính xác cấu trúc tương tác và test lại bằng TalkBack.

### 8.9. testTag không phải label

~~~kotlin
Modifier.testTag("inspection_save_button")
~~~

`testTag` là metadata phục vụ test automation. Người dùng TalkBack cần **tên có nghĩa**: `contentDescription = "Lưu phiếu kiểm tra"` hoặc text label. Không để `inspection_save_button` trở thành nội dung được đọc, và không dùng ID nội bộ thay ngôn ngữ cho người dùng.

### 8.10. Content không cần đọc

Một icon trang trí đứng cạnh text “Chưa đồng bộ” nên đặt `contentDescription = null` khi **text chứa đủ thông tin**. Không thêm label “Biểu tượng đám mây” trừ khi hình có ý nghĩa độc lập cần truyền đạt. Nếu icon là control độc lập để retry sync, nó phải có name “Thử đồng bộ lại”, role và action.

### 8.11. Custom Canvas/chart

Một biểu đồ Compose vẽ bằng Canvas không mặc định cho TalkBack hiểu giá trị các điểm dữ liệu. Cần cung cấp **bảng hoặc tóm tắt bằng text**, hành động khám phá từng điểm khi phù hợp, và semantics không chỉ viết “Biểu đồ”. Ví dụ “Áp suất tăng từ 100 lên 120 kPa trong 24 giờ” có thể là tóm tắt, nhưng với tác vụ yêu cầu chi tiết cần truy cập từng giá trị.

### 8.12. Test giá trị dịch theo locale

Không hardcode toàn bộ contentDescription tiếng Anh trong app tiếng Việt. Dùng resource/format có plural/locale; kiểm TalkBack đọc ngày, số thập phân, “kPa”, ID INSP-204 và thông báo lỗi phù hợp. Một regex test tồn tại string không chứng minh phát âm tự nhiên — cần nghe thật.

## 9. Compose UI tests: kiểm semantics có chứng cứ

### 9.1. Assertions ở tầng Compose

Với `androidx.compose.ui.test.junit4.createComposeRule`, test có thể:

- Tìm node bằng text, contentDescription, testTag hoặc semantic matchers.
- Assert node hiện, enabled/disabled, có click action.
- Trigger `performClick`/text input và kiểm state mới.
- In merged/unmerged semantics tree để tìm vì sao node bị ẩn hoặc gộp.

**Đây là kiểm semantics/action của Compose trong test harness; không phải xác nhận TalkBack đã nói đúng từng chữ.**

### 9.2. Test nút lưu có name và action

~~~kotlin
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class SaveButtonA11yTest {
    @get:Rule val composeRule = createComposeRule()

    @Test
    fun saveButtonHasAccessibleNameAndWorks() {
        var clicked = 0
        composeRule.setContent {
            SaveIconButton(onSave = { clicked++ })
        }

        composeRule
            .onNodeWithContentDescription("Lưu phiếu kiểm tra")
            .assertIsDisplayed()
            .assertHasClickAction()
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, clicked)
        }
    }
}
~~~

Nếu test này PASS, nó chứng minh **node trong Compose semantics** có name, click action và callback; vẫn cần TalkBack test cho thứ tự, lời đọc và accessibility focus trên thiết bị.

### 9.3. Kiểm heading

~~~kotlin
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.onNode

@Test
fun pageTitleIsAHeading() {
    composeRule.setContent { InspectionHeading() }
    composeRule
        .onNode(
            SemanticsMatcher.keyIsDefined(
                SemanticsProperties.Heading
            )
        )
        .assertExists()
}
~~~

Đây là ví dụ method nằm trong JUnit class đã có `composeRule`; nếu code source đặt ở file riêng cần imports/dependencies phù hợp. Test nhiều headings nên tìm **title cụ thể** thay vì chỉ assert một heading bất kỳ.

### 9.4. Merged/unmerged tree

~~~kotlin
composeRule.onRoot(useUnmergedTree = true)
    .printToLog("A11Y_UNMERGED")

composeRule.onRoot()
    .printToLog("A11Y_MERGED")
~~~

So hai cây để tìm nguyên nhân một Text không xuất hiện như node độc lập (do merge) hoặc action bị override. **Không tự kết luận là lỗi khi unmerged chứa nhiều node hơn**; user thường tiếp cận merged semantics theo cách control được cấu hình.

### 9.5. Test click khác accessibility action trên TalkBack

`performClick()` kích hoạt semantic action trong test, nhưng người dùng TalkBack còn cần **khả năng đưa focus đến node**, nghe tên/role đúng và kích hoạt bằng cử chỉ. Một test click PASS trên node có `testTag` vẫn có thể đi cùng một TalkBack traversal FAIL.

### 9.6. Kết hợp test framework với scanner

Compose assertions kiểm các điều kiện ổn định, Accessibility Scanner hữu ích cho phát hiện nghi ngờ về touch target, contrast, label. Không chấp nhận proposal “thêm contentDescription vào tất cả Text” chỉ để scanner im lặng; cần review ý nghĩa control và đọc thực tế.

## 10. Android Views: labelFor, heading và AccessibilityNodeInfo

### 10.1. Nhãn cho trường nhập

Với XML Views, một `EditText` cần accessible label tồn tại ngay cả sau khi user nhập dữ liệu; **placeholder/hint không phải luôn là cách tốt nhất duy trì ngữ cảnh**.

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:orientation="vertical"
    android:layout_width="match_parent"
    android:layout_height="wrap_content">

    <TextView
        android:id="@+id/pressureLabel"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:labelFor="@id/pressureInput"
        android:text="@string/pressure_label" />

    <EditText
        android:id="@+id/pressureInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:inputType="numberDecimal"
        android:hint="@string/pressure_example" />
</LinearLayout>
~~~

String resources mẫu: `pressure_label = "Áp suất (kPa)"`, `pressure_example = "Ví dụ: 120"`. Label liên kết giúp người dùng biết tên trường khi hint không còn hiện. Cần test TalkBack, input method, lỗi và dynamic font.

### 10.2. ImageButton có name

~~~xml
<ImageButton
    android:id="@+id/addPhotoButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:contentDescription="@string/add_photo"
    android:src="@drawable/ic_camera"
    android:background="?attr/selectableItemBackgroundBorderless" />
~~~

Accessible name nên là **“Thêm ảnh vào phiếu”**, không phải “camera icon”. Nếu icon chỉ để trang trí cạnh một Button có text, tránh tạo node riêng cho image.

### 10.3. Đánh dấu heading

Android Views hỗ trợ marking heading bằng `android:accessibilityHeading="true"` ở versions hỗ trợ, hoặc qua `ViewCompat.setAccessibilityHeading(...)` theo AndroidX compatibility khi cần.

~~~xml
<TextView
    android:id="@+id/pageTitle"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/inspection_title"
    android:accessibilityHeading="true" />
~~~

Đánh dấu đúng heading cấp màn/danh mục, không biến mọi text thành heading. Trong legacy Views cần cân nhắc API level và compatibility path thực.

### 10.4. importantForAccessibility

`importantForAccessibility` giúp điều chỉnh node nào xuất hiện với accessibility services. Nhưng `noHideDescendants` có thể làm **toàn bộ control con không thể truy cập**. Chỉ ẩn trang trí/nội dung trùng, không ẩn một nhóm chỉ vì scanner báo nhiều nodes.

### 10.5. Delegate cho custom control

Một custom View có gesture riêng có thể cần `AccessibilityDelegateCompat` hoặc cung cấp semantics qua `AccessibilityNodeInfoCompat`. Cần mô tả role/class, actions, state, bounds và kiểm thực tế. Việc gắn `contentDescription` không đủ cho slider tùy chỉnh nếu người dùng không thể điều chỉnh giá trị bằng accessibility actions.

### 10.6. Thứ tự focus

Views có thuộc tính như `accessibilityTraversalBefore`/`accessibilityTraversalAfter` trong điều kiện phù hợp; Compose có cơ chế semantics/traversal riêng. Sửa **cấu trúc UI hợp lý** trước khi hardcode traversal override. Một màn thay đổi theo offline state hoặc cỡ chữ có thể khiến hardcoded references trỏ tới node không còn tồn tại.

### 10.7. Dialog và nội dung phía sau

Đối với dialog, xác minh window/modal được framework xử lý đúng. Nếu tự dựng overlay bằng một View phủ màn nhưng vẫn giữ tất cả controls nền quan trọng với accessibility service, TalkBack có thể đi “xuyên” overlay; cần modal semantics/focus management chính xác, không chỉ tăng z-index.

## 11. iOS SwiftUI: accessibility modifiers và cấu trúc

### 11.1. Ưu tiên controls chuẩn

`Button`, `Toggle`, `TextField`, `Slider`, `Picker` và `NavigationStack` có semantics/accessibility tích hợp; cần cung cấp visible label đầy đủ và kiểm value/state. Không dùng `onTapGesture` trên một `Image` làm nút thay vì `Button` nếu không có lý do và implementation trợ năng rõ ràng.

### 11.2. Button icon-only có accessibility label

~~~swift
import SwiftUI

struct AddPhotoButton: View {
    let onAddPhoto: () -> Void

    var body: some View {
        Button(action: onAddPhoto) {
            Image(systemName: "camera")
        }
        .accessibilityLabel("Thêm ảnh vào phiếu")
        .accessibilityHint("Mở lựa chọn camera hoặc thư viện")
    }
}
~~~

`accessibilityHint` chỉ nên cung cấp **thông tin bổ sung** khi hành động chưa hiển nhiên; không lặp lại label “Thêm ảnh” trong hint. Chuỗi cần được localized trong sản phẩm đa ngôn ngữ.

### 11.3. Heading trait cho tiêu đề

~~~swift
struct InspectionTitle: View {
    var body: some View {
        Text("Phiếu kiểm tra")
            .font(.title)
            .accessibilityAddTraits(.isHeader)
    }
}
~~~

Font title không đồng nghĩa Rotor Headings chắc chắn nhận được; thêm trait phù hợp cho semantic heading và kiểm trên VoiceOver.

### 11.4. Toggle có label thật

~~~swift
struct WifiSyncSetting: View {
    @State private var wifiOnly = true

    var body: some View {
        Toggle(
            "Chỉ đồng bộ khi có Wi-Fi",
            isOn: $wifiOnly
        )
    }
}
~~~

VoiceOver nên công bố **tên, trạng thái On/Off và control type**. Không gắn label “Wi-Fi đã bật” nếu đây là lựa chọn **chỉ đồng bộ qua Wi-Fi**; semantics của lựa chọn khác trạng thái phần cứng Wi-Fi.

### 11.5. Grouping: combine, contain và ignore

SwiftUI cung cấp `accessibilityElement(children: .combine)`, `.contain` hoặc `.ignore` theo cấu trúc cần thiết. Ví dụ row một hành động:

~~~swift
struct InspectionRow: View {
    let id: String
    let title: String
    let status: String
    let onOpen: () -> Void

    var body: some View {
        Button(action: onOpen) {
            VStack(alignment: .leading) {
                Text(id)
                Text(title)
                Text(status)
            }
        }
        .accessibilityElement(children: .combine)
    }
}
~~~

Kiểm lời đọc của VoiceOver và hit area. Nếu row chứa nút riêng “Xóa” bên trong hoặc một secondary action, **không combine bừa** làm secondary control biến mất. Có thể dùng accessibility custom action hoặc bố trí các controls độc lập cho dễ hiểu.

### 11.6. Label và value phải cập nhật đúng

~~~swift
struct PriorityControl: View {
    @State private var priority = 2

    var body: some View {
        Stepper(
            value: $priority,
            in: 1...5
        ) {
            Text("Mức ưu tiên")
        }
        .accessibilityValue("\(priority) trên 5")
    }
}
~~~

`Stepper` có hành vi điều chỉnh vốn có; value phải phản ánh số hiện tại và giới hạn. VoiceOver test cần điều chỉnh tăng/giảm để chứng minh state thực sự đổi, không chỉ xác nhận một accessibility label tĩnh.

### 11.7. Custom adjustable action

Nếu custom slider/điều khiển không dùng được bằng VoiceOver, có thể cung cấp `accessibilityAdjustableAction`, với handler kiểm tra `.increment`/`.decrement` và bounds. Tuy nhiên, chọn `Slider`/`Stepper` chuẩn trước khi xây widget tùy chỉnh. Hướng dẫn generic “vuốt để điều chỉnh” không thay action thật.

### 11.8. Sort priority có giới hạn

SwiftUI `accessibilitySortPriority` có thể điều chỉnh thứ tự trong nhóm/điều kiện được hệ thống hỗ trợ, nhưng không nên sửa thứ tự toàn ứng dụng bằng một danh sách priority số tùy ý. **Cấu trúc view và grouping hợp lý** giúp focus order dễ dự đoán hơn, đặc biệt khi layout thay đổi theo Dynamic Type.

### 11.9. Trạng thái thay đổi

Nếu “Chưa đồng bộ” đổi thành “Đã đồng bộ”, đảm bảo VoiceOver có thể đọc trạng thái mới. Không nhất thiết phát announcement cho từng byte upload tiến trình; các thông báo cần **đúng mức độ quan trọng**, không cướp quyền điều khiển khi user đang nhập.

### 11.10. AccessibilityIdentifier không phải label

~~~swift
.accessibilityIdentifier("inspection.save")
~~~

`accessibilityIdentifier` hỗ trợ XCTest/XCUITest tìm element, không phải tên cho người dùng. Cần `Text`/`accessibilityLabel` chứa nội dung đúng. Không dùng identifier “inspection.save” làm lời đọc cho VoiceOver.

## 12. iOS UIKit và UIAccessibility

### 12.1. UIKit accessibility element

Với một control tùy chỉnh trong UIKit, các thuộc tính thường dùng:

~~~swift
import UIKit

final class SyncStatusView: UIView {
    private var synced = false

    override init(frame: CGRect) {
        super.init(frame: frame)
        isAccessibilityElement = true
        accessibilityLabel = "Trạng thái đồng bộ"
        accessibilityValue = "Chưa đồng bộ"
        accessibilityTraits = .staticText
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        isAccessibilityElement = true
        accessibilityLabel = "Trạng thái đồng bộ"
        accessibilityValue = "Chưa đồng bộ"
        accessibilityTraits = .staticText
    }

    func setSynced(_ value: Bool) {
        synced = value
        accessibilityValue =
            value ? "Đã đồng bộ" : "Chưa đồng bộ"
        // UI hiển thị text/icon tương ứng cũng phải cập nhật.
    }
}
~~~

Đây là một **noninteractive status view**. Nếu view trở thành control cho phép retry, `accessibilityTraits` và action phải được triển khai tương xứng, không để một element “staticText” nhưng có gesture ẩn.

### 12.2. UIAccessibility notifications

UIKit có `UIAccessibility.post(notification:argument:)` với các notification thích hợp như:

- `.screenChanged` khi **ngữ cảnh màn** thay đổi đáng kể và cần đưa VoiceOver tới điểm bắt đầu có nghĩa.
- `.layoutChanged` khi **nội dung/khung bố cục** thay đổi và cần hướng focus.
- `.announcement` khi có thông điệp cần phát độc lập, không nhất thiết đổi focus.

Ví dụ thông báo sau khi lưu offline:

~~~swift
import UIKit

func announceOfflineSave() {
    UIAccessibility.post(
        notification: .announcement,
        argument: "Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng"
    )
}
~~~

**Không phát cùng một announcement nhiều lần từ SwiftUI recomposition hoặc mỗi progress tick.** Thử thật với VoiceOver để chắc thông báo không bị cắt, trùng, đến quá muộn hoặc che lời đọc của nút đang focus.

### 12.3. Tránh post vô điều kiện

Không làm:

~~~swift
// Không nên gọi sau mọi lần cập nhật text:
UIAccessibility.post(notification: .screenChanged, argument: nil)
~~~

Việc này có thể reset VoiceOver focus liên tục khi user đang nhập số hoặc xem list. Chọn notification theo độ quan trọng và kiểm interaction lifecycle.

### 12.4. Accessibility custom actions

Một row phiếu có hành động “Mở chi tiết” và “Đồng bộ ngay” có thể cung cấp `UIAccessibilityCustomAction` phù hợp nếu thiết kế không cho hai nút độc lập. Nhưng hành động tùy chỉnh phải dễ khám phá bằng VoiceOver và không là **đường truy cập duy nhất** thiếu hướng dẫn; với hai nút có tên rõ, thường dễ kiểm và dễ dùng hơn.

### 12.5. Accessibility container và order

Custom UIView chứa nhiều element có thể cần định nghĩa `accessibilityElements`/container order khi hierarchy mặc định không hợp lý. Test ở các cỡ chữ và orientations, vì thứ tự phần tử không nên cố định vào vị trí pixel hoặc tình trạng một subview bị ẩn.

### 12.6. UIKit test khác SwiftUI test

Một app có thể dùng SwiftUI trình bày UI nhưng nhúng camera picker, web view hoặc controller UIKit. Khi đó cần kiểm toàn hành trình qua biên **SwiftUI ↔ UIKit ↔ hệ thống**, không chỉ test từng component độc lập.

## 13. XCUITest và accessibility audit trên iOS

### 13.1. XCUITest tìm element bằng identifier hoặc label

~~~swift
import XCTest

final class InspectionA11yUITests: XCTestCase {
    func testSaveControlIsReachableByUIAutomation() {
        let app = XCUIApplication()
        app.launch()

        let save = app.buttons["inspection.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 5))
        XCTAssertTrue(save.isEnabled)
        save.tap()

        // Thực hiện assert trạng thái lưu từ một element ổn định
        // của ứng dụng test fixture, không chỉ assert tap không crash.
    }
}
~~~

Ví dụ giả định app đã gán `accessibilityIdentifier("inspection.save")` cho button. XCTest lookup có thể dùng identifier/label tùy cấu hình hierarchy. **Không nhầm truy cập được từ UI automation với VoiceOver có label rõ hoặc accessibility focus order đúng.**

### 13.2. Accessibility audit của XCTest

Ở Xcode/iOS SDK hỗ trợ, XCTest có API **`performAccessibilityAudit()`** trong UI tests để chạy các kiểm tra tự động, ví dụ kiểm label, kích cỡ điều khiển, độ tương phản hoặc text truncation theo những loại mà framework hỗ trợ.

~~~swift
import XCTest

final class AccessibilityAuditTests: XCTestCase {
    func testInspectionScreenAudit() throws {
        let app = XCUIApplication()
        app.launch()

        // API yêu cầu Xcode/SDK test đủ mới và hỗ trợ runtime.
        try performAccessibilityAudit()
    }
}
~~~

Không ép đoạn này chạy trên mọi Xcode/iOS cũ mà không kiểm **deployment/runtime availability và test target**. Nếu một rule không áp dụng cho custom control, ghi ngoại lệ có lý do; không tắt toàn bộ audit để làm CI xanh.

### 13.3. Xcode Accessibility Inspector

Trong Xcode → **Open Developer Tool → Accessibility Inspector** (tên menu tùy phiên bản), chọn app/thiết bị để:

- Inspect accessibility element, label, value, traits, hint.
- Theo dõi vị trí/hierarchy và các phát hiện accessibility audit khi công cụ hỗ trợ.
- Kiểm một số vấn đề contrast, hit region hoặc text theo công cụ/phiên bản.
- Ghi screenshot hoặc thông tin node cho bug report.

Xcode Inspector có thể hiển thị một element đúng nhưng **VoiceOver runtime vẫn đọc một câu thiếu ngữ cảnh**; manual VoiceOver vẫn cần thiết.

### 13.4. Kiểm VoiceOver không hoàn toàn thay bằng XCTest

XCUITest có thể assert `exists`, `isHittable`, text và các thuộc tính được exposed. Nó **không là một recorder đáng tin cho toàn bộ speech utterance của VoiceOver**, Rotor navigation, thao tác touch exploration hoặc trải nghiệm thực qua switch. Tạo manual pass riêng.

### 13.5. iOS XCTest screenshot và privacy

Một screenshot thất bại có thể chứa tên người dùng, dữ liệu phiếu hoặc ảnh hiện trường. Dùng **test fixtures đã khử nhạy cảm** và hạn chế artifacts. Đừng tải video/audio cá nhân thực lên bug tracker mở chỉ để chứng minh một lỗi nhãn.

### 13.6. Kiểm localization trong XCUITest

Tốt hơn nên tìm element bằng **ổn định identifier** và assert label localized riêng, thay vì viết `app.buttons["Lưu phiếu kiểm tra"]` ở mọi test rồi khiến đổi locale làm hỏng tất cả automation. Tuy nhiên, identifier không thay assertion người dùng nghe **đúng bản dịch**.

## 14. Semantics, test identifiers và sự thật mà người dùng nghe

### 14.1. Một element có nhiều “tên”

| Trường | Dùng cho | Người dùng screen reader có nghe? |
| --- | --- | --- |
| Visible text | UI trực quan và đôi khi semantic label mặc định | Thường có nếu được exposed |
| Android `contentDescription` | Tên/mô tả semantic cho control/image | Có thể được đọc |
| Compose `testTag` | Automation lookup | Không nên coi là label |
| iOS `accessibilityLabel` | Tên element | Thường được đọc |
| iOS `accessibilityIdentifier` | Automation lookup | Không nên coi là label |
| Hint | Hướng dẫn sử dụng khi chưa rõ | Tùy screen reader settings và context |
| State/value | Điều kiện hiện hành | Cần đọc ở thời điểm phù hợp |

### 14.2. Tiêu chí “label in name”

Đối với control có visible text “Lưu”, accessible name nên bao gồm từ “Lưu” để người dùng điều khiển bằng giọng nói hoặc nhận biết dựa vào nhãn trực quan không gặp mismatch. Nếu name là “Xác nhận” trong khi visible label là “Lưu”, một số công cụ trợ năng/voice control có thể khó match. Tham khảo **WCAG 2.5.3 Label in Name**.

### 14.3. Tránh đọc trùng

Sai về ngữ nghĩa:

~~~text
"Lưu, Lưu, Button, nhấn để lưu, nhấn đúp để kích hoạt"
~~~

Thường do cả Text con, Icon và parent cùng gắn description/hint trùng. Cần kiểm **merged semantic tree, label/source text và lời đọc thực** để loại bỏ lặp mà vẫn giữ role/action.

### 14.4. Một giá trị, một nguồn sự thật

Trường “Áp suất” đang có 120 kPa. Nếu View hiển thị 120 nhưng `accessibilityValue` còn 100, test phải FAIL. Text/value phải cùng được cập nhật từ state hiện hành. Tránh cập nhật accessible label ở một callback khác mà không được đồng bộ với render.

### 14.5. Disabled control

Một nút “Gửi” không khả dụng cần đúng disabled/enabled semantics; ngoài ra người dùng phải biết **vì sao không gửi được**, ví dụ “Chưa nhập áp suất”. Không chỉ làm nút xám và ẩn khỏi traversal; đôi khi cần giữ thông tin hướng dẫn ở vị trí thích hợp để người dùng hiểu cách hoàn thành.

### 14.6. Nested clickable

Một hàng clickable lại chứa nút “Xóa” hoặc “Chi tiết”; node semantics có thể bị merge/click target chồng lên nhau. Test cả:

- Focus và label của từng action.
- Không kích hoạt “Mở phiếu” khi muốn “Xóa”.
- Không bị hai callbacks sau một hành động accessibility.
- Hành động nguy hiểm có bước xác nhận và thông điệp rõ.

### 14.7. Screen reader một lần không thay kiểm lâu dài

Semantics có thể thay đổi do feature flag, cập nhật Compose/SwiftUI/framework, đổi bản dịch hoặc đổi UI layout. Accessibility tests là một phần **regression suite**, không phải checkbox chỉ thực hiện trước bản phát hành đầu tiên.

## 15. Focus traversal, điều hướng và overlay

### 15.1. Thứ tự hợp lý theo nhiệm vụ

Ví dụ màn chi tiết phiếu:

~~~text
1. Heading: INSP-204 — Chi tiết phiếu
2. Trạng thái: Chưa đồng bộ
3. Field: Áp suất (kPa)
4. Field: Ghi chú
5. Button: Thêm ảnh
6. Button: Lưu phiếu
7. Button: Quay lại / navigation control
~~~

Không buộc thứ tự tuyệt đối giống nhau giữa một thiết bị điện thoại dọc và tablet landscape, nhưng các controls liên quan phải được gặp theo **logic đọc/nhập dữ liệu**. Nếu focus vào “Lưu” trước khi người dùng biết các trường hoặc warning, kiểm thứ tự traversal.

### 15.2. Accessibility focus và keyboard focus

Có ít nhất các khái niệm khác nhau:

- Accessibility focus: TalkBack/VoiceOver đang đọc đối tượng nào.
- Input/keyboard focus: phím gõ sẽ đi tới ô nào.
- Touch hit target: vùng kích hoạt bằng tay.
- Visual indication: focus ring/pressed/selected state được vẽ.

Một UI test gửi text vào TextField bằng automation có thể PASS dù accessibility focus không vào được TextField. Bổ sung manual screen reader và hardware keyboard tests.

### 15.3. Chuyển màn: focus phải được tái lập có ngữ cảnh

Hành động **Mở INSP-204**:

1. Người dùng đang focus vào hàng INSP-204.
2. Kích hoạt mở màn chi tiết.
3. Nội dung cũ không tiếp tục phát lời đọc từ màn danh sách khi chi tiết đã hiển thị.
4. Trình đọc biết đã chuyển sang “Chi tiết phiếu INSP-204”.
5. Swipe tiếp theo đi tới nội dung phù hợp, không vào control nền.
6. Quay lại: có thể định hướng tới hàng INSP-204 hoặc một điểm hợp lý trong danh sách.

Nếu màn tái tạo sau process recreation, focus có thể không còn chính xác pixel cũ; phải bảo đảm người dùng **không lạc khỏi nhiệm vụ**.

### 15.4. Modal focus trap

~~~mermaid
stateDiagram-v2
    [*] --> Detail
    Detail --> Dialog: "Bỏ thay đổi chưa lưu?"
    Dialog --> Detail: "Tiếp tục chỉnh sửa"
    Dialog --> List: "Bỏ thay đổi"
    note right of Dialog
      Background controls
      must not be reachable
      while modal active
    end note
~~~

Khi dialog mở, **không đưa accessibility traversal xuống controls phía sau**. Đây không phải “trap” vô thời hạn: dialog phải có nút/gesture thoát phù hợp. Khi đóng, focus cần quay về vị trí có ý nghĩa; không tự chuyển đến một “Lưu” nguy hiểm bất ngờ.

### 15.5. Dynamic content có thể làm focus nhảy

Ví dụ danh sách INSP-204, INSP-310 được sắp xếp lại sau khi sync. Nếu row đang focus bị tái tạo với key không ổn định, focus có thể nhảy về đầu màn. Dùng **stable item IDs** trong RecyclerView/LazyColumn/SwiftUI List, nhưng biết rằng stable keys **không tự bảo đảm** toàn bộ accessibility focus recovery; test thao tác khi list cập nhật.

### 15.6. Dialog bật khi bàn phím đang mở

Với form lỗi/confirm:

- Bàn phím có thể vẫn đang mở; dialog không được bị che.
- Khi focus chuyển, VoiceOver/TalkBack phải đọc nội dung dialog.
- Sau dismiss, input text chưa lưu không bị xóa nếu user chọn tiếp tục.
- Điều hướng không bị kẹt giữa bàn phím và overlay.

### 15.7. Navigation drawer, bottom bar và back behavior

Người dùng dùng TalkBack/VoiceOver cần nghe tab đang chọn, ví dụ “Phiếu kiểm tra, Đã chọn” và các tabs khác. Tab mới không được chuyển nội dung mà không báo nơi đến. Khi quay lại, có thể tìm thấy nút/back gesture phù hợp và không làm mất dữ liệu.

### 15.8. Tiêu chí PASS cho focus

Một case PASS nếu:

1. Không có node cần thiết bị bỏ qua vô lý.
2. Không có invisible control bất ngờ nhận focus.
3. Thứ tự không đảo chiều gây hiểu lầm.
4. Overlay có hành vi focus/đóng phù hợp.
5. Sau đổi màn, người dùng biết ngữ cảnh mới.
6. Không có lệnh kích hoạt lặp hoặc thao tác nguy hiểm ngoài ý muốn.

## 16. Biểu mẫu, validation và điều khiển giá trị

### 16.1. Mỗi input cần tên độc lập

Mẫu Field Inspection có trường “Áp suất (kPa)”. Accessible name phải tiếp tục tồn tại **sau khi người dùng đã nhập 120**. Một placeholder “Nhập áp suất” biến mất khi gõ không nên là nguồn tên duy nhất khi framework/control không bảo đảm liên kết.

### 16.2. Hành vi lỗi validation có ba tầng

Lỗi “Áp suất phải lớn hơn 0” cần:

1. **Phát hiện:** UI/semantics thể hiện trường có lỗi và nội dung lỗi.
2. **Định vị:** người dùng biết lỗi thuộc về “Áp suất”.
3. **Khắc phục:** focus và thao tác sửa dễ dàng, không xóa dữ liệu các trường khác.

Không chỉ hiện màu đỏ; nếu thông báo bằng snackbar ngắn, phải có cách tìm lại lỗi. Nếu có summary “Có 2 trường cần sửa”, các lỗi riêng cần tương ứng chính xác.

### 16.3. Hình thức thông báo lỗi khác nhau

| Kiểu lỗi | Cách biểu đạt phù hợp |
| --- | --- |
| Validation ngay sau khi rời trường | Inline error liên kết với field, không spam mỗi phím |
| Lỗi sau nhấn Lưu | Summary/announcement và đường tới field sai |
| Lỗi mạng | Status nonblocking, nút Retry, giữ dữ liệu nhập |
| Lỗi quyền camera | Lời giải thích và hành động mở Settings/tiếp tục không ảnh |
| Conflict từ backend | Nêu nội dung xung đột và lựa chọn giải quyết |

### 16.4. Gợi ý không thay tên

Ví dụ:

~~~text
Label: "Áp suất (kPa)"
Value: "120"
Hint: "Nhập số lớn hơn 0"
Error after invalid save: "Áp suất phải lớn hơn 0"
~~~

Trình đọc không phải lúc nào cũng đọc hint ở cùng thời điểm; tên/value/error quan trọng phải có thể truy cập lại, không lệ thuộc vào một announcement thoáng qua.

### 16.5. Form với keyboard type

Nếu Android `inputType=numberDecimal` hoặc iOS decimalPad, test locale có dấu phẩy/dấu chấm thập phân, nút Done/Next, và khả năng thoát bàn phím. Không để user VoiceOver bị kẹt trong keyboard mà không thể tiếp tục đến “Lưu”.

### 16.6. Switch và checkbox

Kiểm trình đọc phát label, role và **trạng thái bật/tắt hoặc checked/unchecked hiện hành**. Kích hoạt bằng accessibility action một lần thì state đổi **một lần**. Nếu parent và child cùng handler, có thể double-toggle thành trạng thái ban đầu khiến test click khó phát hiện; test bằng cả screen reader và assertions on state.

### 16.7. Slider/stepper

Một control “Độ ưu tiên 1 đến 5” cần tăng/giảm bằng screen reader gestures hoặc alternatives. Test:

- Tại min: không giảm dưới 1.
- Tại max: không tăng trên 5.
- Giá trị được đọc sau mỗi thay đổi.
- Touch drag không phải đường duy nhất.
- Lưu giá trị cuối khớp UI/semantics/backend.

### 16.8. Loading làm nút disabled

Khi lưu phiếu, có thể tạm khóa “Lưu” để tránh double-submit. Screen reader phải biết đang xử lý và sau đó có kết quả; nếu nút bị disabled rồi **không có thông điệp**, user có thể nghĩ app bị treo. Đừng xóa khỏi traversal mọi trạng thái khiến không ai biết nguyên nhân.

### 16.9. Bảo toàn nội dung khi rotate hoặc đổi cỡ chữ

Test form có áp suất=120 và ghi chú dài. Bật font scale lớn, rotate hoặc quay lại từ permission dialog; không làm rơi dữ liệu chưa lưu nếu hành vi ứng dụng yêu cầu bảo toàn. Đây là giao thoa của **state restoration** và accessibility.

## 17. Status messages, offline và tác vụ nền

### 17.1. Status không chỉ là toast nhìn thấy

Thông báo “Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng” có thể là snackbar/toast/banner. Nếu tự biến mất quá nhanh hoặc screen reader không đọc, người dùng không biết phiếu có an toàn hay không. Xem xét thông điệp **persistent status** và announcement phù hợp.

### 17.2. Mẫu luồng trạng thái

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant SR as TalkBack/VoiceOver
    participant UI as App UI
    participant DB as Local storage
    participant W as Sync worker
    U->>UI: Lưu phiếu offline
    UI->>DB: Commit INSP-204
    DB-->>UI: Durable saved
    UI-->>SR: Đã lưu trên thiết bị
    Note over SR,UI: Không nói đã đồng bộ nếu server chưa nhận
    W->>DB: Đọc phiếu pending
    W-->>UI: Trạng thái đồng bộ thành công
    UI-->>SR: INSP-204 đã đồng bộ
~~~

### 17.3. Không thông báo “Thành công” quá sớm

Nếu DB chưa commit, không phát “Đã lưu” chỉ vì user nhấn nút. Nếu đã lưu local nhưng chưa upload, không nói “Đã đồng bộ”. Accessibility announcement phải phản ánh **trạng thái nghiệp vụ thật**, không chỉ animation UI.

### 17.4. Hạn chế spam

Nếu upload progress phát 1%, 2%, 3%... mỗi 100 ms, TalkBack/VoiceOver đọc tất cả có thể khiến người dùng không tiếp tục thao tác được. Chọn mốc có nghĩa hoặc chỉ phát khi hoàn tất/lỗi, đồng thời giữ thông tin tiến độ có thể truy cập khi người dùng focus vào status.

### 17.5. Trạng thái bất đồng bộ khi user đã đổi màn

Nếu người dùng mở INSP-204, nhấn Sync rồi chuyển sang INSP-310, một announcement muộn “Đồng bộ thành công” mà không nói **phiếu nào** dễ gây hiểu nhầm. Thông điệp nên có context “INSP-204 đã đồng bộ”, nhưng không cướp focus từ màn mới nếu không cần. Test thứ tự và user intent.

### 17.6. Khi network mất rồi phục hồi

Các bước:

1. Chạy với network có kết nối, TalkBack/VoiceOver bật.
2. Giả lập offline theo cách được phép.
3. Lưu INSP-204; kiểm status rõ ràng và dữ liệu không mất.
4. Thử “Đồng bộ ngay”; ứng dụng báo không có mạng, không cứ đổi status thành Synced.
5. Kết nối lại, trigger sync test.
6. Kiểm kết quả thật và cập nhật semantics của item.
7. Không đọc lặp thông báo một lần khi màn recomposition/reappears.

### 17.7. Background WorkManager/BGTask không tự sinh announcement

Android WorkManager và iOS background tasks có lifecycle/system limits riêng. Để thông báo cho user có thể dùng UI state, notification hoặc badge phù hợp; **đừng coi worker complete trong log là user đã nhận được feedback**. Trên iOS, background app không thể tự post mọi announcement tới VoiceOver khi app không foreground; test thông báo khi app được mở lại.

### 17.8. Tôn trọng chính sách thông báo và riêng tư

Một push notification “INSP-204 đã đồng bộ” có thể lộ dữ liệu trên lock screen. Test notification content accessibility kèm **privacy policy** và nội dung redacted cho trường hợp nhạy cảm, không phát ID/ảnh hiện trường vào notification nếu không được phép.

## 18. Dynamic Type, font scaling, zoom và layout thích ứng

### 18.1. Không chỉ thử 100% và 200%

Trên Android, thay **Font size** và **Display size** trong Accessibility/Display settings theo thiết bị. Trên iOS, thay **Dynamic Type/Larger Accessibility Sizes** và Display Zoom nếu được hỗ trợ. Các mức, đơn vị và hành vi scaling thay đổi theo OS. Test nhiều mốc từ mặc định tới lớn nhất mà sản phẩm hỗ trợ.

### 18.2. Lỗi thường thấy

- Label “Áp suất (kPa)” bị cắt chỉ còn “Áp...”.
- Nút “Lưu” rời khỏi màn và không thể cuộn tới.
- Dialog với nhiều lựa chọn vượt chiều cao nhưng không cuộn được.
- Hai nút “Hủy” và “Xóa” chồng lên nhau.
- Thanh tab cố định cắt mất chức năng chính.
- Text và icon mất căn chỉnh, vùng chạm nhỏ dù glyph lớn.
- Text có thể cuộn nhưng focus traversal bỏ qua phần bị che.

### 18.3. Test responsive layout

| Môi trường | Điều cần xác minh |
| --- | --- |
| Android phone portrait, text mặc định | Luồng cơ bản |
| Android phone landscape, text lớn | Nội dung cần thiết có thể cuộn đến |
| Android tablet/foldable multi-window | Focus order phù hợp bố cục nhiều cột |
| iPhone nhỏ, Dynamic Type lớn | Không mất nút xác nhận |
| iPad Split View/Stage Manager nếu khả dụng | Không che điều khiển |
| Zoom/magnification | Focus và content không bị mất ngữ cảnh |

### 18.4. Hạn chế cố định chiều cao

Không ép một row thông tin thành `height(48.dp)` nếu label có thể tăng nhiều dòng. Có thể giữ **minimum touch height** nhưng để nội dung mở rộng. Trên SwiftUI, tránh frame cố định làm cắt text; ưu tiên layout/line limits phù hợp với Dynamic Type.

### 18.5. Chữ lớn và screen reader có thể cùng bật

Test các cấu hình **kết hợp**, ví dụ TalkBack + font scale lớn + offline snackbar, hoặc VoiceOver + Dynamic Type lớn + sheet. Một UI có thể PASS từng chế độ riêng nhưng FAIL khi kết hợp vì focus ring trỏ tới node không còn ở màn.

### 18.6. Orientation không được phá dữ liệu nhập

Trong form INSP-204, user nhập áp suất và ghi chú rồi xoay thiết bị. Kiểm input vẫn đúng (theo state restoration policy), lỗi validation có thể được truy cập và focus không chuyển sang nút xóa nguy hiểm.

## 19. Contrast, target size, motion và hình ảnh

### 19.1. Độ tương phản

Kiểm **text thường** theo target 4.5:1, **text lớn** theo 3:1 và **thành phần UI/đồ họa cần thiết** theo 3:1 với ngoại lệ theo WCAG 2.2. Đo màu foreground/background **trong trạng thái thực**: enabled, disabled, selected, error, high contrast và dark mode.

### 19.2. Chỉ dùng màu là không đủ

Không biểu thị đồng bộ bằng **chấm xanh** và thất bại bằng **chấm đỏ** mà thiếu text/icon có ý nghĩa. Với INSP-204, cần nội dung “Chưa đồng bộ” hoặc biểu tượng kèm accessible semantic tương đương. Test cả chế độ màu/độ tương phản và trình đọc màn hình.

### 19.3. Touch target và vùng thực nhận click

Android thường hướng tới vùng tương tác **48dp**, iOS thường hướng tới **44pt** theo HIG; UI có thể có icon nhỏ nhưng hit region lớn hơn. Cần test **vùng chạm thực**, spacing giữa controls, overlap và khả năng kích hoạt khi font lớn. Không chỉ đo kích thước icon SVG.

### 19.4. High contrast và dark theme

Một control trong dark mode có text xám nhạt vẫn có thể contrast không đủ khi background thay đổi. Test disabled/error/success states ở cả themes và nếu OS có high-contrast mode, kiểm app đáp ứng hợp lý. Screenshot scanner chỉ đo được tổ hợp đang hiển thị; phải chủ động mở thêm states.

### 19.5. Reduced motion

Nếu animation chuyển sheet, skeleton shimmer hoặc chart nhấp nháy gây khó chịu, xem xét OS Reduce Motion và design alternatives. Android và iOS có API/config khác nhau, không nên phát một animation kéo dài bắt buộc để người dùng biết kết quả lưu. Test accessibility behavior khi motion bị giảm mà status vẫn có thể nhận biết.

### 19.6. Timeout người dùng

Thông báo lỗi và yêu cầu xác nhận không được biến mất quá nhanh khiến người dùng không kịp đọc/ra quyết định. Một snackbar có nút Undo cho hành động nguy hiểm cần thời gian đủ hoặc lựa chọn có thể truy cập lại. Test bằng tốc độ nói chậm và đi qua focus theo từng node.

### 19.7. Nội dung ảnh

Phân biệt:

| Loại hình | Giải pháp semantic |
| --- | --- |
| Icon trang trí cạnh text đã đầy đủ | Ẩn khỏi accessibility như decorative |
| Ảnh hiện trường chứa bằng chứng hư hỏng | Cung cấp mô tả/metadata thay thế có ý nghĩa |
| Avatar không đóng vai trò định danh quan trọng | Có thể decorative nếu tên đã được đọc |
| Button icon camera | Label theo hành động “Thêm ảnh” |
| QR code cần scan/đọc | Có phương án truyền nội dung hoặc thao tác thay thế |

Không dùng text thay thế chung “Hình ảnh” cho mọi ảnh; nhưng cũng không tự công bố nội dung suy luận nhạy cảm chưa được người dùng xác nhận. Với ảnh do người dùng chụp, thiết kế metadata/caption và quyền chỉnh sửa mô tả.

### 19.8. Biểu đồ, bản đồ và ảnh/video

Biểu đồ/trực quan không gian có thể yêu cầu:

- **Tóm tắt bằng văn bản** và bảng dữ liệu/truy xuất giá trị.
- Controls để zoom/filter/list view bằng keyboard/switch.
- Marker có label/context và hành động nếu tương tác.
- Âm thanh/video có phụ đề, transcript hoặc audio description khi cần.
- Nội dung không chỉ phụ thuộc nhận biết màu/animation.

Với bản đồ vị trí thiết bị, cần kiểm permission denial, approximate location và quyền riêng tư cùng accessibility: user vẫn tìm được địa điểm qua danh sách/text, không bị buộc drag bản đồ để chọn điểm.

## 20. Alternative inputs: keyboard, switch và voice control

### 20.1. Vì sao screen reader chưa đủ

TalkBack/VoiceOver điều hướng bằng accessibility services, nhưng **Switch Access (Android)**, **Switch Control (iOS)**, bàn phím ngoài và Voice Control có các yêu cầu khác. Ví dụ một custom slider có label đúng nhưng không cung cấp increment/decrement action vẫn có thể không dùng được với switch.

### 20.2. Bàn phím ngoài

Test:

1. Tab/Shift+Tab hoặc lệnh platform đi tới controls theo thứ tự hợp lý.
2. Focus indicator có thể nhìn thấy khi sử dụng bàn phím.
3. Enter/Space kích hoạt control theo semantics thực.
4. Esc/Back đóng overlay mà không mất dữ liệu không được phép.
5. Không có **keyboard trap** trong dialog/web view.
6. Các shortcuts không che mất hành động cơ bản nếu user không nhớ shortcut.

Trên iOS, hành vi full keyboard navigation phụ thuộc **Full Keyboard Access** và thiết bị; test trong mode đã cấu hình và ghi lại, không giả Tab luôn duyệt mọi controls khi feature chưa bật.

### 20.3. Switch Access/Switch Control

Khi bật, user có thể quét từng control hoặc nhóm controls rồi kích hoạt. Kiểm:

- Nhóm quét không bỏ qua nút “Lưu”.
- Hit target và role/action phù hợp.
- Một điều khiển không yêu cầu giữ/drag liên tục nếu không có phương án khác.
- Tùy chọn “Hủy” có thể tới bằng switch.
- Thông báo lỗi vẫn ở một vị trí có thể truy cập.

### 20.4. Voice control và label in name

Khi visible label là “Thêm ảnh”, accessible name chứa “Thêm ảnh” sẽ thuận lợi hơn cho lệnh giọng nói dựa tên control. Đừng đặt tên “Camera action 14” chỉ vì nội bộ dùng testTag đó.

### 20.5. Không bắt user phải có thiết bị trợ năng cụ thể

Nếu app có drag-to-reorder, nên cung cấp nút “Di chuyển lên/xuống” hoặc custom accessibility action thích hợp. Test cách **hoàn thành nhiệm vụ** bằng phương thức thay thế, không chỉ assert custom gesture nhận touch events.

### 20.6. Haptic/sound không thay thông điệp

Rung hoặc âm báo “Lưu thành công” không đủ cho người không cảm nhận được rung/âm thanh; cần status text/semantic announcement. Tương tự, thông điệp bằng màu không đủ cho người khó phân biệt màu.

## 21. Công cụ Android: Scanner, Layout Inspector, lint và UI automation

### 21.1. Android Accessibility Scanner

Accessibility Scanner là công cụ hỗ trợ đánh giá một số vấn đề accessibility trên màn hiện hành, ví dụ **touch target, label, contrast** tùy tính năng/phiên bản. Quy trình:

1. Cài/bật Accessibility Scanner theo hướng dẫn của Google trên thiết bị test được phép.
2. Mở app Field Inspection và chuẩn bị màn/fixture đúng.
3. Chụp/quét màn bằng công cụ.
4. Xem kết quả từng cảnh báo kèm vị trí và loại lỗi.
5. Đối chiếu semantic tree/source UI và **trải nghiệm TalkBack**.
6. Sửa lỗi hoặc ghi false positive có lý do, không chỉ “ignore”.
7. Quét lại màn sau sửa và lặp với font lớn/dark mode nếu liên quan.

Không chỉ quét màn đầu ứng dụng rồi kết luận tất cả dialog, form lỗi và màn khi offline đã PASS.

### 21.2. Máy quét có thể bỏ sót gì?

- Thứ tự speech khi mở dialog và quay lại.
- Một status message không bao giờ được announced.
- Hành động sau khi VoiceOver/TalkBack double-tap không đúng.
- Flow của login/session hết hạn làm focus reset.
- Lỗi dữ liệu U7 hiển thị cho U8 sau logout.
- App đòi kéo một bản đồ nhưng không có alternative.
- Lỗi xuất hiện chỉ khi TalkBack + large text cùng bật.

Scanner là **bộ gợi ý theo những quy tắc có thể phân tích**, không phải chứng chỉ accessibility.

### 21.3. Layout Inspector và semantic tree

Android Studio **Layout Inspector** hữu ích khi xem hierarchy/Compose và tình trạng layout đang chạy theo công cụ phiên bản; không nên giả nó cho thấy đúng mọi semantic property trong mọi bản Compose. Kết hợp với `composeRule.onRoot().printToLog(...)` trong test và TalkBack focus để tìm node bị merge/ẩn.

### 21.4. Android Lint

Lint có thể nêu thiếu `contentDescription` cho một số ImageView/ImageButton, touch sizes hoặc pattern không phù hợp theo rule. Nhưng:

- Một icon decorative đúng ra cần contentDescription null, không phải text thừa.
- Custom control có thể không được scanner hiểu chính xác.
- Lint không biết ý nghĩa “INSP-204 đã đồng bộ” của backend.
- Không dùng “lint clean” thay cho manual TalkBack.

### 21.5. Espresso accessibility checks

Với dự án có các AndroidX Espresso accessibility check modules/ATF phù hợp, có thể bật kiểm tra tự động khi view actions chạy. **API, dependency và bộ rule hỗ trợ phụ thuộc phiên bản**; kiểm tài liệu Espresso AccessibilityChecks trước khi dùng. Các checks không tự duyệt hết navigation paths của app; test phải thực hiện actions vào đúng screens.

### 21.6. Compose UI Test

Nên kết hợp:

- Assertions về label/role/action/value/heading.
- Hoạt động bấm/nhập liệu/đổi state.
- Test merged/unmerged semantics.
- Screenshot/golden test ở font scaling nếu được cấu hình.
- Manual TalkBack cho speech, focus và trải nghiệm người dùng.

Một test `onNodeWithTag("save").performClick()` có thể PASS dù nút không được TalkBack đọc được; cần **accessibility-specific assertions** và manual case.

### 21.7. UI Automator

UI Automator có thể tương tác các UI elements ngoài app hoặc cửa sổ hệ thống, hữu ích khi test permission dialog và chuyển ứng dụng; nhưng phụ thuộc vào OS text/hierarchy nên viết assertions có khả năng chịu localizations và thay đổi hệ điều hành. Không giả OS permission prompt giống nhau trên mọi Android version.

### 21.8. Giới hạn môi trường

Trên emulator, TalkBack có thể hoạt động nhưng gesture và âm thanh có khác thiết bị thực. Để release-critical, chạy một bộ smoke TalkBack trên hardware phù hợp với target audience; ghi nếu chưa chạy là **NOT_RUN**, không tự nâng scanner PASS lên device manual PASS.

## 22. Công cụ Apple: Accessibility Inspector và audits

### 22.1. Trình tự thực hành

1. Mở ứng dụng thử trên iPhone/iPad/simulator được hỗ trợ.
2. Chọn app/thiết bị trong Xcode **Accessibility Inspector**.
3. Inspect từng element quan trọng: nút, ô nhập, heading, trạng thái, sheet.
4. Ghi label, value, traits/hint và bounds được expose.
5. Dùng các audit features phù hợp để phát hiện contrast/hit area/text issues.
6. Mở **VoiceOver thực** trên thiết bị hoặc môi trường thử phù hợp và kiểm thứ tự đọc/hành động.
7. Sửa SwiftUI modifiers/UIKit APIs, kiểm lại ở Dynamic Type và locale.

### 22.2. Accessibility Audit từ UI tests

Với Xcode/SDK hỗ trợ `performAccessibilityAudit()`:

- Chạy audit ở những screens có fixture rõ.
- Phân loại loại issue công cụ phát hiện.
- Đừng bỏ qua các cảnh báo ảnh hưởng core journey.
- Nếu false positive từ custom component, ghi lý do và manual evidence.
- Đừng tắt toàn bộ accessibility audit suite chỉ để bỏ qua một cảnh báo.

### 22.3. VoiceOver là lớp kiểm thứ hai

Xcode có thể hiển thị label và traits đúng nhưng khi VoiceOver đang đọc thì một announcement tới muộn làm gián đoạn. Môi trường UI tests không mô phỏng đầy đủ speech experience, Rotor và switch. Vì thế cần checklist manual riêng.

### 22.4. iOS Accessibility Inspector khác Accessibility Identifier

`accessibilityIdentifier` giúp test tìm element ổn định; Inspector cho xem semantic representation; VoiceOver là trình đọc thực. Ba đối tượng này có quan hệ nhưng không tương đương.

### 22.5. Khi app tích hợp web content

Với WKWebView/Compose WebView, nội dung HTML/web accessibility tree chịu ảnh hưởng riêng. Đừng chỉ kiểm navigation chrome native, bỏ qua form trong web view. Nếu app dùng nhiều framework, cần test **liên tục qua ranh giới native/web**, keyboard focus và escape khỏi web view.

## 23. Quy trình kết hợp tự động và thủ công

### 23.1. Tầng kiểm thử

| Tầng | Ví dụ | Có thể chứng minh | Chưa thể chứng minh |
| --- | --- | --- | --- |
| Unit/ViewModel | Label/state mapping, thông điệp lỗi | Business text/state logic | Speech thực |
| Compose/XCTest semantics | Name, role, value, action | Cây được expose cho test | TalkBack/VoiceOver nói đúng mọi ngữ cảnh |
| Lint/Scanner/Audit | Contrast/touch/label flags | Vấn đề thuộc rules hỗ trợ | Toàn bộ hành trình accessible |
| UI integration | Navigation, form, dialogs, lifecycle | Các controls và state change | Trải nghiệm trợ năng của người thật |
| Manual TalkBack/VoiceOver | Nghe, focus, thao tác và phục hồi | Hành trình có thể dùng thực tế | Mọi loại khuyết tật/hardware |
| Hardware keyboard/switch | Alternative input | Điều khiển không phụ thuộc gesture | Các OS/device khác chưa test |
| User research | Người dùng với nhu cầu đa dạng | Khó khăn thực trong bối cảnh dùng | Một lần nghiên cứu bao quát mọi người |

### 23.2. Shift-left

Không đợi cuối sprint mới bật TalkBack. Ngay khi design component:

1. Định nghĩa accessible name, role, value/state và expected focus.
2. Chọn control platform mặc định khi có thể.
3. Viết semantic assertions cho behavior ổn định.
4. Rà màn trên scanner/inspector.
5. Thử một screen reader journey.
6. Ghi issue và thêm regression test.

### 23.3. Trước khi merge

Checklist code review:

- Những icon-only buttons mới có label localization?
- Những custom controls mới có role/action/adjustable semantics?
- Những snackbar/error mới có đường nhận biết không chỉ bằng màu?
- Modal/sheet có accessibility focus đúng?
- Có test font lớn/không overflow không?
- Có states offline/error/permission denied được kiểm không?
- Các screenshot/testing artifacts có dữ liệu nhạy cảm không?

### 23.4. Trước release

- Mở ít nhất một thiết bị Android TalkBack và iOS VoiceOver theo cấu hình mục tiêu.
- Chạy core journey và ít nhất các biến thể offline/validation/error.
- Kiểm font scaling/Dynamic Type, dark mode, orientation.
- Chạy scanner/audit và triage cảnh báo.
- Test keyboard/switch/voice control nếu phù hợp sản phẩm.
- Tái kiểm những bug accessibility từng được fix.
- Ghi rõ các case chưa thể chạy, không tự điền PASS.

### 23.5. Thứ tự ưu tiên sửa lỗi

**Blocker:** người dùng không thể đăng nhập, mở phiếu, nhập dữ liệu hoặc lưu. **High:** nút quan trọng thiếu label, dialog kẹt focus, trạng thái lưu không biết rõ. **Medium:** lặp speech gây khó dùng, heading không cấu trúc, touch target chật ở tính năng thường. **Low:** khác biệt lời đọc không ảnh hưởng hành động, cảnh báo có workaround hợp lý. Mức độ thật phụ thuộc **ảnh hưởng người dùng, tần suất và hậu quả**, không chỉ số lượng scanner warnings.

### 23.6. Đánh giá false positives

Nếu scanner bảo một icon trang trí thiếu label:

1. Kiểm icon có phải control không.
2. Kiểm nội dung text cạnh icon có đủ nghĩa không.
3. Dùng TalkBack/VoiceOver để nghe tổng thể.
4. Nếu decorative đúng, ghi rationale; không thêm label vô nghĩa.
5. Nếu action ẩn trong icon, sửa name/role/action và kiểm lại.

Không chuyển mọi cảnh báo thành `contentDescription="image"` vì sẽ làm trải nghiệm tệ hơn.

## 24. Mẫu bug report và tiêu chí hoàn tất

### 24.1. Báo cáo đủ tái hiện

~~~text
ID: A11Y-017
Title: TalkBack không công bố trạng thái lưu offline ở INSP-204
Build: Android debug build 1.9.0-test, API level/version ghi cụ thể
Device/Screen reader: Pixel test phone, TalkBack enabled, vi-VN
Precondition: Account U7, network OFF, INSP-204 open
Steps:
  1. Focus trường Áp suất; nhập 120.
  2. Chuyển tới nút "Lưu phiếu kiểm tra".
  3. Double-tap Lưu.
  4. Nghe thông báo và di chuyển focus 1 lần.
Actual:
  Local DB saved, status snackbar xuất hiện bằng mắt nhưng
  TalkBack không công bố, không có status node truy cập sau đó.
Expected:
  Người dùng biết "Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng".
Impact:
  Có thể nhấn Lưu nhiều lần vì tưởng thao tác chưa thành công.
Evidence:
  Screen recording synthetic fixture, semantic hierarchy, build info.
Fix verification:
  TalkBack manual + semantic test + offline regression.
Result:
  OPEN/FIXED/VERIFIED, chỉ ghi VERIFIED sau kiểm lại.
~~~

### 24.2. Actual speech là dữ liệu quan trọng

Đừng chỉ ghi “TalkBack không tốt”. Ghi lời đọc thực tế (hoặc “im lặng” khi có sự kiện), node đang focus và thao tác đã làm. Cách này giúp phân biệt **thiếu label**, **không có live announcement**, **focus bị mất** và **screen reader đang im lặng theo cài đặt**.

### 24.3. Bug report nên tách nguyên nhân và triệu chứng

Triệu chứng: “Nút Xóa không được VoiceOver tìm thấy.” Có thể do view bị ẩn bởi `accessibilityElement(children: .combine)`, hoặc thứ tự element, hoặc chỉ bị che trong layout Dynamic Type. Báo cáo ghi **actual/expected**, còn root cause chỉ khẳng định sau khi kiểm source/hierarchy.

### 24.4. Chiến lược test lại fix

Tái hiện lỗi trước khi sửa, kiểm fix tại chính môi trường ban đầu, test một phiên bản OS khác nếu ảnh hưởng rộng, chạy regression của hành trình lân cận, kiểm không tạo speech lặp hoặc cướp focus mới. Một sửa nhãn có thể làm câu lặp trên một nền tảng khác nếu thiết kế share texts không đúng.

### 24.5. Không biến khác biệt platform thành bug giả

VoiceOver nói “Đã chọn, tab” còn TalkBack nói “Tab, đã chọn” có thể đều phù hợp. Đánh giá theo ý nghĩa, thao tác và expected semantics của từng hệ, không theo transcript byte-identical.

### 24.6. Evidence privacy

Trên thiết bị có dữ liệu kỹ thuật viên thật, màn test có thể chứa ảnh hiện trường, vị trí, số điện thoại. Dùng fixtures hoặc làm mờ khi capture; ghi ID giả, không đưa token/log sensitive vào support ticket. Thiết lập retention cho video/audios khi chúng chứa thông tin người dùng.

## 25. Ma trận 80 ca kiểm thử accessibility cho Android và iOS

Đây là **đặc tả kiểm thử**, chưa phải kết quả đã chạy. Mỗi case cần ghi **build, OS/version, device, TalkBack/VoiceOver/alternative input settings, locale, fixture, steps, actual lời đọc/focus/action, PASS/FAIL/NOT_RUN/BLOCKED**. Với cases cross-platform, thực hiện **ít nhất một lần riêng trên Android và một lần trên iOS** khi sản phẩm có cả hai.

### 25.1. Mở màn, heading và danh sách (A11Y-01 đến A11Y-12)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-01 | TalkBack bật, mở danh sách phiếu | Tên màn/ngữ cảnh nhận biết được; không bị focus ở control vô hình |
| A11Y-02 | VoiceOver bật, mở danh sách | Có heading/đường điều hướng rõ và được đọc |
| A11Y-03 | Đọc hàng INSP-204 | Tên, ID, trạng thái “Chưa đồng bộ”, role/action rõ |
| A11Y-04 | Đọc hàng INSP-310 | Không nhầm status của INSP-204; “Đã đồng bộ” đúng |
| A11Y-05 | Vuốt lần lượt qua mọi controls | Thứ tự hợp lý, không bỏ nút quan trọng |
| A11Y-06 | Swipe ngược qua danh sách | Có thể trở lại controls trước đó, không vòng kẹt |
| A11Y-07 | Dùng headings navigation trên TalkBack | Heading đúng được nhận biết theo hỗ trợ thiết bị |
| A11Y-08 | Dùng VoiceOver Rotor Headings | Heading có traits thích hợp và điều hướng hữu ích |
| A11Y-09 | Scroll danh sách dài | Item ngoài viewport có thể được truy cập |
| A11Y-10 | Chạm khám phá vào card | Focus bounds tương ứng card, không bắt nhầm hàng |
| A11Y-11 | Một lần kích hoạt row | Mở đúng detail một lần, không double navigation |
| A11Y-12 | Quay lại từ chi tiết | Focus trở về vùng có ngữ cảnh, không lạc đầu màn vô lý |

### 25.2. Nút, trạng thái, form và validation (A11Y-13 đến A11Y-24)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-13 | Icon-only “Thêm ảnh” | Có label theo hành động, button role, kích hoạt được |
| A11Y-14 | Nút “Lưu phiếu” | Không đọc lặp label/hint, click đúng một lần |
| A11Y-15 | Switch “Chỉ đồng bộ khi Wi-Fi” | Name, role và On/Off đúng |
| A11Y-16 | Toggle switch bằng screen reader | State đổi một lần và được công bố |
| A11Y-17 | Field “Áp suất” trống | Accessible name, đơn vị và input role có |
| A11Y-18 | Nhập áp suất 120 | Value đọc đúng, label không biến mất |
| A11Y-19 | Nhập áp suất 0 rồi Lưu | Lỗi “Áp suất phải lớn hơn 0” được nhận biết |
| A11Y-20 | Sau lỗi di chuyển tới trường | Xác định và sửa field, không mất dữ liệu khác |
| A11Y-21 | Field notes nhiều dòng | Có thể nhập/sửa/chọn, không mắc kẹt keyboard |
| A11Y-22 | Nút disabled khi đang lưu | Người dùng hiểu trạng thái/không nghĩ app treo |
| A11Y-23 | Slider/Stepper priority min/max | Adjustable action đúng và không vượt bounds |
| A11Y-24 | Input theo locale vi-VN | Ngày, số, đơn vị kPa rõ ràng, không phụ thuộc chữ tiếng Anh |

### 25.3. Dialog, focus và điều hướng (A11Y-25 đến A11Y-36)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-25 | Mở dialog “Bỏ thay đổi?” | Focus vào nội dung/điều khiển dialog hợp lý |
| A11Y-26 | Duyệt khi dialog mở | Không focus controls nền đang bị chặn |
| A11Y-27 | Chọn “Tiếp tục chỉnh sửa” | Đóng dialog, giữ input, focus trở về hợp lý |
| A11Y-28 | Chọn “Bỏ thay đổi” | Có xác nhận/hành vi rõ, không thực hiện hai lần |
| A11Y-29 | Dismiss sheet chọn ảnh | Có đường đóng/Back, không bị kẹt |
| A11Y-30 | Dialog mở khi keyboard đang hiện | Nội dung/controls không bị che, focus đúng |
| A11Y-31 | Detail vừa mở sau row activation | Reader biết màn chi tiết đã thay |
| A11Y-32 | Bottom navigation đổi tab | Tab được chọn có state đúng và nội dung mới dễ tìm |
| A11Y-33 | Loading screen thay bằng data | Focus không bị nhảy lung tung theo recomposition |
| A11Y-34 | Data list reorder sau sync | Không vô lý chuyển focus sang thao tác nguy hiểm |
| A11Y-35 | Form rotate khi chưa lưu | Data còn và focus/input có thể tiếp tục |
| A11Y-36 | System permission dialog | App/OS controls được đọc, có cách chọn cho phép/từ chối |

### 25.4. Status, offline và nội dung bất đồng bộ (A11Y-37 đến A11Y-48)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-37 | Lưu INSP-204 khi offline | Reader biết “Đã lưu trên thiết bị”, không nói đã sync |
| A11Y-38 | Sync khi mất mạng | Lỗi được thông báo, có cách Retry, không xóa draft |
| A11Y-39 | Đồng bộ thành công sau reconnect | Status mới được đọc/có thể tìm lại |
| A11Y-40 | Nhiều progress ticks 1–100% | Không spam speech làm mất điều khiển |
| A11Y-41 | Sync hoàn tất sau khi user đổi phiếu | Announcement nói phiếu liên quan, không gây hiểu nhầm |
| A11Y-42 | Offline status banner biến mất | Người dùng vẫn có cách kiểm tình trạng sync |
| A11Y-43 | Error toast ngắn | Lỗi không chỉ hiện thoáng qua rồi mất trước khi đọc |
| A11Y-44 | API timeout sau nhấn Lưu | Không nói “đã lưu” nếu DB chưa commit; UI status đúng |
| A11Y-45 | Thêm ảnh nhưng camera bị từ chối | Có thông điệp giải thích/cách tiếp tục không ảnh |
| A11Y-46 | Camera permission cấp ở lượt sau | App quay lại form/flow có focus hợp lý |
| A11Y-47 | Push notification báo sync | Nội dung accessible, lock-screen privacy phù hợp |
| A11Y-48 | Recompose/reopen màn sau success | Không phát lại thông báo thành công vô hạn |

### 25.5. Chữ lớn, thị giác và mục tiêu chạm (A11Y-49 đến A11Y-60)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-49 | Android font scale lớn | Label không bị cắt mất nghĩa, controls truy cập được |
| A11Y-50 | iOS Dynamic Type lớn | Form có thể cuộn tới Lưu/Hủy, không overlap |
| A11Y-51 | Tablet/foldable hoặc iPad split mode | Focus logic phù hợp layout đa cột |
| A11Y-52 | Màn landscape, keyboard mở | Hành động chính vẫn có đường tới |
| A11Y-53 | TalkBack + font lớn | Accessibility focus ring không đi ra ngoài vùng có thể thao tác |
| A11Y-54 | VoiceOver + Dynamic Type lớn | Sheet/error không bị cắt/ẩn controls |
| A11Y-55 | Light mode: text/error/status | Contrast đạt mục tiêu áp dụng, không chỉ màu |
| A11Y-56 | Dark/high-contrast mode | Các trạng thái enabled/disabled có thể phân biệt |
| A11Y-57 | Icon target nhỏ nhưng hit region lớn | Vùng chạm thực phù hợp guideline, không overlap |
| A11Y-58 | Two adjacent destructive controls | Không dễ kích hoạt nhầm do targets chồng |
| A11Y-59 | Reduce Motion bật | Thông tin/hành động đầy đủ, không bắt buộc animation |
| A11Y-60 | Color vision/monochrome simulation | Synced/unsynced có text/shape, không chỉ xanh/đỏ |

### 25.6. Input thay thế, media và công cụ tự động (A11Y-61 đến A11Y-72)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-61 | Android keyboard navigation | Focus và Enter/Space/Back theo control |
| A11Y-62 | iOS Full Keyboard Access bật | Focus keyboard có thể tới core actions |
| A11Y-63 | Android Switch Access quét controls | “Lưu” và “Hủy” truy cập được |
| A11Y-64 | iOS Switch Control quét sheet | Có thể chọn/đóng không cần drag |
| A11Y-65 | Voice command theo label visible | Accessible name bao gồm visible label thích hợp |
| A11Y-66 | Drag-to-reorder custom UI | Có alternative move up/down hoặc action |
| A11Y-67 | Ảnh hiện trường có ý nghĩa | Có mô tả/metadata, không chỉ “Image” |
| A11Y-68 | Biểu đồ áp suất | Có tóm tắt/giá trị thay thế truy cập được |
| A11Y-69 | Bản đồ chọn vị trí | Có lựa chọn theo danh sách/text, không ép kéo bản đồ |
| A11Y-70 | Compose UI semantic test | Name/role/action/state assertions, không chỉ testTag |
| A11Y-71 | Android Scanner/Xcode Inspector | Issues được triage, không đổi false positive thành label vô nghĩa |
| A11Y-72 | XCUITest Accessibility Audit | Chạy trong SDK hỗ trợ và xử lý issues có lý do |

### 25.7. Vận hành, privacy và giới hạn chứng cứ (A11Y-73 đến A11Y-80)

| ID | Given–When | Tiêu chí PASS |
| --- | --- | --- |
| A11Y-73 | Cross-account logout U7 → U8 | Không announce/show dữ liệu INSP-204 của U7 nếu U8 không được phép |
| A11Y-74 | Locale đổi vi-VN → en-US | Labels/values localized, không dựa ID nội bộ |
| A11Y-75 | Android Views mixed với Compose | Traversal xuyên ranh giới hợp lý |
| A11Y-76 | SwiftUI mixed với UIKit/WebKit | Focus/label/actions liên tục qua màn hệ thống |
| A11Y-77 | Bug fix icon label | Không tạo đọc trùng ở icon/text/parent |
| A11Y-78 | Screen recording test | Không lộ token, PII, ảnh/vị trí thật ngoài phạm vi cho phép |
| A11Y-79 | Manual TalkBack/VoiceOver release smoke | Đúng device/build/tier, có transcript/focus observations |
| A11Y-80 | Chưa có thiết bị để test VoiceOver/Switch | Ghi NOT_RUN/BLOCKED, không tự tuyên bố đạt |

### 25.8. Một ca Given–When–Then mẫu

~~~text
ID: A11Y-27
Platform: Android / iOS (chạy hai phiên riêng)
Environment: screen reader ON, vi-VN, font size large
Given:
  User U7 đang ở chi tiết INSP-204.
  Áp suất=120, ghi chú="Thay vòng đệm".
When:
  Chọn Back, dialog "Bỏ thay đổi chưa lưu?" xuất hiện.
  Dùng TalkBack hoặc VoiceOver chọn "Tiếp tục chỉnh sửa".
Then:
  Dialog đóng.
  Focus trở về trường/nút có ngữ cảnh.
  Áp suất vẫn 120, ghi chú không mất.
  Controls nền chỉ có thể focus sau khi dialog đóng.
Evidence:
  Lời đọc thực tế, screen recording không chứa dữ liệu thật,
  accessibility hierarchy và assertions của app state.
Result:
  PASS/FAIL/NOT_RUN; không ghi PASS nếu chỉ chạy scanner.
~~~

### 25.9. Một case scanner PASS chưa đủ nghiệm thu

Một màn **Accessibility Scanner không báo lỗi** vẫn có thể FAIL A11Y-27 nếu dialog không đưa focus đúng hoặc sau khi đóng mất dữ liệu đang nhập. Ngược lại, một decorative icon có thể bị công cụ flag, nhưng nếu text/hành động đã đầy đủ và screen reader đúng, cần triage chứ không tự gắn label thừa.

## 26. Những sai lầm thường gặp

**“Accessibility = có contentDescription.”** Sai: tên chỉ là một thuộc tính; role, state, action, focus order, thông báo và phương thức tương tác đều quan trọng.

**“Một lần bật TalkBack đi qua màn đầu là xong.”** Sai: cần hành trình đầy đủ và trạng thái lỗi/offline/dialog.

**“TalkBack và VoiceOver phải đọc từng từ y hệt.”** Không. Ngôn ngữ/OS/voice order có thể khác; cần kiểm semantic meaning và khả năng thao tác.

**“Icon-only nút không cần label vì icon đã phổ biến.”** Sai. Người dùng không nhìn vẫn cần tên theo hành động.

**“Label của icon camera là ‘Camera’.”** Chưa đủ nếu action thật là “Thêm ảnh vào phiếu”.

**“Mọi hình ảnh phải có contentDescription.”** Sai. Decorative icon nên được ẩn khi text đã đầy đủ; thêm label làm speech lặp.

**“Chỉ cần thêm testTag là TalkBack đọc được.”** Sai. Compose `testTag` dành cho test automation, không thay accessible name.

**“SwiftUI accessibilityIdentifier chính là VoiceOver label.”** Sai. Identifier dùng test lookup; label/text dùng cho VoiceOver.

**“Text to/đậm nghĩa là heading.”** Không nhất thiết. Headings cần semantic role/trait đúng.

**“Gộp mọi children thành một node luôn tốt.”** Không nếu mất các actions con.

**“clearAndSetSemantics chỉ đổi label.”** Sai. Nó thay semantics của descendants và có thể ẩn role/action nếu dùng thiếu.

**“Một Button có name đúng thì mọi user đều kích hoạt được.”** Chưa chắc: phải đến được bằng focus/alternative input và action thực sự chạy.

**“performClick PASS nghĩa là TalkBack double-tap PASS.”** Chưa đủ. Automation không chứng minh speech/focus/gestures thực.

**“Espresso/XCTest tìm node theo ID là đủ.”** Không: ID không mang ý nghĩa cho người dùng.

**“Accessibility Scanner sạch là WCAG compliant.”** Sai. Scanner chỉ thực hiện các rules được hỗ trợ trên trạng thái màn đang quét.

**“Xcode audit tự kiểm VoiceOver Rotor.”** Không. Rotor và speech flow vẫn cần manual.

**“Không có issue lint nghĩa là custom control có thể điều chỉnh.”** Không. Custom slider cần actions thực.

**“Role/button lặp trong contentDescription khiến TalkBack hiểu hơn.”** Ngược lại có thể phát trùng “button button”.

**“Có thể dùng một accessible label dài cho toàn card có ba nút.”** Không nếu làm mất hành động riêng.

**“Nội dung status luôn nên gọi screenChanged.”** Sai. Có thể cướp focus; chọn thông báo theo loại thay đổi.

**“Thành công trong business job đồng nghĩa user đã được báo.”** Sai. WorkManager/BackgroundTasks chạy ở nơi khác; UI cần phản ánh khi phù hợp.

**“Một snackbar 1 giây đủ vì người dùng bình thường đọc được.”** Không cho mọi tốc độ đọc/trợ năng; thông báo quan trọng cần truy cập đủ lâu hoặc có chỗ xem lại.

**“Lỗi validation chỉ cần viền đỏ.”** Không. Cần lời giải thích và liên kết tới input.

**“Placeholder là nhãn đầy đủ cho mọi EditText/TextField.”** Không đảm bảo sau khi nhập liệu; cần name rõ và ổn định.

**“Đã disable nút Lưu thì người dùng biết đang tải.”** Không nếu không có trạng thái có thể nhận biết.

**“Thay status chip bằng dấu xanh là đủ.”** Không: màu không phải kênh duy nhất và semantics phải đúng.

**“Đã đồng bộ” ngay khi lưu local.”** Sai nghiệp vụ, có thể khiến người dùng mất dữ liệu khi nghĩ server đã nhận.

**“Thông báo progress 1%,2%,3% liên tục giúp accessibility tốt hơn.”** Không. Spam screen reader làm user khó thao tác.

**“Lời thông báo chỉ cần nói ‘Đã đồng bộ’ không cần context.”** Có thể mơ hồ nếu user đã đổi phiếu/màn.

**“Mở dialog thì accessibility focus tự được đưa đúng trong mọi custom overlay.”** Không. Cần kiểm modal semantics và focus thực.

**“Overlay có z-index cao nghĩa là node nền không thể focus.”** Không. Visual stacking và accessibility traversal khác nhau.

**“Cửa sổ bị dismiss xong focus đâu cũng được.”** Không; user cần quay lại ngữ cảnh hợp lý để tiếp tục.

**“ViewModel request đang chạy nghĩa là UI reader phải vẫn thu thập ở background.”** Không; screen reader/lifecycle và business jobs có owner riêng.

**“SwiftUI accessibilitySortPriority khắc phục mọi thứ tự sai.”** Không. Cấu trúc view/grouping thường là giải pháp gốc.

**“Tăng font size là chỉ thay kích thước chữ.”** Có thể thay wrap, row height, hit region và scroll/focus.

**“Chữ lớn làm nút Lưu mất khỏi viewport là bình thường.”** Không nếu user không thể cuộn đến và kích hoạt.

**“44pt iOS = 48dp Android = 24 CSS px WCAG.”** Sai. Chúng là đơn vị/chuẩn khác, không thay thế đồng nhất.

**“Contrast pass ở light mode thì dark mode cũng pass.”** Không. Background/foreground và trạng thái có thể thay.

**“Text 4.5:1 là mọi thành phần UI đều phải 4.5:1.”** Không. WCAG có tiêu chí cho large text, non-text và ngoại lệ riêng; không đánh đồng.

**“Ảnh minh họa trạm bơm chỉ cần alt=Image.”** Không nếu ảnh chứa bằng chứng hoặc kết quả chính cần truyền đạt.

**“Biểu đồ có 10 đường màu, user có thể tự phân biệt màu.”** Không. Cần phương án text/bảng/labels.

**“Chọn vị trí bằng kéo bản đồ là phương thức duy nhất chấp nhận được.”** Không; người không kéo được cần alternative.

**“Trình đọc màn hình PASS nghĩa là Switch Control PASS.”** Không. Phương thức điều khiển và scanning behavior khác.

**“Có thể xem thao tác bàn phím như swipe TalkBack.”** Không. Keyboard focus và accessibility focus khác nhau.

**“Tạo một custom gesture rồi không cần accessible action.”** Không khi chức năng phải truy cập bằng phương thức thay thế.

**“Đọc số/ngày đơn vị mặc định sẽ giống nhau ở mọi locale.”** Không. Test localized speech và formatting.

**“Accessibility bug không cần screen reader transcript.”** Không bắt buộc audio recording, nhưng lời đọc thực và focus giúp xác định lỗi.

**“Một bug report chỉ ghi TalkBack fail là đủ.”** Không. Cần build, OS, settings, precondition, steps, expected/actual và tác động.

**“False positive của Scanner thì xóa cảnh báo bằng cách gắn label vô nghĩa.”** Sai. Review chức năng, có rationale và manual evidence.

**“Một screenshot sau fix chứng minh toàn journey tốt.”** Không. Test lại tương tác, dialog, keyboard và các states liên quan.

**“Phát hành accessibility chỉ cần kiểm một thiết bị mới nhất.”** Không. Phải chọn OS/form factors/assistive modes theo nhóm người dùng và cấu hình hỗ trợ.

**“Nếu chưa có iPhone bật VoiceOver thì đánh PASS nhờ XCUITest.”** Không. Ghi NOT_RUN/BLOCKED với manual device.

**“Ghi video lỗi bằng dữ liệu hiện trường thật lên ticket public là bình thường.”** Không. Dùng fixtures/redaction/access controls.

**“Sửa label một màn không thể gây regressions.”** Có thể: semantics merge, localization và focus thay đổi; luôn test lại adjacent journeys.

**“Accessibility chỉ dành cho người có khuyết tật thị giác.”** Không. Keyboard/switch/motion/cognitive/contrast/language đều ảnh hưởng khả năng dùng.

**“A11y = một checkbox trước phát hành.”** Không. Design, implementation, test và monitoring cần liên tục.

## 27. Checklist trước khi phát hành

### 27.1. Lộ trình 18 bước

1. **Xác định 2–3 hành trình thiết yếu** như mở phiếu, nhập dữ liệu, lưu offline, sync.
2. **Chốt fixture không nhạy cảm** và phiên bản build cho mỗi platform.
3. **Định nghĩa semantic contract**: label, role, value, state, action của mỗi control.
4. **Ưu tiên controls hệ thống chuẩn** và bỏ custom control không cần thiết.
5. **Viết UI semantics tests** cho name, heading, value và click behavior.
6. **Chạy Accessibility Scanner/Android lint** trên các màn chính.
7. **Chạy Xcode Inspector/XCTest audit** trên iOS khi công cụ hỗ trợ.
8. **Bật TalkBack** và hoàn thành end-to-end journey không dựa thị giác.
9. **Bật VoiceOver** và thực hiện cùng business journey.
10. **Kiểm heading navigation, focus traversal và việc quay lại** ở mỗi màn.
11. **Kiểm dialog/sheet/permission** khi mở, đóng, hủy hoặc từ chối.
12. **Kiểm form error và status messages** cả khi offline/timeout/sync.
13. **Kiểm font scaling/Dynamic Type/zoom** trên màn nhỏ và màn lớn.
14. **Đo contrast, touch target và reduced motion** với trạng thái UI thực.
15. **Kiểm keyboard/switch/voice control** khi người dùng mục tiêu cần.
16. **Triage warnings và bugs**, phân mức độ theo hành trình thực tế.
17. **Fix + regression** với cả automation và manual test.
18. **Lưu evidence/NOT_RUN rõ ràng** và đặt owner theo dõi accessibility debt.

### 27.2. Checklist label, role, state và action

- [ ] Mọi icon-only button thiết yếu có accessible name theo chức năng.
- [ ] Decorative icons không tạo speech thừa.
- [ ] Visible label nằm trong accessible name khi có thể/áp dụng.
- [ ] Heading thật được đánh dấu có cấu trúc.
- [ ] Switch/checkbox phát đúng checked/on/off.
- [ ] Slider/Stepper có value và cách chỉnh bằng trợ năng.
- [ ] Một lần action không kích hoạt hai handlers.
- [ ] Disabled/enabled state đúng và người dùng hiểu lý do.
- [ ] Không làm mất controls con do semantics grouping.
- [ ] Localized labels có nghĩa ở tất cả ngôn ngữ hỗ trợ.

### 27.3. Checklist focus, navigation và modal

- [ ] TalkBack/VoiceOver swipe qua core controls theo logic.
- [ ] Không có invisible node khó hiểu.
- [ ] Sau mở chi tiết, focus có ngữ cảnh mới.
- [ ] Sau Back, focus ở vùng hợp lý.
- [ ] Modal focus không lọt xuống nền.
- [ ] Dialog có đường đóng/hủy theo trợ năng.
- [ ] Sau đóng dialog, state chưa lưu không bị mất sai.
- [ ] List reordering/recomposition không làm mất focus khó hiểu.
- [ ] Keyboard focus/voice/switch paths được test riêng.

### 27.4. Checklist form và trạng thái bất đồng bộ

- [ ] Mỗi field có tên không mất khi nhập dữ liệu.
- [ ] Error text được liên kết với field và có cách sửa.
- [ ] Không chỉ dùng màu/viền đỏ để báo lỗi.
- [ ] “Đã lưu” chỉ nói sau durable local commit.
- [ ] “Đã đồng bộ” chỉ nói khi backend thực xác nhận.
- [ ] Offline state có thể truy cập lại, không chỉ toast ngắn.
- [ ] Progress announcement không spam user.
- [ ] Trạng thái muộn có context đúng phiếu/màn.
- [ ] Permission denial được giải thích, có đường thoát phù hợp.

### 27.5. Checklist hình ảnh, bố cục và alternative input

- [ ] Font scale lớn/Dynamic Type không che chức năng.
- [ ] Dialog và form cuộn được ở màn nhỏ.
- [ ] Contrast đáp ứng tiêu chí áp dụng cho text và non-text.
- [ ] Touch targets có kích thước/vùng tương tác phù hợp platform.
- [ ] Reduced Motion không làm mất feedback.
- [ ] Ảnh có ý nghĩa có text description phù hợp.
- [ ] Bản đồ/biểu đồ có alternative view/data nếu nhiệm vụ yêu cầu.
- [ ] Keyboard/Switch Control không bị kẹt.
- [ ] Không có thao tác drag/multi-touch bắt buộc mà thiếu alternative.

### 27.6. Checklist công cụ và chứng cứ

- [ ] Compose tests kiểm name/action/state, không chỉ `testTag`.
- [ ] XCUITest tìm node ổn định và test label separately.
- [ ] Accessibility Scanner warnings được triage.
- [ ] Xcode Accessibility Inspector/audit có evidence.
- [ ] Manual TalkBack và VoiceOver có version/settings/steps.
- [ ] Bugs được kiểm lại sau fix trên đúng thiết bị tái hiện.
- [ ] Case chưa thử trên thiết bị được ghi NOT_RUN/BLOCKED.
- [ ] Screenshot/video chứa fixture đã che dữ liệu.
- [ ] Review định kỳ khi cập nhật Android/iOS SDK/framework.

### 27.7. Exit criteria

~~~text
Discoverable:
  All core controls can be reached and named meaningfully.

Operable:
  Actions work without requiring exact touch/drag.

Understandable:
  Role, state, errors, status, and navigation are clear.

Adaptable:
  Font scaling, contrast, orientation, reduced motion work.

Recoverable:
  Dialog, offline/save errors and account changes do not trap user.

Verified:
  Automated semantics + manual TalkBack/VoiceOver evidence,
  with unrun platform/system tests explicitly noted.
~~~

Không khép hạng mục chỉ dựa scanner score nếu **một người dùng screen reader không thể lưu phiếu INSP-204**; mức độ hoàn thành mục tiêu thực tế là trọng tâm nghiệm thu.

## 28. Bài tập thực hành

**Quy ước:** Đây là 20 bài tập độc lập, sử dụng dữ liệu giả định ở từng đề. Nếu một hành vi OS/SDK chưa được chứng minh, hãy ghi **“cần kiểm trên phiên bản thiết bị mục tiêu”** thay vì tự kết luận. Viết câu trả lời bằng *Observed → Expected → Test tier → Fix/verification* khi phù hợp.

### Bài tập 1 — Nút icon-only trên Android

Một màn Compose có nút:

~~~kotlin
IconButton(onClick = { save() }) {
    Icon(
        imageVector = Icons.Default.Check,
        contentDescription = null
    )
}
~~~

Người dùng TalkBack đi đến nút nhưng chỉ nghe “Button”. Xác định lỗi, đề xuất bản sửa có accessible name, và viết một Compose UI test kiểm name/click action. Nêu điều **test automation chưa chứng minh**.

### Bài tập 2 — Label lặp

Một hàng phiếu INSP-204 hiển thị text “Chưa đồng bộ” và icon cloud. Parent có `contentDescription="INSP-204, chưa đồng bộ"`, icon con có `contentDescription="Chưa đồng bộ"`. TalkBack đọc cùng status ba lần. Hãy chọn mô hình semantic hợp lý nếu **toàn hàng chỉ có hành động “Mở”**. Nếu icon cloud riêng có nút retry thì phương án thay đổi thế nào?

### Bài tập 3 — Heading VoiceOver Rotor

SwiftUI hiển thị `Text("Phiếu kiểm tra").font(.title)` nhưng VoiceOver Rotor Headings không thấy tiêu đề. Cần modifier gì, kiểm bằng công cụ nào và chứng minh gì trên VoiceOver thật? Có nên gắn heading trait cho mọi hàng phiếu không?

### Bài tập 4 — Form lỗi nhưng không được công bố

User nhập “Áp suất” = 0, bấm Lưu, field viền đỏ và thông báo “Áp suất phải lớn hơn 0” chỉ xuất hiện ở cuối màn. Khi TalkBack đang focus nút Lưu, không có speech/hint gì. Đề xuất **tối thiểu ba thay đổi** để user biết lỗi và sửa được, kèm manual test Given–When–Then.

### Bài tập 5 — Dialog bị lọt focus

Dialog “Bỏ thay đổi chưa lưu?” đang mở, nhưng VoiceOver swipe tiếp tới nút “Xóa phiếu” của màn nền. Hãy phân biệt visual z-index với accessibility modal semantics, đề xuất fix và test đóng/khôi phục focus.

### Bài tập 6 — Status khi lưu offline

INSP-204 được **commit vào local DB**, network hiện mất; app hiện snackbar “Đã đồng bộ” trong 2 giây. TalkBack không đọc snackbar. Liệt kê **hai lỗi độc lập** (tính đúng nghiệp vụ và a11y), mô tả lời thông báo đúng và cách test khi user đang ở control khác.

### Bài tập 7 — Chữ lớn và layout

Trên iPhone nhỏ, Dynamic Type mức accessibility rất lớn làm nút “Lưu” rơi ra ngoài khung dialog và không thể scroll tới. Trình bày cách sửa cấu trúc layout, tiêu chí test ở iOS và điều gì có thể bị ảnh hưởng khi VoiceOver cũng bật.

### Bài tập 8 — Scanner false positive

Android Accessibility Scanner báo icon trang trí ở cạnh text “Đã đồng bộ” không có description. Icon không nhận click; text đầy đủ và được TalkBack đọc. Có nhất thiết thêm `contentDescription="Đã đồng bộ"` cho icon không? Làm sao chứng minh đây là decorative icon hợp lệ và tránh lặp lời đọc?

### Bài tập 9 — Stepper có value sai

Trên iOS, người dùng chỉnh mức ưu tiên từ 2 lên 3 bằng VoiceOver, giao diện hiển thị 3 nhưng `accessibilityValue` vẫn “2 trên 5”. Cho biết nguồn sự thật và test cần assert gì cho min/max/value/feedback. Nếu custom control không hỗ trợ adjustable action, cần giải pháp nào?

### Bài tập 10 — Automation pass nhưng manual fail

Compose UI test dùng `onNodeWithTag("inspection_save").performClick()` và assert callback chạy. TalkBack lại không thể focus nút “Lưu” vì semantics bị `clearAndSetSemantics` ẩn. Đề xuất **tầng test bổ sung** và các assertions phân biệt tag/name/role/action/focus.

### Bài tập 11 — Focus sau navigation

Người dùng TalkBack đang focus row INSP-204, mở detail, nhấn Back; focus bị đặt sang nút “Xóa tất cả” ở đầu danh sách. Hãy mô tả expected focus và phân tích các nguyên nhân có thể: list stable keys, overlay close, navigation framework hoặc accessibility focus recovery. Không giả một API requestFocus() luôn xử lý tất cả.

### Bài tập 12 — Shared status đọc nhiều lần

WorkManager phát trạng thái `UPLOAD_PROGRESS` 1% → 2% → ... → 100% mỗi 100ms; app gọi accessibility announcement cho **mỗi mức**. Kết quả VoiceOver không thể đọc nút Lưu vì liên tục bị ngắt. Xây policy announcement vừa đủ, nêu các mốc và cách vẫn xem tiến độ chi tiết nếu người dùng cần.

### Bài tập 13 — Voice command label-in-name

Một nút hiển thị **“Thêm ảnh”** nhưng accessible name là **“Action camera 04”**. Người dùng voice control nói “Nhấn Thêm ảnh” không điều khiển được. Nêu nguyên tắc thích hợp, sửa và kiểm trên Android/iOS mà không chỉ dựa UI tests.

### Bài tập 14 — Touch targets và contrast

Hai nút “Xóa” và “Lưu” trên Android có icon 24dp; **vùng chạm thực của mỗi nút là 32×32dp**, chúng sát nhau, text đỏ nhạt trên nền trắng không đủ contrast. Nêu các kiểm tra riêng cần thực hiện và phân biệt **48dp Android / 44pt iOS / 24 CSS px WCAG 2.2**.

### Bài tập 15 — Switch Control và custom drag

Một màn sắp thứ tự ảnh chỉ hỗ trợ long-press + drag. TalkBack có thể nghe tên ảnh nhưng Switch Control không có cách đưa ảnh lên/xuống. Thiết kế alternative actions phù hợp; làm sao test không cần drag? Có nên chỉ thêm label “Kéo ảnh”?

### Bài tập 16 — Bản đồ và vị trí

Ứng dụng cho chọn điểm kiểm tra bằng cách drag marker trên bản đồ, không có danh sách địa điểm. User từ chối quyền location. Đề xuất cách giữ chức năng **không phụ thuộc vào kéo bản đồ hoặc quyền vị trí** nếu nghiệp vụ cho phép; tạo test manual TalkBack/VoiceOver.

### Bài tập 17 — Announcement muộn sau đổi màn

User U7 đang xem INSP-204 và nhấn đồng bộ; trước khi hoàn tất họ chuyển sang INSP-310. Khi server báo thành công, app chỉ nói “Đã đồng bộ” và chuyển VoiceOver focus về màn INSP-204. Nêu lỗi về context/focus và policy thông báo đúng.

### Bài tập 18 — XCUITest audit và giới hạn

`performAccessibilityAudit()` chạy PASS trên một màn iOS với dữ liệu tĩnh. Một người dùng VoiceOver lại không thể thoát khỏi sheet chọn ảnh khi bàn phím đang mở. Vì sao hai kết quả không mâu thuẫn? Cần bổ sung test nào, với điều kiện/thiết bị gì?

### Bài tập 19 — Báo cáo lỗi đủ tái hiện

Một bug report chỉ ghi: `"Accessibility: FAIL on iOS"`. Hãy viết lại thành report tối thiểu có **build, OS/VoiceOver, locale, font size, precondition, thao tác, actual speech/focus, expected, tác động, evidence và test lại**. Dùng dữ liệu giả định và không ghi PII.

### Bài tập 20 — Kế hoạch kiểm thử hai nền tảng

Lập **ít nhất 12 ca Given–When–Then**, đủ các nhóm:

1. TalkBack và VoiceOver navigation.
2. Accessible names và role/state/value.
3. Compose semantic test và XCTest identifiers.
4. Heading/reading controls/Rotor.
5. Form lỗi và focus.
6. Dialog/sheet đóng mở.
7. Offline save và sync announcement.
8. Font lớn/zoom/orientation.
9. Contrast/touch targets/dark mode.
10. Keyboard/Switch Access/Switch Control.
11. Map/image/chart media alternatives.
12. Công cụ quét/audit và giới hạn chứng cứ.

Mỗi case ghi **platform, build, assistive settings, fixture, actual/expected, evidence, status**; phân loại automation/manual đúng và không cộng dồn kịch bản độc lập.

## 29. Gợi ý đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở gợi ý đáp án 20 bài tập</summary>

**Bài 1 — Android IconButton.** Cung cấp accessible name cho control: `Modifier.semantics { contentDescription = "Lưu phiếu kiểm tra" }` trên IconButton; Icon child decorative có thể giữ `contentDescription = null`. Dùng localized string resource trong production. Test `onNodeWithContentDescription("Lưu phiếu kiểm tra").assertHasClickAction().performClick()`, assert callback/Save state. **Manual TalkBack** vẫn cần để kiểm lời đọc, focus và double-tap; test automation không thay trải nghiệm đó.

**Bài 2 — Label lặp.** Với row một action, tạo **một semantic element** chứa ID, tiêu đề và status có nghĩa; cloud icon decorative không có accessible node riêng. Không gắn status lặp vào Text/icon/parent cùng lúc. Nếu icon là control “Thử đồng bộ lại”, cần **hai actions độc lập có tên/role rõ**, không merge khiến retry mất hoặc nhấn row vô tình mở detail.

**Bài 3 — Heading.** Thêm `.accessibilityAddTraits(.isHeader)` vào Text SwiftUI phù hợp; kiểm element traits bằng Xcode Accessibility Inspector và **điều hướng Rotor Headings với VoiceOver**. Không tự đánh dấu mọi card là heading; chỉ headings có cấu trúc để người dùng đi theo các phần nội dung.

**Bài 4 — Validation.** (1) Đảm bảo field có accessible name và error liên kết. (2) Làm nội dung lỗi truy cập lại được trong semantic tree, không chỉ viền đỏ. (3) Khi người dùng bấm Lưu, thông báo hoặc focus vào summary/field sai theo policy, để user biết lỗi. (4) Không xóa ghi chú/trường khác. Given: áp suất=0; When: double-tap Lưu; Then: nghe lỗi “Áp suất phải lớn hơn 0”, tới được field, sửa 120 và lưu. Automation có thể assert error text/state; TalkBack manual xác nhận focus/speech.

**Bài 5 — Dialog.** Z-index chỉ quyết định hình vẽ; accessibility elements nền vẫn có thể tồn tại. Dùng modal presentation và focus semantics phù hợp, không expose controls nền. Manual VoiceOver: mở → swipe qua dialog, không tới Xóa nền → chọn Tiếp tục chỉnh sửa → dialog đóng → focus về control có ngữ cảnh, dữ liệu không mất. XCUITest có thể hỗ trợ kiểm hierarchy/visibility, nhưng speech/focus vẫn manual.

**Bài 6 — Offline.** Lỗi nghiệp vụ: local DB commit **không phải server sync**, nên “Đã đồng bộ” sai; thông điệp đúng là “Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng”. Lỗi trợ năng: snackbar quá ngắn và không được TalkBack công bố, phải thêm status persistent/announcement phù hợp. Test không announce trước DB commit; reader có thể nghe hoặc tìm lại status khi ở control khác; không spam khi UI recompose.

**Bài 7 — Dynamic Type.** Tránh frame height cứng, cho dialog và form scroll, để buttons wrap/stack khi cần, bảo đảm hit region. Test iPhone nhỏ ở accessibility font sizes lớn, portrait/landscape, keyboard mở; tất cả actions vẫn tới được. Bật VoiceOver đồng thời để kiểm focus vào elements còn visible, không có controls bị cắt nhưng accessibility focus vẫn đi tới vùng che.

**Bài 8 — Scanner false positive.** Không nhất thiết thêm contentDescription: icon decorative đúng ra không có lời đọc riêng; text “Đã đồng bộ” đã đủ. Review hierarchy/semantics, nghe TalkBack xác nhận status chỉ đọc một lần, ghi rationale của false positive với screenshot/test fixture. Nếu icon thực là action thì phải sửa role/action/label.

**Bài 9 — Stepper.** Value phải dẫn xuất từ cùng `@State priority` hoặc model source: UI hiển thị 3 thì `accessibilityValue` phải đọc 3 trên 5. Test increment/decrement, min=1/max=5, voice feedback và state stored. Nếu custom control chưa có adjustable semantics, ưu tiên dùng `Stepper`/`Slider` chuẩn hoặc implement `accessibilityAdjustableAction` đúng action bounds; manual VoiceOver phải điều chỉnh được.

**Bài 10 — Test tag không thay accessible name.** Bổ sung Compose assertions tìm node theo contentDescription/text, role/click action/heading/state phù hợp, kiểm merged/unmerged tree và sửa `clearAndSetSemantics` để không ẩn hành động. Quan trọng nhất: manual TalkBack phải **di chuyển accessibility focus đến đúng nút, nghe tên, double-tap hoạt động**. `testTag` chỉ kiểm lookup trong test automation.

**Bài 11 — Focus sau Back.** Trở về **hàng INSP-204** hoặc khu vực liên quan gần nhất trong danh sách là kỳ vọng hợp lý; không nhảy tới “Xóa tất cả”. Kiểm row stable key/ID, navigation stack, việc clear modal/overlay và UI layout có tái tạo node không. Dùng Compose test/Android accessibility hierarchy để tìm nguyên nhân, rồi manual TalkBack để xác nhận focus recovery. Không giả `FocusRequester.requestFocus()` luôn điều khiển accessibility focus vì keyboard focus và accessibility focus khác nhau.

**Bài 12 — Spam progress.** Không phát mỗi 1%; chọn **mốc có nghĩa** như bắt đầu, 25/50/75% nếu nghiệp vụ cần, hoàn tất/thất bại, có rate limit/throttle và không cướp focus. Tiến độ chi tiết vẫn nên nằm ở progress bar/status element có value cập nhật khi user focus, hoặc một màn chi tiết có thể truy cập. Test VoiceOver khi người dùng đang nhập và khi worker kết thúc muộn.

**Bài 13 — Label in Name.** Accessible name nên chứa visible label **“Thêm ảnh”**, ví dụ “Thêm ảnh vào phiếu”; không dùng identifier nội bộ “Action camera 04”. Trên Android sửa contentDescription/semantic label, trên iOS sửa accessibilityLabel. Test automation assert label, rồi thử voice control/VoiceOver/TalkBack trên môi trường mục tiêu để xác minh thao tác thực. Liên quan WCAG 2.5.3.

**Bài 14 — Hit target và contrast.** Đo **vùng click thực** 32dp (thiếu so với hướng dẫn Android thường dùng 48dp), spacing/overlap và khả năng kích hoạt riêng hai nút; mở rộng hit area/spacing. Đo foreground/background của text đỏ nhạt trên nền trắng theo contrast criterion phù hợp, kể cả dark mode. Không đánh đồng 48 **dp Android**, 44 **pt iOS** và WCAG 2.2 24 **CSS px** — đó là các đơn vị/nguồn quy định khác nhau, có ngoại lệ riêng. Kiểm chạm thực bằng thiết bị và scanner, không chỉ đo hình icon.

**Bài 15 — Drag alternative.** Thêm actions “Di chuyển ảnh lên”, “Di chuyển ảnh xuống”, hoặc các `UIAccessibilityCustomAction`/Compose custom semantics actions khi phù hợp, có thông báo thứ tự mới và bounds rõ. Kiểm với Switch Control/keyboard/TalkBack thao tác tăng/giảm vị trí và lưu đúng thứ tự; label “Kéo ảnh” **không tự cung cấp action thay thế**.

**Bài 16 — Map/permission.** Cung cấp tìm kiếm địa chỉ/danh sách điểm kiểm tra hoặc nhập tọa độ theo policy, cùng action chọn từ danh sách; nếu từ chối location permission, vẫn cho chọn điểm thủ công khi nghiệp vụ cho phép. Map markers phải có label và alternative representation. Test từ permission denied tới chọn điểm hợp lệ bằng TalkBack/VoiceOver không cần drag; phần định vị thật theo OS/permission cần integration test riêng.

**Bài 17 — Late announcement.** “Đã đồng bộ” thiếu context vì user đang ở INSP-310, và kéo focus về INSP-204 làm gián đoạn. Thông điệp nên nêu “INSP-204 đã đồng bộ” trong một kênh trạng thái phù hợp, không tự chuyển màn hoặc cướp accessibility focus nếu không cần. Có thể để status trong danh sách/notification theo policy. Test với hai phiếu và worker completion đến muộn.

**Bài 18 — Audit vs manual.** XCUITest audit chỉ kiểm các rules khả dụng trên **trạng thái màn đã chạy**, có thể không kiểm sheet khi keyboard mở hoặc khả năng thoát bằng VoiceOver. Bổ sung manual VoiceOver: iOS/device version cụ thể, sheet đang mở, keyboard present, swipe/Back/dismiss path, expected return to previous focus. Thêm XCTest UI test cho open/close sheet state và audit riêng lúc sheet mở nếu API hỗ trợ.

**Bài 19 — Bug report.** Một report tối thiểu:

~~~text
Title: VoiceOver không đọc lỗi áp suất khi lưu INSP-204
Build: iOS 1.9.0-test
Device: iPhone test device, iOS version ghi từ máy
Accessibility: VoiceOver ON, vi-VN, Dynamic Type large
Fixture: U7, INSP-204, áp suất=0
Steps: Mở chi tiết -> nhập 0 -> focus Lưu -> double-tap
Actual: Chỉ có viền đỏ; VoiceOver im lặng; lỗi ở cuối màn.
Expected: Người dùng nghe hoặc tiếp cận được
  "Áp suất phải lớn hơn 0" và đến được trường để sửa.
Impact: Không hoàn tất phiếu nếu không nhìn thấy lỗi.
Evidence: Screen recording synthetic, accessibility hierarchy.
Recheck: Manual VoiceOver + XCUITest error state assertion.
~~~

Không ghi user thật, token, ảnh nhạy cảm; bổ sung actual OS/VoiceOver settings khi thật sự chạy.

**Bài 20 — Kế hoạch test.** Một kế hoạch tối thiểu phân bổ 12+ cases cho hai platform, ví dụ: (1) title/headings, (2) đọc card trạng thái, (3) icon name/action, (4) switch/state, (5) form label/error, (6) dialog focus trap/return, (7) offline save status, (8) late sync announcement, (9) font largest, (10) contrast/targets/dark mode, (11) keyboard/switch, (12) map/chart alternative, (13) Compose/XCTest semantics, (14) Scanner/Inspector manual triage. Mỗi case ghi **thiết bị/OS, reader/settings, fixture, expected/actual, evidence, result**; chạy audit/scanner không thay manual screen reader/switch.

</details>

## 30. Tài liệu tham khảo chính thức và lưu ý phiên bản

Các liên kết dưới đây là **điểm bắt đầu để đối chiếu tài liệu chính thức**, không thay cho kiểm thử SDK/thiết bị đang triển khai. Đường dẫn, UI settings, tên menu và supported APIs có thể thay đổi theo bản Android/iOS/Xcode/Android Studio; nên kiểm phiên bản mục tiêu trước khi khẳng định một API hoặc gesture là bắt buộc.

### 30.1. Android và Jetpack Compose

1. **Android accessibility overview:** https://developer.android.com/guide/topics/ui/accessibility
2. **Build accessible apps:** https://developer.android.com/guide/topics/ui/accessibility/apps
3. **Test accessibility:** https://developer.android.com/guide/topics/ui/accessibility/testing
4. **Compose accessibility overview:** https://developer.android.com/develop/ui/compose/accessibility
5. **Compose semantics:** https://developer.android.com/develop/ui/compose/accessibility/semantics
6. **Compose semantics merging and clearing:** https://developer.android.com/develop/ui/compose/accessibility/merging-clearing
7. **Compose UI testing:** https://developer.android.com/develop/ui/compose/testing
8. **Accessibility Scanner (Google Accessibility Help):** https://support.google.com/accessibility/android/answer/6376570
9. **TalkBack help (Google Accessibility):** https://support.google.com/accessibility/android/answer/6283677

Khi kiểm code, chú ý: `contentDescription` và `role` không thay thế các **click/adjustable actions**; `testTag` không thay accessible name; semantics merging có thể ẩn descendants khỏi dịch vụ trợ năng; Android Accessibility Scanner **không phải công cụ xác nhận toàn bộ trải nghiệm**.

### 30.2. Apple, SwiftUI và UIKit

1. **Apple Accessibility developer documentation:** https://developer.apple.com/accessibility/
2. **SwiftUI accessibility documentation:** https://developer.apple.com/documentation/swiftui/accessibility
3. **UIKit UIAccessibility documentation:** https://developer.apple.com/documentation/uikit/uiaccessibility
4. **Apple Human Interface Guidelines — Accessibility:** https://developer.apple.com/design/human-interface-guidelines/accessibility
5. **XCTest UI testing documentation:** https://developer.apple.com/documentation/xctest/user-interface-tests
6. **XCTest XCUI test case APIs:** https://developer.apple.com/documentation/xctest/xcuitestcase
7. **VoiceOver User Guide (iPhone):** https://support.apple.com/guide/iphone/turn-on-and-practice-voiceover-iph3e2e415f/ios
8. **Apple Support Accessibility:** https://support.apple.com/accessibility

Trong Xcode, **Accessibility Inspector** và các **Accessibility Audits** cho phép phát hiện nhiều vấn đề được framework hỗ trợ; `performAccessibilityAudit()` cần SDK/test target phù hợp. **XCUITest không thay thao tác Rotor, speech/focus và alternative input được kiểm thủ công trên thiết bị.**

### 30.3. WCAG và các tiêu chí thường được áp dụng

1. **WCAG 2.2 Recommendation:** https://www.w3.org/TR/WCAG22/
2. **WAI WCAG Overview:** https://www.w3.org/WAI/standards-guidelines/wcag/
3. **Accessible Name and Description Computation (web reference):** https://www.w3.org/TR/accname-1.2/

Các mục để đối chiếu thêm (không phải danh sách đầy đủ tiêu chuẩn):

| Success criterion | Ý nghĩa liên quan ứng dụng |
| --- | --- |
| **1.1.1 Non-text Content** | Thay thế phù hợp cho hình ảnh/control phi văn bản |
| **1.3.1 Info and Relationships** | Cấu trúc heading, label/field, trạng thái và quan hệ |
| **1.3.2 Meaningful Sequence** | Thứ tự semantic và focus hợp lý |
| **1.4.3 Contrast (Minimum)** | Độ tương phản văn bản |
| **1.4.11 Non-text Contrast** | Trạng thái/cấu phần UI thiết yếu |
| **2.1.1 Keyboard** | Điều khiển không lệ thuộc pointer |
| **2.1.2 No Keyboard Trap** | Có thể thoát khỏi controls/overlay |
| **2.4.3 Focus Order** | Thứ tự focus không làm mất ý nghĩa |
| **2.4.7 Focus Visible** | Trạng thái focus nhận biết được khi dùng bàn phím |
| **2.5.3 Label in Name** | Accessible name tương thích visible label |
| **2.5.8 Target Size (Minimum)** | Kích thước và khoảng cách mục tiêu với các ngoại lệ |
| **3.3.1 Error Identification** | Lỗi nhập liệu được xác định rõ |
| **3.3.2 Labels or Instructions** | Hướng dẫn nhập liệu đầy đủ |
| **4.1.2 Name, Role, Value** | Control được expose đúng semantic |
| **4.1.3 Status Messages** | Thông báo tình trạng được công bố phù hợp |

**Cẩn trọng khi áp dụng WCAG cho native mobile:** Các success criteria có định nghĩa/phạm vi và ngoại lệ riêng; web CSS px, Android dp, iOS pt không là các đơn vị có thể đánh đồng. Cần kết hợp tài liệu hướng dẫn native accessibility và kiểm thiết bị thực. Không dùng bảng trên như một chứng nhận “WCAG AA đạt” nếu chưa đánh giá đầy đủ.

### 30.4. Gợi ý cập nhật regression suite

Sau khi nâng:

- **Android OS/TalkBack version:** kiểm lại gestures/reading controls, focus và Scanner.
- **Jetpack Compose/Material:** kiểm semantics merging, actions, headings, disabled states và UI test matchers.
- **iOS/VoiceOver version:** kiểm Rotor, SwiftUI grouping, UIAccessibility notifications, Dynamic Type.
- **Xcode/XCTest:** kiểm audit API availability/issue categories/behavior.
- **Localization:** kiểm accessible names và lời đọc đơn vị, số và ngày.
- **Navigation framework:** kiểm focus sau mở/đóng màn/modal.
- **Network/WorkManager:** kiểm progress/status và kết quả đến muộn.

Những thay đổi như đổi màu, thay icon hoặc tái sử dụng component mới cũng cần **accessibility regression**, vì semantics có thể thay đổi dù chức năng backend không đổi.

## Tổng kết

**TalkBack và VoiceOver không chỉ đọc text; chúng giúp người dùng khám phá cấu trúc, hiểu trạng thái và thao tác ứng dụng.** Một màn kiểm thử tốt phải trả lời: đối tượng có tên/role/value/state chính xác không, thứ tự focus có nghĩa không, hành động có thực hiện được không, và các trạng thái lỗi/lưu offline/đồng bộ có được công bố đúng mà không làm gián đoạn người dùng không?

Trên **Android**, kiểm TalkBack bằng hành trình thực, đối chiếu Compose semantics/Android Views cùng **Accessibility Scanner**, lint và Compose/Espresso/UI Automator tests. Trên **iOS**, kết hợp VoiceOver gestures/Rotor với **SwiftUI/UIKit accessibility properties**, Xcode Accessibility Inspector, XCTest/XCUITest và các accessibility audits khi framework hỗ trợ. **`testTag` hoặc `accessibilityIdentifier` chỉ giúp automation tìm phần tử, không tự biến phần tử thành control có thể hiểu và điều khiển qua screen reader.**

Ngoài screen reader, hãy kiểm **font scaling/Dynamic Type, contrast, touch targets, focus keyboard/switch, reduced motion và phương án thay thế cho bản đồ/biểu đồ/drag gestures**. Một nút có label rõ nhưng bị che ở cỡ chữ lớn hoặc không thể tới bằng Switch Control vẫn chưa accessible cho mọi nhóm người dùng mục tiêu.

Mô hình nghiệm thu hữu ích là **semantic contract → automated assertions/scanner → manual TalkBack/VoiceOver journey → test lỗi/offline/large text/alternative input → regression sau sửa**. Scanner có thể cảnh báo một vấn đề đáng sửa, nhưng **chỉ kiểm khả năng hoàn thành hành trình bằng các phương thức trợ năng thật mới cho biết ứng dụng có thực sự sử dụng được hay không**. Mọi ca chưa chạy phải ghi đúng trạng thái, không thay bằng một kết luận PASS không có chứng cứ.
