# Ghi nhận cấu hình thiết bị và công cụ hỗ trợ trong kiểm tra khả năng sử dụng

Kết quả kiểm tra khả năng sử dụng (usability testing) phụ thuộc nhiều vào bối cảnh mà người tham gia sử dụng sản phẩm. Cùng một màn hình có thể dễ thao tác trên laptop với chuột nhưng khó dùng trên điện thoại bằng một tay; một biểu mẫu có thể hiển thị đúng khi phóng to 100% nhưng bị cắt ở mức zoom 200%; một nút có thể nhìn thấy nhưng không được công nghệ đọc màn hình công bố đúng tên hoặc trạng thái. Nếu báo cáo chỉ ghi “test trên Chrome” hoặc “đã thử bằng screen reader”, nhóm phát triển khó tái hiện và khó biết kết quả có áp dụng cho thiết bị, trình duyệt hoặc công cụ hỗ trợ nào.

**Ghi nhận cấu hình thiết bị và công cụ hỗ trợ** là việc lưu có cấu trúc những thông tin môi trường thực sự ảnh hưởng đến phiên kiểm tra: loại thiết bị, hệ điều hành, trình duyệt, kích thước hiển thị, phương thức nhập, cài đặt trợ năng, công nghệ hỗ trợ, phiên bản ứng dụng, dữ liệu và điều kiện mạng. Bản ghi cần đủ chi tiết để tái lập vấn đề, đồng thời chỉ thu thập thông tin cần thiết và bảo vệ quyền riêng tư của người tham gia.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, cấu hình phiên test là một phần của bằng chứng kiểm thử. Nó giúp phân biệt lỗi sản phẩm với khác biệt môi trường, so sánh kết quả giữa các phiên, chọn ma trận thiết bị hợp lý và chuyển giao defect có thể tái hiện. Việc ghi nhận phải phản ánh cấu hình thực tế đã dùng, kể cả những thay đổi phát sinh trong phiên, thay vì chỉ ghi cấu hình dự kiến trong test plan.

## 1. Vì sao phải ghi nhận cấu hình?

Một kết quả usability không chỉ phụ thuộc vào code. Nó còn phụ thuộc cách nội dung được render, cách người dùng tương tác và cách công cụ hỗ trợ diễn giải giao diện.

Ví dụ:

- Một nút nằm ngoài vùng nhìn thấy trên màn hình nhỏ nhưng hiển thị đầy đủ trên màn hình lớn.
- Bàn phím ảo che trường nhập liệu trên điện thoại ở chế độ dọc.
- Người dùng phóng to văn bản ở mức 200% làm một thanh công cụ cố định che nội dung.
- Screen reader đọc tên nút là “button” vì accessible name bị thiếu, trong khi người kiểm thử bằng mắt thấy biểu tượng rõ ràng.
- Voice control không thể chọn một control vì nhãn hiển thị và tên trợ năng không khớp.
- Switch access cần quá nhiều lần chuyển focus để tới hành động chính.
- Tùy chọn giảm chuyển động của hệ điều hành không được ứng dụng tôn trọng.
- Trình duyệt nhúng trong ứng dụng di động xử lý focus hoặc bàn phím khác trình duyệt độc lập.
- Network chậm làm người dùng không biết thao tác đã được gửi hay chưa.

Khi cấu hình không được ghi lại, các câu hỏi điều tra thường không có câu trả lời: thiết bị thật hay giả lập, độ phân giải nào, zoom bao nhiêu, screen reader phiên bản nào, chế độ đọc nào, bàn phím vật lý hay cảm ứng, ngôn ngữ và timezone nào, ứng dụng build nào?

Ghi nhận cấu hình giúp:

1. Tái hiện điều kiện đã quan sát.
2. So sánh hai phiên test mà không nhầm khác biệt môi trường với thay đổi sản phẩm.
3. Chọn đúng thiết bị và công nghệ hỗ trợ để xác minh defect.
4. Xác định phạm vi ảnh hưởng và giới hạn kết luận.
5. Theo dõi thay đổi của hệ điều hành, trình duyệt và công cụ hỗ trợ.
6. Tạo bằng chứng có thể truy vết trong báo cáo và CI/CD.

Không cần thu thập mọi thuộc tính của thiết bị. Chỉ ghi những thông tin có liên quan tới hành vi đang kiểm tra hoặc đủ quan trọng để tái lập phiên.

## 2. Phân biệt cấu hình dự kiến và cấu hình thực tế

Test plan thường mô tả môi trường mục tiêu, ví dụ “Android, Chrome, TalkBack”. Nhưng phiên chạy thực tế có thể khác: thiết bị dùng Android phiên bản khác, Chrome được cập nhật, TalkBack có phiên bản mới hoặc một cài đặt verbosity đã được thay đổi.

Hãy ghi hai lớp thông tin:

- **Planned configuration:** tổ hợp thiết bị, trình duyệt, công cụ hỗ trợ và cài đặt dự kiến.
- **Observed configuration:** những gì thực sự được dùng trong phiên, bao gồm phiên bản, cài đặt và thay đổi giữa chừng.

Nếu không xác định được một giá trị, ghi unknown hoặc not_recorded cùng lý do. Không suy đoán phiên bản từ tên thiết bị hoặc dựa vào cấu hình mặc định. Nếu một cài đặt thay đổi trong phiên, ghi thời điểm và lý do thay đổi để kết quả trước/sau không bị gộp thành một.

## 3. Các lớp thông tin cần ghi nhận

Một bản ghi phiên kiểm tra có thể chia thành các lớp:

| Lớp | Thông tin chính | Tác động đến kết quả |
|---|---|---|
| Phiên test | Test ID, run ID, ngày giờ, build, người điều phối | Liên kết kết quả với đúng lần chạy |
| Thiết bị | Loại thiết bị, model hoặc mã thiết bị test, thật/giả lập | Hiệu năng, cảm ứng, phần cứng và kích thước |
| Hệ điều hành | Tên, version, build, patch level nếu liên quan | API, accessibility service và hành vi hệ thống |
| Hiển thị | Resolution, viewport, scale, orientation, zoom, text size | Bố cục, khả năng đọc và vùng tương tác |
| Trình duyệt/runtime | Tên, version, engine, WebView hoặc app version | Rendering, DOM, focus và compatibility |
| Input | Touch, mouse, keyboard, switch, voice | Cách điều hướng và kích hoạt control |
| Công nghệ hỗ trợ | Tên, version, mode, language và cấu hình liên quan | Speech output, focus, navigation và semantics |
| Trợ năng hệ thống | Contrast, reduced motion, captions, magnification | Cách nội dung và chuyển động được trình bày |
| Locale/time | Language, region, timezone, format | Nhãn, ngày giờ, số và nội dung bản địa hóa |
| Network | Loại kết nối, latency/throttling, offline state | Thời gian phản hồi và hành vi khi mất kết nối |
| Dữ liệu/role | Persona test, role, dataset hoặc fixture ID | Nội dung, quyền và trạng thái ban đầu |
| Bằng chứng | Screenshot, trace, note, log và consent | Hỗ trợ tái hiện và phân tích |

Mức chi tiết phụ thuộc mục tiêu. Một test kiểm tra text reflow cần viewport, zoom và text scaling; một test screen reader cần browser/OS/screen reader version và mode; một test voice control cần ngôn ngữ nhận dạng, quyền microphone và loại lệnh đã dùng.

## 4. Ghi nhận thông tin thiết bị

Với thiết bị vật lý, ghi các thuộc tính có thể ảnh hưởng tới thao tác:

- Loại: desktop, laptop, tablet, phone, kiosk hoặc thiết bị chuyên dụng.
- Nhà sản xuất và model hoặc mã inventory của thiết bị test.
- Thiết bị thật, emulator hay simulator.
- Kích thước màn hình và độ phân giải theo thông tin hệ thống.
- Orientation khi test: portrait, landscape hoặc trạng thái xoay tự động.
- Phương thức input có sẵn: touch, stylus, mouse, trackpad, keyboard, switch.
- Phần cứng liên quan: bàn phím ngoài, braille display, tai nghe hoặc microphone.
- Trạng thái pin/nguồn nếu hiệu năng hoặc hành vi tiết kiệm năng lượng là phạm vi test.

Không cần ghi serial number, IMEI, địa chỉ MAC hoặc định danh phần cứng cá nhân nếu không có lý do vận hành được phê duyệt. Dùng mã thiết bị test hoặc alias để liên kết phiên với inventory nội bộ.

### Thiết bị thật, emulator và simulator

Emulator/simulator hữu ích để kiểm tra nhiều kích thước và phiên bản nhanh, nhưng không mô phỏng hoàn toàn phần cứng, độ trễ cảm ứng, bàn phím, camera, microphone, switch hoặc hành vi của công nghệ hỗ trợ. Khi kết luận phụ thuộc phần cứng hoặc trải nghiệm thực tế, cần xác minh trên thiết bị thật phù hợp.

Ghi rõ loại môi trường:

- physical: thiết bị vật lý.
- emulator: mô phỏng phần cứng/hệ điều hành theo nền tảng.
- simulator: mô phỏng hành vi hệ điều hành hoặc thiết bị ở mức phần mềm.
- virtual_desktop: máy ảo hoặc desktop từ xa.

Không ghi một phiên chạy simulator như thể đã xác minh trên thiết bị vật lý. Trong báo cáo, nêu giới hạn của môi trường mô phỏng.

## 5. Ghi nhận hệ điều hành và phiên bản

Ghi tên hệ điều hành, phiên bản và build number nếu chúng ảnh hưởng đến hành vi. Với mobile, cần ghi bản Android/iOS và bản cập nhật liên quan; với desktop, ghi Windows/macOS/Linux distribution và version. Nếu dùng desktop ảo hoặc remote session, ghi thêm loại môi trường đó.

Một số khác biệt có thể ảnh hưởng usability:

- Cách hệ điều hành vẽ focus indicator và system dialog.
- Accessibility API và accessibility service.
- Cách bàn phím ảo xuất hiện, resize viewport hoặc đẩy nội dung.
- Text scaling, display scaling và high contrast.
- Gesture hệ thống, back navigation và switch access.
- Permission dialog, notification và keyboard layout.
- Quy tắc quản lý focus khi chuyển app hoặc đổi cửa sổ.

Ghi patch level khi defect có dấu hiệu phụ thuộc bản cập nhật. Không cần lưu mọi thông tin kernel hoặc driver nếu không liên quan tới phạm vi.

## 6. Ghi nhận màn hình, viewport và tỷ lệ hiển thị

Độ phân giải vật lý không đồng nghĩa với viewport CSS hoặc vùng nội dung ứng dụng có thể sử dụng. Cần phân biệt:

- **Physical resolution:** số pixel của màn hình theo hệ điều hành.
- **Viewport size:** vùng nội dung trình duyệt đang hiển thị, thường được đo bằng CSS pixel.
- **Device pixel ratio (DPR):** quan hệ giữa CSS pixel và device pixel trong trình duyệt.
- **Display scaling:** tỷ lệ phóng đại giao diện ở cấp hệ điều hành.
- **Browser zoom:** mức zoom của trình duyệt.
- **Text scaling/font size:** cỡ chữ hoặc scale text ở cấp hệ điều hành/ứng dụng.
- **Orientation:** chiều dọc hoặc ngang.
- **Safe area/insets:** vùng bị chiếm bởi notch, status bar, navigation bar hoặc vùng hệ thống.

Ví dụ, hai laptop cùng độ phân giải vật lý có thể có viewport khác nhau do display scaling, thanh công cụ trình duyệt hoặc kích thước cửa sổ. Ghi “1920 x 1080” một mình chưa đủ để tái hiện layout.

Với responsive web, nên ghi viewport theo CSS pixel và browser zoom. Với mobile native, ghi kích thước logical points/dp nếu công cụ cung cấp, orientation và text/display scaling. Nếu không lấy được giá trị chính xác, ghi cách quan sát hoặc giá trị gần đúng thay vì trình bày như số đo chính xác.

## 7. Ghi nhận zoom, text size và reflow

Khi kiểm tra khả năng đọc và reflow, ghi riêng các thiết lập:

- Browser zoom, ví dụ 100%, 200% hoặc 400%.
- Text scaling của hệ điều hành.
- Font size trong ứng dụng nếu có.
- Display size/display zoom của thiết bị.
- Viewport sau khi zoom hoặc sau khi mở bàn phím ảo.
- Nội dung bị cắt, che, tràn ngang hoặc thay đổi thứ tự.

Không gộp browser zoom và text scaling thành một giá trị. Chúng có thể tác động khác nhau lên layout. Một phiên test ở browser zoom 200% không tương đương với phiên text size 200% của hệ điều hành.

Nếu test khả năng reflow, ghi nội dung/route cụ thể, viewport, zoom, orientation và các thành phần cố định có ảnh hưởng. Lưu screenshot ở trạng thái ban đầu và trạng thái lỗi nếu việc ghi hình đã được cho phép.

## 8. Ghi nhận trình duyệt và runtime

Với web app, ghi:

- Tên trình duyệt và phiên bản đầy đủ.
- Rendering engine nếu cần điều tra compatibility.
- Operating system và version.
- Browser channel nếu là stable, beta, dev hoặc nightly.
- Viewport, zoom và DPR.
- Profile sạch hay profile đã có extension/cookie/cache.
- Extensions có thể ảnh hưởng accessibility hoặc nội dung.
- Chế độ private/incognito nếu dùng.
- WebView hoặc browser embedded trong app nếu không phải trình duyệt độc lập.

Với mobile app, ghi app version/build, OS version và loại runtime. Nếu nội dung được render bằng WebView, ghi version WebView/provider khi có thể. Một lỗi focus trong WebView có thể khác trình duyệt đầy đủ dù cùng engine họ Chromium.

Tránh chỉ ghi user-agent string. User-agent có thể bị rút gọn hoặc giả lập; ghi tên/version được quan sát trong browser settings hoặc automation capability, đồng thời ghi môi trường thực tế.

## 9. Ghi nhận phương thức nhập và điều hướng

Khả năng sử dụng phụ thuộc cách người tham gia tương tác. Ghi rõ input thực tế đã dùng:

- Touch một ngón hoặc nhiều ngón.
- Mouse, trackpad hoặc stylus.
- Bàn phím vật lý, layout bàn phím và các phím điều hướng.
- Switch device hoặc switch access.
- Voice control/speech recognition.
- Screen reader gesture hoặc phím tắt.
- Braille display và cách nhập/đọc.
- Điều khiển bằng remote hoặc thiết bị chuyên dụng.

Với keyboard-only test, ghi thứ tự focus, cách vào/ra control, trạng thái focus visible, phím được dùng và có trap focus hay không. Với touch, ghi gesture, số ngón, orientation và vùng tương tác. Với switch access, ghi chế độ scan, số lần chuyển focus và thao tác xác nhận nếu có liên quan.

Không kết luận “hỗ trợ bàn phím” chỉ vì có thể nhấn Tab. Cần ghi cả khả năng tới control, thứ tự điều hướng, thao tác kích hoạt, focus indicator và cách thoát khỏi component.

## 10. Ghi nhận screen reader

Khi test với screen reader, chỉ ghi tên công cụ là chưa đủ. Kết quả phụ thuộc tổ hợp screen reader, hệ điều hành, trình duyệt/app và cấu hình người dùng.

Các thông tin nên ghi:

- Tên screen reader và phiên bản.
- OS version/build.
- Browser/app và version.
- Ngôn ngữ đọc/speech synthesizer nếu liên quan.
- Speech rate, verbosity hoặc punctuation level khi chúng ảnh hưởng quan sát.
- Browse/virtual cursor mode, focus/forms mode hoặc chế độ điều hướng tương ứng.
- Cách điều hướng: Tab, heading, landmark, rotor, touch exploration hoặc shortcut.
- Braille display model/driver nếu được dùng trong phiên.
- Các add-on hoặc extension có thể thay đổi output.

Ví dụ tổ hợp có thể gặp:

| Nền tảng | Screen reader | Cấu hình cần ghi |
|---|---|---|
| Windows desktop | NVDA hoặc JAWS | Version, browser/version, speech/verbosity, browse/focus mode, add-on liên quan |
| macOS/iOS | VoiceOver | OS version, Safari/app, VoiceOver version theo OS, rotor và verbosity liên quan |
| Android | TalkBack | Android version, TalkBack version, browser/app, speech language và touch exploration |
| Linux desktop | Orca | Distribution/version, desktop environment, browser và speech backend |

Tên sản phẩm không thay thế phiên bản. Ví dụ, ghi NVDA nhưng không ghi version sẽ làm khó đối chiếu thay đổi giữa các bản. Nếu phiên bản screen reader gắn chặt với OS và không thể đọc riêng, ghi version OS cùng nguồn xác định.

### Ghi nhận output mà không làm mất ngữ cảnh

Khi ghi nhận screen reader, mô tả:

- Phần tử đang có focus và accessible role/name/state được công bố.
- Thứ tự đọc và điều hướng.
- Nội dung bị bỏ qua, đọc lặp hoặc đọc sai.
- Thông báo động có được công bố và đúng thời điểm không.
- Người dùng có thể quay lại hoặc chuyển vùng điều hướng không.
- Cách tái hiện: phím, gesture hoặc lệnh cụ thể.

Nếu dùng speech viewer hoặc công cụ ghi output, ghi tên và version của công cụ đó. Một transcript ghi lại lời đọc hữu ích nhưng không thay thế quan sát tương tác thực tế, vì focus, timing và thao tác người dùng cũng quan trọng.

## 11. Ghi nhận magnifier và cài đặt hiển thị trợ năng

Với screen magnification, ghi:

- Công cụ phóng đại: hệ điều hành, ứng dụng hoặc browser extension.
- Version nếu là phần mềm riêng.
- Mức magnification.
- Chế độ follow focus, follow pointer hoặc lens/full-screen.
- Vị trí vùng phóng đại và cách di chuyển.
- Màn hình đơn hay nhiều màn hình.
- Cài đặt contrast, color inversion hoặc filter nếu có.

Một số lỗi chỉ xuất hiện khi focus chuyển ra ngoài vùng phóng đại hoặc khi tooltip/overlay nằm dưới lens. Hãy ghi bước điều hướng làm vùng phóng đại thay đổi, không chỉ ghi mức zoom.

Với high contrast/forced colors, ghi cài đặt hệ điều hành và browser, theme đang dùng và liệu ứng dụng có override màu hay không. Không dùng screenshot mặc định để suy luận rằng người tham gia đã bật high contrast; hãy ghi từ cấu hình thực tế.

## 12. Ghi nhận voice control và speech recognition

Khi test voice control, ghi:

- Tên công cụ và phiên bản.
- OS/browser/app version.
- Ngôn ngữ, dialect hoặc locale nhận dạng.
- Microphone và loại thiết bị đầu vào nếu liên quan.
- Permission microphone và trạng thái quyền riêng tư.
- Chế độ command/control hay dictation.
- Câu lệnh thực tế đã nói hoặc mã hóa an toàn trong test note.
- Kết quả nhận dạng, control được chọn và phản hồi của giao diện.

Không ghi âm giọng nói của người tham gia nếu chưa có consent rõ ràng và quy trình lưu trữ phù hợp. Có thể ghi câu lệnh do người kiểm thử dùng trong môi trường test, nhưng không ghi thông tin cá nhân hoặc nội dung riêng tư ngoài phạm vi.

Voice control có thể chọn phần tử bằng accessible name, text hiển thị hoặc nhãn được hệ thống nhận dạng. Khi lỗi, ghi rõ label hiển thị, accessible name nếu kiểm tra được, câu lệnh và danh sách lựa chọn mà công cụ hiển thị.

## 13. Ghi nhận switch access và thiết bị nhập thay thế

Switch access có thể dùng một hoặc nhiều switch để quét qua control và kích hoạt lựa chọn. Trải nghiệm phụ thuộc scan mode, tốc độ quét, nhóm focus, thứ tự điều hướng và cấu hình switch.

Ghi:

- Công cụ switch access hoặc accessibility feature của OS.
- OS version và công cụ version.
- Loại switch, số switch và phương thức kết nối nếu liên quan.
- Automatic/manual scanning, scan interval và nhóm điều hướng.
- Cách chọn, giữ, back hoặc thoát.
- Số bước/scan để tới control mục tiêu.
- Focus order và khả năng nhận biết item đang được chọn.

Không chỉ đếm số lần nhấn. Ghi cả thời gian chờ, khả năng dự đoán thứ tự và việc người dùng có thể quay lại khi bỏ lỡ control. Nếu người tham gia dùng thiết bị cá nhân, chỉ thu thông tin kỹ thuật cần thiết; không yêu cầu mã serial hoặc thông tin định danh không liên quan.

## 14. Ghi nhận captions, transcripts và media controls

Với nội dung âm thanh/video, ghi:

- Player và version hoặc runtime.
- Captions/subtitles bật hay tắt.
- Ngôn ngữ caption và nguồn caption: authored, generated hoặc live.
- Kích thước, màu, nền và vị trí caption nếu người dùng có thể thay đổi.
- Transcript có sẵn hay không.
- Keyboard access và screen reader label của control media.
- Tốc độ phát, audio description hoặc track ngôn ngữ nếu có.
- Trạng thái mute/volume và thiết bị audio khi liên quan.

Một video có caption không đồng nghĩa caption đồng bộ hoặc đầy đủ. Ghi đoạn thời gian, từ/câu bị thiếu, speaker identification và âm thanh phi lời nói có ý nghĩa. Nếu test live captions, ghi language, network condition và độ trễ quan sát được.

## 15. Ghi nhận cài đặt trợ năng của hệ điều hành

Một số cài đặt hệ điều hành có thể thay đổi hành vi của ứng dụng. Chọn các cài đặt liên quan tới mục tiêu test:

| Cài đặt | Điều cần ghi |
|---|---|
| Reduced motion | Bật/tắt; ứng dụng có giảm animation hay không |
| High contrast/forced colors | Theme, mode và trạng thái override màu |
| Text size/display scaling | Giá trị hoặc mức được hệ thống hiển thị |
| Color filters/inversion | Loại filter và trạng thái bật |
| Captions/live captions | Ngôn ngữ, kiểu hiển thị và trạng thái |
| Sticky/Filter/Toggle Keys | Tính năng bật và cài đặt liên quan khi test keyboard |
| On-screen keyboard | Bàn phím, layout, floating/docked và cách resize viewport |
| Touch accommodations | Thời gian giữ, bỏ qua lặp hoặc điều chỉnh chạm nếu liên quan |
| Focus/keyboard navigation | Cài đặt điều hướng và focus indicator |
| Magnification | Công cụ, mức và chế độ theo dõi |

Không cần bật tất cả cài đặt trợ năng trong mọi phiên. Chọn theo test objective, ghi trạng thái thực tế và không thay đổi thiết lập cá nhân của người tham gia nếu chưa được đồng ý.

## 16. Locale, ngôn ngữ và timezone

Locale có thể thay đổi text, ngày tháng, số thập phân, tiền tệ, thứ tự bàn phím và giọng đọc. Ghi:

- Ngôn ngữ giao diện ứng dụng.
- Ngôn ngữ trình duyệt hoặc hệ điều hành nếu khác.
- Region/locale.
- Timezone của thiết bị và timezone được ứng dụng cấu hình.
- Format ngày, giờ, số và tiền tệ nếu liên quan.
- Ngôn ngữ/dialect của screen reader hoặc voice recognition.
- Keyboard layout và input method.

Ví dụ, cùng một timestamp có thể hiển thị theo ngày-tháng-năm hoặc tháng-ngày-năm; screen reader có thể phát âm số hoặc ký hiệu khác nhau theo ngôn ngữ. Không suy luận timezone từ vị trí địa lý của người tham gia. Ghi timezone đã cấu hình trong phiên, ví dụ Asia/Ho_Chi_Minh, nếu cần tái lập.

## 17. Ghi nhận network và điều kiện môi trường

Usability có thể thay đổi khi ứng dụng phản hồi chậm hoặc mất kết nối. Ghi những điều kiện có ảnh hưởng:

- Wi-Fi, Ethernet, cellular hoặc môi trường mô phỏng.
- Latency/throttling profile nếu dùng công cụ giả lập mạng.
- Online, offline, intermittent connection hoặc packet loss nếu thuộc phạm vi.
- Proxy/VPN hoặc remote desktop nếu làm thay đổi đường truyền.
- API/backend environment và region nếu cần tái hiện.
- Thời điểm test và build/version ứng dụng.

Nếu dùng network throttling trong DevTools hoặc test harness, ghi tên profile và các thông số được cấu hình. Không ghi mật khẩu Wi-Fi, VPN credential hoặc địa chỉ nội bộ nhạy cảm vào report chung.

## 18. Ghi nhận phiên bản ứng dụng, build và feature flags

Một cấu hình thiết bị chỉ có ý nghĩa khi liên kết với đúng phiên bản sản phẩm:

- Application version/build number.
- Commit SHA hoặc release identifier nếu test từ build nội bộ.
- API/backend version nếu thay đổi có thể ảnh hưởng UI.
- Feature flags và experiment variant liên quan.
- Environment: local, test, staging hoặc production-like.
- Dataset/fixture version và trạng thái ban đầu.
- User role/permission của tài khoản test.

Không ghi secret hoặc token để nhận diện môi trường. Dùng alias, resource ID hoặc environment name. Nếu feature flag thay đổi trong phiên, ghi thời điểm và giá trị trước/sau.

## 19. Cấu trúc bản ghi cấu hình phiên test

Một bản ghi nên có cấu trúc ổn định để có thể tìm kiếm và so sánh. Ví dụ YAML dưới đây minh họa metadata của một phiên web usability có keyboard và screen reader:

~~~yaml
session:
  run_id: usability-2026-042
  test_case_id: UI-A11Y-014
  started_at: "2026-12-11T09:00:00+07:00"
  environment: staging
  app_version: "4.8.2-test.17"
  commit: "a1b2c3d4"

device:
  kind: physical
  category: laptop
  model_alias: qa-laptop-07
  os: Windows
  os_version: "11"
  os_build: "recorded-build"

display:
  resolution_px: "1920x1080"
  viewport_css_px: "1280x720"
  device_pixel_ratio: 1.5
  browser_zoom_percent: 100
  text_scale: "default"
  orientation: landscape

browser:
  name: Firefox
  version: "recorded-version"
  channel: stable
  profile: clean-test-profile

input:
  primary: keyboard
  additional: [mouse]
  keyboard_layout: en-US

assistive_technology:
  type: screen_reader
  name: NVDA
  version: "recorded-version"
  language: en
  navigation_mode: browse
  speech_rate: "participant-preference"

accessibility_settings:
  reduced_motion: false
  high_contrast: false
  magnification: "off"

locale:
  app_language: en
  region: US
  timezone: America/New_York

network:
  profile: standard-test-network
  throttling: none

evidence:
  notes_id: notes-014
  screenshot_ids: [shot-01, shot-02]
  trace_id: trace-014
  consent_recorded: true
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc, không phải cấu hình bắt buộc. Thay bằng thông tin đã quan sát trong phiên. Không dùng dữ liệu người tham gia thật trong ví dụ hoặc commit bản ghi có thông tin cá nhân vào repository công khai.

### Trường bắt buộc và trường tùy chọn

Một schema thực tế nên phân biệt:

- **Required:** session/run ID, test case, app build, thiết bị hoặc môi trường, OS, browser/app runtime, input chính, công nghệ hỗ trợ nếu có, ngày giờ và kết quả.
- **Conditional:** screen reader settings khi test screen reader; zoom/viewport khi test reflow; microphone khi test voice control; network profile khi test latency.
- **Optional:** model phần cứng, DPR, patch level hoặc add-on nếu không ảnh hưởng mục tiêu.
- **Unknown/not recorded:** giá trị không thể xác định; kèm lý do nếu ảnh hưởng khả năng tái lập.

Đừng đánh dấu một field là false khi chưa biết trạng thái. false, unknown và not_applicable là các giá trị khác nhau.

## 20. Ghi lại thay đổi cấu hình trong phiên

Người tham gia có thể thay đổi zoom, orientation, text size, screen reader mode hoặc input device trong khi làm nhiệm vụ. Những thay đổi này có thể là một phần của hành vi thực tế và không nên bị xem là sai lệch cần loại bỏ.

Ghi một event log ngắn:

| Thời điểm | Thay đổi | Lý do | Tác động/quan sát |
|---|---|---|---|
| 09:12 | Zoom 100% → 200% | Người tham gia cần đọc nội dung | Menu bắt đầu che tiêu đề |
| 09:18 | Chuyển portrait → landscape | Bảng dữ liệu khó xem | Cột cuối xuất hiện |
| 09:24 | Bật screen reader browse mode | Điều hướng theo heading | Heading cấp 2 bị bỏ qua |

Ví dụ chỉ minh họa cách ghi log. Trong phiên thực tế, ghi mốc thời gian tương đối hoặc timestamp theo quy tắc của nghiên cứu. Không chỉnh sửa cấu hình giữa phiên để “làm cho test chạy được” mà không ghi lại thay đổi; nếu cần thử một biến thể khác, tạo một segment hoặc test condition riêng.

## 21. Chọn ma trận thiết bị và công cụ hỗ trợ

Không thể kiểm tra mọi tổ hợp thiết bị, OS, browser và assistive technology. Hãy chọn theo rủi ro, tần suất sử dụng, dữ liệu hỗ trợ và nhóm người dùng mục tiêu.

Các bước:

1. Liệt kê nền tảng và công nghệ hỗ trợ sản phẩm tuyên bố hỗ trợ.
2. Thu thập dữ liệu sử dụng tổng hợp nếu có và được phép.
3. Xác định các luồng quan trọng: đăng nhập, tìm kiếm, thanh toán, tạo nội dung, quản lý tài khoản.
4. Xác định rủi ro trợ năng và usability của từng luồng.
5. Chọn tổ hợp có mức sử dụng cao, rủi ro cao hoặc khác biệt kỹ thuật đáng kể.
6. Bổ sung thiết bị thật cho các hành vi không mô phỏng đáng tin cậy.
7. Ghi rõ phần chưa được kiểm tra và giới hạn coverage.

Có thể dùng pairwise testing để giảm số tổ hợp, nhưng không nên áp dụng máy móc cho tổ hợp screen reader/browser/OS có rủi ro tương tác cao. Một số cặp công nghệ có hành vi riêng cần test trực tiếp.

### Ví dụ ma trận chọn mẫu

| Nhóm test | Thiết bị/runtime | Công cụ hỗ trợ hoặc cấu hình | Mục tiêu |
|---|---|---|---|
| Desktop keyboard | Windows + browser stable | Keyboard-only, zoom 200% | Focus order, visible focus, reflow |
| Desktop screen reader | Windows + browser được hỗ trợ | NVDA hoặc JAWS | Name/role/state, heading, landmark, form |
| Apple platform | macOS/iOS + Safari | VoiceOver | Rotor, touch/keyboard navigation, announcements |
| Android mobile | Thiết bị Android thật | TalkBack, text scaling | Touch exploration, focus, keyboard, responsive layout |
| Magnification | Desktop hoặc mobile thật | OS magnifier, high contrast | Reflow, focus tracking, content visibility |
| Voice/switch | Thiết bị phù hợp | Voice control hoặc switch access | Tên control, scan order, thao tác thay thế |

Ma trận phải phản ánh sản phẩm thực tế hỗ trợ. Không ghi một tổ hợp chưa chạy như đã pass chỉ vì một tổ hợp gần giống hoạt động tốt.

## 22. Thiết lập baseline và kiểm soát thay đổi

Đối với regression, cần một baseline được quản lý:

- Thiết bị và cấu hình chuẩn cho từng test case.
- Phiên bản OS/browser/assistive technology đã xác minh.
- App build hoặc commit được kiểm tra.
- Dataset/role/feature flags.
- Các bước setup và reset.
- Expected behavior và tiêu chí quan sát.

Khi nâng browser, OS hoặc screen reader, tạo baseline mới sau khi đánh giá. Không âm thầm thay version trong một test run rồi so sánh kết quả như thể môi trường không đổi.

Với test thiết bị dùng chung, ghi inventory alias và trạng thái trước/sau. Reset profile và dữ liệu test theo quy trình; không reset cài đặt cá nhân của người tham gia. Nếu cài đặt không thể khôi phục chính xác, đánh dấu thiết bị cần kiểm tra trước khi tái sử dụng.

## 23. Quy trình thực hiện một phiên usability có ghi cấu hình

### Trước phiên

1. Xác định test objective, task và tiêu chí quan sát.
2. Chọn tổ hợp thiết bị/runtime/công nghệ hỗ trợ.
3. Kiểm tra thiết bị thật hay môi trường mô phỏng.
4. Ghi version, viewport, zoom, input và cài đặt trợ năng.
5. Xác minh app build, backend environment, role và test data.
6. Kiểm tra công cụ ghi hình/ghi âm và consent.
7. Đặt session ID và chuẩn bị nơi lưu bằng chứng có quyền truy cập phù hợp.

### Trong phiên

1. Ghi lại cấu hình thực tế trước khi bắt đầu task.
2. Ghi bước thao tác, thời điểm và kết quả quan sát được.
3. Ghi các thay đổi thiết bị/cài đặt ngay khi xảy ra.
4. Phân biệt lời người tham gia, quan sát của moderator và suy luận của tester.
5. Thu bằng chứng theo consent và quy tắc bảo vệ dữ liệu.
6. Không thay đổi cài đặt âm thầm để bỏ qua vấn đề.

### Sau phiên

1. Kiểm tra metadata đã đầy đủ và khớp artifact.
2. Đánh dấu field unknown/not applicable nếu cần.
3. Liên kết finding với session ID và cấu hình thực tế.
4. Redact dữ liệu nhạy cảm trước khi chia sẻ.
5. Lưu artifact theo retention policy.
6. Reset môi trường test và xác minh thiết bị sẵn sàng cho phiên tiếp theo.

## 24. Ghi nhận quan sát và bằng chứng

Một finding tốt phải liên kết được hành vi với cấu hình:

~~~text
Finding ID: UX-214
Session: usability-2026-042
Task: Submit the profile form
Observed configuration:
  Device: qa-laptop-07 (physical)
  OS: Windows 11, recorded build
  Browser: Firefox, recorded version
  Assistive technology: NVDA, recorded version
  Navigation: keyboard + browse mode
Observed behavior:
  After submit, focus remains on the submit button.
  The success message is visible but is not announced.
Expected behavior:
  Completion status is programmatically exposed and announced.
Evidence:
  trace-014, screenshot-02, notes-014
~~~

Đây là ví dụ cấu trúc. Mô tả actual và expected riêng biệt; tránh kết luận “screen reader lỗi” nếu chưa thử lại trên tổ hợp được hỗ trợ và chưa kiểm tra accessible tree/announcement. Ghi rõ bước tái hiện và điểm bắt đầu.

Screenshot hữu ích với layout, focus indicator và clipping nhưng không thể tự ghi lại speech output hoặc hành vi của switch. Với các test đó, bổ sung note, transcript đã được phép lưu, event log hoặc video/audio khi có consent hợp lệ.

## 25. Phân biệt usability observation và accessibility conformance

Usability testing quan sát người dùng có thể hoàn thành nhiệm vụ, hiểu nội dung và điều hướng hiệu quả trong bối cảnh thực tế. Accessibility testing kiểm tra khả năng tiếp cận, semantics và tiêu chí phù hợp với tiêu chuẩn hoặc yêu cầu sản phẩm.

Hai loại kiểm tra bổ trợ nhau nhưng không thay thế nhau:

- Một người tham gia hoàn thành task không chứng minh sản phẩm đáp ứng mọi tiêu chí accessibility.
- Một automated accessibility scan không chứng minh trải nghiệm với screen reader hoặc switch access là dễ sử dụng.
- Một phiên screen reader đơn lẻ không đại diện cho mọi screen reader/browser/OS.
- Một defect có thể vừa là lỗi accessibility vừa là vấn đề usability; report nên chỉ rõ tác động và bằng chứng.

Khi báo cáo, ghi tiêu chí hoặc yêu cầu đang được kiểm tra, tổ hợp công nghệ, quan sát thực tế và phạm vi kết luận. Không suy rộng kết quả từ một thiết bị sang toàn bộ nền tảng.

## 26. Ghi nhận cấu hình cho automated và manual test

### Automated test

Automation có thể lấy một số metadata trực tiếp:

- Browser name/version và capabilities.
- Viewport, DPR và device emulation profile.
- OS/runner image.
- App build, test ID và run ID.
- Network throttling hoặc locale được cấu hình trong harness.

Nhưng automation không nhất thiết phản ánh đầy đủ thiết bị thật hoặc assistive technology thực tế. Ví dụ, browser automation có thể mô phỏng viewport mobile nhưng không thay thế TalkBack trên thiết bị Android thật.

Ghi nguồn của metadata:

- observed: đọc từ thiết bị hoặc runtime đang chạy.
- configured: được đặt trong test harness.
- reported: được người điều phối hoặc người tham gia cung cấp.
- unknown: không xác định được.

Điều này tránh nhầm giá trị cấu hình giả lập với giá trị quan sát từ hệ thống.

### Manual test

Với manual test, dùng form/worksheet nhất quán để moderator ghi phiên bản và cài đặt trước task. Nếu người tham gia dùng thiết bị cá nhân, có thể yêu cầu họ đọc thông tin version hoặc chọn mức cấu hình từ giao diện cài đặt, nhưng không yêu cầu cung cấp thông tin định danh thiết bị không cần thiết.

Không dựa hoàn toàn vào trí nhớ sau phiên. Ghi ngay khi bắt đầu và khi thay đổi cấu hình.

## 27. Tự động thu metadata một cách có kiểm soát

Automation có thể thu metadata hỗ trợ tái lập nhưng cần tránh fingerprinting quá mức. Chỉ lấy thông tin cần cho test:

- Browser automation capabilities.
- Viewport và DPR.
- Locale/timezone đã cấu hình.
- OS/runner image và app build.
- Feature flags và test data identifier.

Không thu thập toàn bộ font list, danh sách thiết bị, IP cá nhân, serial, MAC, lịch sử browser hoặc danh sách extension của người tham gia nếu không có nhu cầu và căn cứ rõ. Metadata cần được giới hạn, có mục đích, retention và quyền truy cập xác định.

Nếu dùng script thu metadata, ghi rõ nguồn và thời điểm lấy. Không để script tự thay đổi setting của thiết bị trước khi chụp snapshot.

## 28. Quyền riêng tư và consent khi ghi phiên

Usability session có thể chứa giọng nói, khuôn mặt, thông tin tài khoản, dữ liệu nhập, nội dung riêng tư hoặc dấu hiệu về tình trạng trợ năng của người tham gia. Đây là dữ liệu cần được xử lý cẩn trọng.

Nguyên tắc:

- Giải thích trước mục đích ghi nhận, loại dữ liệu và người được truy cập.
- Xin consent phù hợp trước khi ghi âm, ghi hình hoặc lưu output có thể nhận diện người tham gia.
- Cho phép người tham gia biết cách dừng ghi hoặc từ chối phần ghi hình.
- Dùng participant ID thay tên thật trong test notes.
- Che email, số điện thoại, địa chỉ, token và nội dung riêng tư trên screenshot.
- Chỉ thu metadata thiết bị có liên quan tới test.
- Lưu artifact trong nơi có kiểm soát truy cập và thời hạn retention.
- Xóa hoặc ẩn danh dữ liệu khi hết mục đích lưu trữ theo policy.

Không đưa raw audio, video, transcript hoặc ảnh có thông tin cá nhân vào repository source. Không ghi thông tin sức khỏe hoặc suy luận về người tham gia nếu không cần thiết và không được phép.

## 29. Quản lý artifact và truy vết

Mỗi artifact nên liên kết với session/test/run ID và có metadata tối thiểu:

- Artifact ID và loại file.
- Session ID, test ID, run ID, attempt ID.
- Thời điểm tạo và timezone.
- Cấu hình thiết bị/công cụ liên quan.
- Build/commit và môi trường.
- Người hoặc service tạo artifact.
- Consent/retention classification nếu có dữ liệu người tham gia.
- Hash/digest nếu cần xác minh tính toàn vẹn.

Đặt tên artifact có cấu trúc nhưng không chứa PII:

~~~text
<run-id>/<session-id>/<artifact-type>/<artifact-id>

Ví dụ:
usability-2026-042/session-014/trace/trace-014.zip
usability-2026-042/session-014/screenshot/shot-02.png
~~~

Không lưu artifact vào thư mục public hoặc cache dùng chung nếu có thể chứa dữ liệu nhạy cảm. Khi cần chia sẻ defect với nhóm phát triển, tạo bản đã redact và giữ bản gốc trong nơi được kiểm soát theo retention policy.

## 30. Tái hiện defect từ bản ghi cấu hình

Khi nhận defect usability/accessibility, người điều tra nên tái hiện theo thứ tự:

1. Lấy session ID, test ID, build và finding.
2. Xác minh app build/commit và test data.
3. Chuẩn bị đúng loại thiết bị hoặc môi trường mô phỏng đã ghi.
4. Cài OS/browser/runtime version tương ứng nếu còn được hỗ trợ.
5. Cấu hình viewport, zoom, orientation, locale và input.
6. Cài và cấu hình assistive technology đúng version/mode nếu cần.
7. Dùng cùng role, dữ liệu và feature flags.
8. Thực hiện lại bước tái hiện và thu bằng chứng mới.
9. Nếu không tái hiện được, thay đổi từng biến một để tìm yếu tố khác biệt.

Không cập nhật đồng thời browser, OS, screen reader và build rồi kết luận defect đã hết. Thay từng biến có kiểm soát giúp xác định điều kiện gây ra khác biệt.

Nếu thiết bị hoặc version cũ không còn khả dụng, ghi rõ môi trường thay thế và giới hạn. Kết quả “không tái hiện trên cấu hình mới” không tự động bác bỏ finding trên cấu hình cũ.

## 31. Phân tích sai khác giữa hai phiên

Khi hai phiên có kết quả khác nhau, so sánh cấu hình theo nhóm:

| Nhóm | Câu hỏi so sánh |
|---|---|
| Build/data | Có cùng commit, feature flag, role và dataset không? |
| Device/OS | Thiết bị thật hay emulator? OS/build có khác không? |
| Display | Viewport, zoom, DPR, orientation và text scale có giống không? |
| Browser/runtime | Browser/WebView version, profile và extension có khác không? |
| Assistive technology | Công cụ, version, language, mode và verbosity có giống không? |
| Input | Keyboard, touch, mouse, switch hoặc voice có thay đổi không? |
| Locale/time | Language, region, timezone và keyboard layout có khác không? |
| Network | Latency, offline state, proxy hoặc backend region có khác không? |
| Procedure | Bước test, thứ tự thao tác và trạng thái ban đầu có giống không? |

Đánh dấu mỗi khác biệt là có thể ảnh hưởng, ít khả năng ảnh hưởng hoặc chưa rõ. Nếu nhiều yếu tố cùng thay đổi, tạo phiên kiểm tra đối chứng thay vì quy nguyên nhân ngay.

## 32. Version drift và lịch cập nhật

OS, browser và assistive technology được cập nhật độc lập. Một tổ hợp từng ổn định có thể thay đổi sau update; một tổ hợp cũ có thể không còn được vendor hỗ trợ.

Quản lý drift:

- Ghi version thực tế trong mỗi phiên.
- Duy trì danh sách tổ hợp được hỗ trợ và ngày xác minh gần nhất.
- Theo dõi lịch update OS/browser/assistive technology.
- Chạy smoke test trên tổ hợp chuẩn sau khi nâng version.
- Tạo baseline mới sau khi đánh giá kết quả.
- Không tự động update browser/driver trong một test run cần tái lập.
- Lưu commit/build và version metadata cùng kết quả.
- Ghi rõ tổ hợp đã hết hỗ trợ hoặc không còn khả năng tái hiện.

Với thiết bị vật lý dùng chung, tránh auto-update giữa một phiên hoặc giữa các bước trong cùng một test campaign. Nếu update bắt buộc, tạo record thay đổi và đánh dấu phiên bản trước/sau.

## 33. Troubleshooting khi thiếu hoặc sai metadata

| Triệu chứng | Metadata cần kiểm tra | Hành động |
|---|---|---|
| Layout không tái hiện | Viewport, zoom, DPR, display scale, orientation | Đo lại viewport và cấu hình display |
| Screen reader đọc khác | OS, browser, screen reader version, mode, language | Xác minh đúng tổ hợp và cài đặt |
| Focus khác giữa thiết bị | Browser/runtime, keyboard mode, app build | Kiểm tra DOM/accessibility tree và thứ tự focus |
| Voice command không nhận | Language/dialect, microphone permission, input device | Ghi lại command, permission và thiết bị đầu vào |
| Caption khác nội dung | Player, track, language, source/version | Xác minh đúng media asset và caption track |
| Test automation pass nhưng manual fail | Emulation vs physical device, assistive technology | Chạy trên thiết bị thật và công cụ hỗ trợ thật |
| Defect chỉ xuất hiện khi zoom | Zoom level, text scale, viewport | Tách từng cài đặt và tái hiện |
| Kết quả khác sau update | Version drift, patch/build | Khôi phục baseline cũ hoặc ghi baseline mới |
| Không biết cấu hình phiên | Metadata source và worksheet | Đánh dấu unknown; không suy đoán; bổ sung bước thu nhận ở lần sau |

Không lấp chỗ trống bằng giá trị mặc định giả định. Một bản ghi có unknown trung thực hữu ích hơn một cấu hình có vẻ đầy đủ nhưng sai.

## 34. Những anti-pattern cần tránh

- **Chỉ ghi tên trình duyệt:** thiếu version, OS, viewport và runtime.
- **Ghi cấu hình dự kiến thay cho cấu hình thực tế:** bỏ sót version drift và thay đổi trong phiên.
- **Gộp resolution, viewport và zoom:** làm sai điều kiện tái hiện layout.
- **Ghi “screen reader” chung chung:** không xác định được công cụ, version và mode.
- **Coi emulator là thiết bị thật:** bỏ qua phần cứng và hành vi input thực tế.
- **Không ghi ngôn ngữ/locale:** khó tái hiện speech, ngày giờ và nội dung bản địa hóa.
- **Thay cài đặt giữa phiên mà không ghi:** trộn nhiều điều kiện trong cùng finding.
- **Thu thập fingerprint không cần thiết:** tăng rủi ro riêng tư mà không cải thiện kết quả.
- **Ghi âm/ghi hình không có consent phù hợp:** tạo rủi ro dữ liệu người tham gia.
- **Dùng screenshot làm bằng chứng duy nhất:** bỏ sót speech, focus sequence, timing và switch scan.
- **Suy rộng từ một tổ hợp:** kết luận quá mức so với coverage thực tế.
- **Cập nhật tự động trong campaign:** khiến các phiên không còn so sánh được.
- **Không liên kết artifact với session/build:** mất khả năng truy vết.
- **Không ghi unknown:** dẫn tới suy đoán sai khi điều tra defect.

## 35. Checklist ghi nhận cấu hình

**Phiên và sản phẩm**

- [ ] Có session ID, run/test ID, thời gian và người điều phối hoặc service tạo record.
- [ ] Ghi app version/build, commit, environment, role và test data.
- [ ] Phân biệt planned configuration và observed configuration.

**Thiết bị và runtime**

- [ ] Ghi loại thiết bị, alias và physical/emulator/simulator.
- [ ] Ghi OS version/build khi liên quan.
- [ ] Ghi browser/app/WebView version.
- [ ] Ghi viewport, resolution, DPR, zoom, text scale và orientation khi cần.
- [ ] Ghi input method và thiết bị hỗ trợ liên quan.

**Assistive technology và cài đặt**

- [ ] Ghi tên/version screen reader, magnifier, voice control hoặc switch access.
- [ ] Ghi language, mode, verbosity, speech rate hoặc scan setting khi ảnh hưởng kết quả.
- [ ] Ghi high contrast, reduced motion, captions, text scaling và cài đặt trợ năng liên quan.
- [ ] Ghi locale, region, timezone và keyboard layout khi cần.
- [ ] Ghi network profile và điều kiện offline/throttling nếu thuộc phạm vi.

**Bằng chứng và quyền riêng tư**

- [ ] Finding liên kết với session, build và cấu hình thực tế.
- [ ] Ghi thay đổi cấu hình theo thời điểm.
- [ ] Lưu screenshot/trace/note phù hợp với phương thức test.
- [ ] Có consent trước khi ghi âm/ghi hình hoặc lưu dữ liệu có thể nhận diện.
- [ ] Redact secret và dữ liệu cá nhân; áp dụng quyền truy cập và retention.
- [ ] Đánh dấu unknown/not applicable thay vì suy đoán.

Ghi nhận cấu hình thiết bị và công cụ hỗ trợ giúp usability test có bối cảnh rõ ràng, có thể tái hiện và so sánh. Hãy lưu những thuộc tính thực sự ảnh hưởng tới task, phân biệt cấu hình dự kiến với cấu hình quan sát, ghi version và thay đổi trong phiên, đồng thời liên kết finding với build và artifact. Khi kết hợp ma trận thiết bị có chủ đích với quy tắc consent, redaction và retention, nhóm có thể điều tra defect chính xác hơn mà vẫn tôn trọng quyền riêng tư của người tham gia.
