# Kiểm tra độ tương phản, vùng chạm và thông tin không chỉ dựa vào màu

## 1. Vì sao ba yêu cầu này phải được kiểm tra cùng nhau?

Trong một ứng dụng di động, người dùng phải **nhìn thấy**, **hiểu được** và **thực hiện được** các thao tác. Một nút có màu nổi bật nhưng chữ khó đọc vẫn gây cản trở; một biểu tượng dễ nhận ra nhưng vùng chạm quá nhỏ vẫn khó sử dụng; một lỗi chỉ được biểu thị bằng màu đỏ có thể bị bỏ qua khi người dùng không phân biệt được màu hoặc dùng trình đọc màn hình.

Bài học thuộc chương **Thích ứng và tiếp cận** của module **MOBILE_APPLICATION_DEVELOPMENT**, áp dụng cho ứng dụng Android và iOS dùng SDK gốc, Android Views hoặc Jetpack Compose, UIKit hoặc SwiftUI. Trọng tâm là **kiểm tra có bằng chứng** và sửa các vấn đề sau:

1. **Độ tương phản (contrast):** nội dung chữ, đường viền cần thiết, biểu tượng và trạng thái có đủ độ phân biệt với nền hay không?
2. **Vùng chạm (touch target):** người dùng có thể chạm đúng mục tiêu bằng ngón tay, điều khiển hỗ trợ hoặc con trỏ mà không thường xuyên chạm nhầm không?
3. **Thông tin không chỉ dựa vào màu (use of color):** trạng thái, lỗi, mức độ quan trọng và dữ liệu biểu đồ có còn hiểu được khi không phân biệt được màu không?

Ví dụ xuyên suốt là ứng dụng **Sổ tay công việc ngoại tuyến**. Danh sách ghi chú có ba trạng thái `Đã đồng bộ`, `Chờ đồng bộ` và `Lỗi đồng bộ`; mỗi hàng có nút mở ghi chú, biểu tượng thử lại, ngày cập nhật và một số trường nhập liệu. Chúng ta cần bảo đảm cả người dùng có thị lực yếu, khó phân biệt màu, hạn chế vận động hoặc dùng VoiceOver/TalkBack đều hoàn thành được công việc.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt chuẩn WCAG áp dụng cho **chữ**, **thành phần phi văn bản** và **tương tác dùng con trỏ**, không trộn các ngưỡng thành một con số duy nhất.
- Tính tỉ số tương phản từ hai màu sRGB và hiểu vì sao nền thật, alpha, ảnh, Dark Mode hoặc trạng thái thay đổi có thể làm kết quả khác bản thiết kế.
- Kiểm tra **kích thước vùng tương tác thực**, khoảng cách và tình huống các nút chạm chồng lấn nhau.
- Dùng đồng thời **nhãn, biểu tượng, hình dạng, văn bản, thứ tự và accessibility semantics** để truyền thông tin thay vì chỉ đổi màu.
- Triển khai mẫu Android Views/Compose và UIKit/SwiftUI, cùng quy trình kiểm thử tự động và thủ công.
- Gắn các yêu cầu tiếp cận với vòng đời, layout thích ứng, quyền truy cập, lưu offline và thông báo trạng thái nền trong một sản phẩm thực tế.

## 2. Chuẩn tham chiếu: phân biệt mức yêu cầu và khuyến nghị nền tảng

### 2.1. WCAG 2.2 định nghĩa những yêu cầu nào?

WCAG là bộ tiêu chí tiếp cận nội dung web; khi vận dụng cho ứng dụng native, có thể tham khảo hướng dẫn **WCAG2ICT** và yêu cầu của tổ chức/hợp đồng. **Không mặc định rằng một ứng dụng native chỉ cần đạt vài con số dưới đây là tự động được chứng nhận WCAG AA.** Một đánh giá tiếp cận đầy đủ còn phải xét điều hướng, tên/role, thứ tự focus, khả năng phóng to, nhập liệu, thông báo trạng thái và nhiều tiêu chí khác.

| Tiêu chí tham chiếu | Mức | Kiểm tra gì? | Ngưỡng/điều kiện chính |
|---|---|---|---|
| **WCAG 2.2 — 1.4.3 Contrast (Minimum)** | AA | Chữ và hình ảnh của chữ. | **Ít nhất 4,5:1** cho chữ thông thường; **ít nhất 3:1** cho chữ lớn theo định nghĩa WCAG, trừ các ngoại lệ quy định. |
| **WCAG 2.2 — 1.4.11 Non-text Contrast** | AA | Thông tin thị giác cần thiết để nhận biết UI component/state và các phần của hình đồ họa có ý nghĩa. | **Ít nhất 3:1** so với màu liền kề tương ứng, theo phạm vi và ngoại lệ của tiêu chí. |
| **WCAG 2.2 — 1.4.1 Use of Color** | A | Màu có phải **cách duy nhất** để truyền thông tin, trạng thái, yêu cầu thao tác hay phân biệt phần tử không? | **Không được chỉ dựa vào màu**; không có một tỉ số thay thế cho yêu cầu này. |
| **WCAG 2.2 — 2.5.8 Target Size (Minimum)** | AA | Mục tiêu tương tác bằng con trỏ của nội dung web. | **24 × 24 CSS pixel** hoặc đáp ứng ngoại lệ cụ thể, trong đó có khoảng cách đủ giữa các mục tiêu nhỏ. |
| **WCAG 2.2 — 2.5.5 Target Size (Enhanced)** | AAA | Kích thước mục tiêu lớn hơn ở mức nâng cao. | **44 × 44 CSS pixel** hoặc các ngoại lệ tương ứng. |
| **WCAG 2.2 — 1.4.6 Contrast (Enhanced)** | AAA | Chữ theo yêu cầu tương phản tăng cường. | **7:1** cho chữ thường, **4,5:1** cho chữ lớn theo định nghĩa. |

Nguồn tham chiếu: [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/), [hiểu tiêu chí 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum), [hiểu tiêu chí 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast), [hiểu tiêu chí 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color), [hiểu tiêu chí 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum), [WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/).

**Chữ lớn theo WCAG** thường được hiểu là ít nhất **18 pt thông thường** hoặc **14 pt đậm**, theo định nghĩa và cách tính cỡ chữ của WCAG cho nội dung web. Không tự động lấy một giá trị `sp` của Android hoặc một giá trị point của UIKit rồi khẳng định hoàn toàn tương đương với **CSS pt** trong mọi bối cảnh; hãy đánh giá kích thước hiển thị và quy tắc nền tảng thật.

### 2.2. Kích thước chạm trên nền tảng native

| Tham chiếu | Đơn vị | Giá trị thực hành | Cách diễn giải đúng |
|---|---|---|---|
| **Android / Material accessibility** | `dp` | **48 × 48 dp** cho vùng tương tác là khuyến nghị phổ biến; có thể bố trí khoảng cách khoảng 8 dp hoặc hơn khi thích hợp. | Kiểm tra **hit region thực**, không chỉ icon 24 dp. |
| **Apple HIG trên iOS/iPadOS** | `pt` của UIKit/SwiftUI | **44 × 44 pt là kích thước control mặc định được Apple khuyến nghị**, trong khi hướng dẫn HIG hiện hành còn nêu **28 × 28 pt là kích thước tối thiểu** cho iOS/iPadOS. | Thiết kế phần lớn thao tác thường xuyên hướng đến vùng chạm thoải mái khoảng 44 pt; không diễn giải 44 pt là ngưỡng tối thiểu pháp quy tuyệt đối. |
| **WCAG 2.2 2.5.8 trên web** | **CSS px** | 24 × 24 CSS px hoặc một ngoại lệ được phép. | Không đổi thẳng `px` web sang `dp` hoặc `pt` native rồi tuyên bố tuân thủ WCAG. |
| **WCAG 2.2 2.5.5 nâng cao** | CSS px | 44 × 44 CSS px hoặc ngoại lệ. | Là tiêu chí AAA riêng, không phải “kích thước bắt buộc Android”. |

Tham khảo: [Android — Touch target size](https://support.google.com/accessibility/android/answer/7101858?hl=en), [Android — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility), [Apple Human Interface Guidelines — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility).

**Chú ý về phiên bản tài liệu:** con số trong hướng dẫn thiết kế Apple có thể thay đổi theo platform/phiên bản. Khi chuẩn bị phát hành, kiểm tra lại hướng dẫn của OS mục tiêu và ràng buộc sản phẩm. Một vùng 28 pt dù đạt ngưỡng tối thiểu trong một hướng dẫn **vẫn có thể quá khó chạm** khi đặt sát nút xóa, dùng găng tay, thao tác bằng một tay hoặc người dùng có run tay. Đối với tác vụ phổ biến, ưu tiên mục tiêu lớn hơn và thử bằng người dùng thực.

### 2.3. “Đủ tương phản” chưa có nghĩa “đủ tiếp cận”

Một nút xanh chữ trắng có thể vượt 4,5:1 nhưng vùng chạm chỉ 16 dp. Một biểu tượng đỏ với nền trắng có thể đạt 3:1 nhưng người dùng không biết nó có nghĩa “lỗi” hay “ưu tiên cao”. Một checkbox đủ lớn có thể vẫn không có tên/role cho TalkBack. **Cả ba nhóm yêu cầu cần được kiểm tra độc lập**, sau đó thử chúng cùng nhau trong một luồng người dùng.

## 3. Độ tương phản được tính từ độ chói tương đối

### 3.1. Không lấy hiệu số RGB làm tỉ số tương phản

Chỉ nhìn một màu “đậm” trên bảng thiết kế không đủ để xác nhận contrast. WCAG dùng **relative luminance** của hai màu sRGB sau khi chuyển các kênh màu từ dạng gamma-encoded sang tuyến tính.

Với từng kênh chuẩn hóa `c` trong khoảng 0 đến 1:

\[
c_{\mathrm{linear}} =
\begin{cases}
\frac{c}{12.92}, & c \le 0.04045,\\
\left(\frac{c+0.055}{1.055}\right)^{2.4}, & c > 0.04045.
\end{cases}
\]

Độ chói tương đối:

\[
L=0.2126R_{\mathrm{linear}}+
0.7152G_{\mathrm{linear}}+
0.0722B_{\mathrm{linear}}.
\]

Tỉ số tương phản của hai màu với `Llighter` và `Ldarker`:

\[
C=\frac{L_{\mathrm{lighter}}+0.05}{L_{\mathrm{darker}}+0.05}.
\]

Giá trị nằm trong khoảng **1:1** (không có chênh lệch) đến **21:1** (đen hoàn toàn trên trắng hoàn toàn hoặc ngược lại). Đây là phép đo **các màu cụ thể trong bối cảnh liền kề**, không đánh giá màu một cách độc lập.

### 3.2. Ví dụ tính bằng sRGB

| Màu chữ / nền | Tỉ số gần đúng | Chữ thường AA ≥ 4,5:1 | Biểu tượng trạng thái cần thiết AA ≥ 3:1 |
|---|---:|---|---|
| `#000000` / `#FFFFFF` | **21,00:1** | Đạt | Đạt |
| `#767676` / `#FFFFFF` | **4,542:1** | Đạt sát ngưỡng | Đạt |
| `#777777` / `#FFFFFF` | **4,478:1** | **Không đạt** | Đạt nếu đây là yếu tố phi văn bản thuộc phạm vi tiêu chí |
| `#999999` / `#FFFFFF` | **2,849:1** | **Không đạt** | **Không đạt** nếu thành phần/đường viền thuộc phạm vi 1.4.11 |
| `#00695C` / `#FFFFFF` | **6,614:1** | Đạt | Đạt |
| `#BDBDBD` / `#FFFFFF` | **1,879:1** | **Không đạt** | **Không đạt** nếu là đường viền/trạng thái cần thiết |

Các tỉ số trong bảng được tính từ màu RGB **không có độ trong suốt**, đặt trực tiếp trên nền trắng thuần. Trong UI thật, màu bị pha với nền, alpha, ảnh hoặc hiệu ứng overlay thì **phải đo lại sau khi hiển thị/phối màu**.

**Không làm tròn để “vượt ngưỡng”.** Ví dụ `#777777` có tỉ số khoảng 4,478:1, dù hiển thị làm tròn đến một chữ số có thể thành “4,5”, vẫn **không đạt 4,5:1**. Khi thiết kế token, nên có biên an toàn thay vì chọn một màu ngay sát ngưỡng.

### 3.3. Phân biệt loại nội dung trước khi so tỉ số

Một nhãn `"Lỗi đồng bộ"` cỡ chữ thông thường cần kiểm tra **chữ** theo mức 4,5:1. Nếu biểu tượng cảnh báo **là cách duy nhất để nhận biết lỗi**, các phần đồ họa thiết yếu cần được kiểm tra theo tiêu chí phi văn bản 3:1 và đồng thời cần bổ sung cách truyền trạng thái không chỉ dựa vào màu.

Ngược lại, một đường viền trang trí hoàn toàn không mang thông tin có thể **không thuộc đối tượng bắt buộc** của 1.4.11. Không nên bắt mọi pixel của hiệu ứng bóng trang trí đều đạt 3:1 rồi bỏ qua đường viền focus hoặc nhãn lỗi thực sự quan trọng.

## 4. Kiểm tra tương phản trên nền, ảnh, alpha và chế độ sáng/tối

### 4.1. Phải đo cặp màu đang được người dùng nhìn thấy

Tỉ số contrast của một màu text trên một token nền trong Figma chỉ đúng nếu **nền thật phía sau cũng là token đó**. Các trường hợp sau có thể làm thay đổi tỉ số:

- Text đặt trên **ảnh có vùng sáng tối biến thiên**.
- Nền trong suốt nằm trên card, modal, video, bản đồ hoặc màn hình khác.
- `disabledAlpha`, opacity của icon, hiệu ứng nhấn/hover và màu hỗn hợp.
- Ánh sáng màn hình, chế độ Dark Mode, high contrast/increase contrast, thiết lập màu hệ thống.
- Card có nền trạng thái thay đổi khi chọn, error hoặc `pressed`.
- Gradient có nhiều vị trí khác nhau; vị trí xấu nhất có thể quá ít tương phản.

Ví dụ một icon có màu gốc `#000000` với alpha 40% trên nền trắng sẽ tạo màu xám sáng hơn đáng kể so với đen, nên **không thể dùng tỉ số 21:1 của đen/trắng để kết luận**.

### 4.2. Tính màu sau compositing nếu có alpha

Với màu foreground trong suốt alpha `a` đặt trên background opaque, phối màu **trước bước chuyển sRGB sang linear luminance** theo mô hình compositing đang dùng:

\[
C_{\mathrm{visible}}=aC_{\mathrm{foreground}}+(1-a)C_{\mathrm{background}}.
\]

Đây là công thức minh họa phối màu trực tiếp của từng kênh cho trường hợp đơn giản; với nhiều lớp, color space, blend mode hoặc hệ thống xử lý màu phức tạp, kết quả cần được đo từ UI thực. **Đừng trộn các kênh đã tuyến tính hóa vào công thức đơn giản trên rồi cho rằng nó khớp mọi pipeline render.**

Quy trình đo thực tế:

1. Chọn một **state cụ thể**: default, selected, pressed, focused, error hoặc disabled.
2. Chọn **theme**: sáng, tối và các chế độ tăng tương phản được hỗ trợ.
3. Lấy cặp màu text/icon/border và **nền liền kề thật** ở vị trí tương ứng.
4. Tính tỉ số chưa làm tròn, so với đúng ngưỡng dành cho loại nội dung.
5. Nếu có ảnh/gradient, đo **nhiều vị trí** và trường hợp xấu nhất; cân nhắc đặt lớp nền mờ/overlay đủ tương phản phía sau chữ.
6. Nếu thay đổi token, cập nhật cả disabled/error/focus/selection state và chạy lại test.

### 4.3. Dark Mode không phải chỉ đảo trắng và đen

Một màu brand đạt 4,5:1 trên nền trắng có thể **không đạt** trên nền tối hoặc trên vùng card được nâng (elevated surface). Các màu semantic như `onSurface`, `onPrimary`, `error`, `onError` nên được định nghĩa theo **vai trò** và từng theme thay vì dùng cùng một giá trị hex cho mọi nơi.

Khi dùng màu hệ thống của Android hoặc Apple, thường được hưởng hành vi thích ứng màu nền/tương phản đã thiết kế, nhưng **màu được framework cung cấp không miễn trừ yêu cầu kiểm thử** — đặc biệt khi bạn tự đặt nền, giảm alpha hoặc phối với ảnh.

## 5. Chữ, biểu tượng và đường viền phải được kiểm tra khác nhau

### 5.1. Chữ thường và chữ lớn

- **Chữ thường:** mục tiêu tham chiếu AA 1.4.3 là **≥ 4,5:1**. Bao gồm nhãn nút, placeholder có ý nghĩa, timestamp nhỏ và text mô tả trạng thái.
- **Chữ lớn theo định nghĩa WCAG:** mục tiêu tham chiếu AA là **≥ 3:1**; không tùy tiện coi mọi title hoặc text đậm đều là “chữ lớn”.
- **Logo và một số nội dung mang tính trang trí/không hoạt động:** có ngoại lệ theo tiêu chí, nhưng không nên dùng ngoại lệ của logo để bao biện cho nút đăng nhập hoặc phần hướng dẫn sử dụng.
- **Text trên nút bị disabled:** tiêu chí có ngoại lệ cho UI component không hoạt động; tuy nhiên giao diện vẫn cần truyền đạt lý do vì sao nút không sử dụng được khi điều này quan trọng đối với người dùng.

Không dùng chữ rất nhạt chỉ để giảm độ nổi bật. Phân cấp thị giác có thể tạo bằng **kích thước, độ đậm, khoảng cách, vị trí**, trong khi vẫn giữ tương phản đạt ngưỡng phù hợp.

### 5.2. Đường viền ô nhập và chỉ báo focus

Nếu chỉ đường viền cho biết một ô đang nhập tồn tại, đường viền đó có thể là thông tin thị giác **cần thiết để nhận biết UI component** và cần được kiểm tra theo 1.4.11. Nếu một control được nhận biết bằng nhãn, nền và các tín hiệu khác, phạm vi so sánh có thể khác; đánh giá **cái gì thật sự thiết yếu**.

Focus indicator phải dễ nhận ra khi dùng bàn phím, Switch Control, trackpad hoặc điều hướng tương tự. Tối thiểu cần kiểm tra nó có bị chìm vào nền hoặc bị cắt bởi parent clip không. Các tiêu chí focus riêng của WCAG còn có điều kiện liên quan **độ hiển thị** và **không bị che khuất**; đừng cho rằng kiểm tra 3:1 một đường viền bất kỳ đã bao phủ mọi yêu cầu focus.

### 5.3. Icon và biểu đồ

Một icon chỉ là trang trí có thể không cần truyền meaning độc lập; một icon **là cách duy nhất phân biệt thao tác hoặc trạng thái** cần đủ nhìn thấy, đủ tương phản và có accessible name. Trong biểu đồ, đường biểu diễn và các điểm dữ liệu quan trọng thường cần được kiểm tra như **graphical objects**; không nhất thiết mọi lưới trang trí phải đạt 3:1.

Đặc biệt, **3:1 của hai màu không chứng minh rằng người dùng mù màu phân biệt chúng được bằng hue**. Cùng với contrast, vẫn cần **nhãn, marker, nét liền/nét đứt hoặc họa tiết**. Hai kiểm tra này giải quyết các vấn đề khác nhau.

## 6. Thiết kế token màu theo vai trò để giảm lỗi hệ thống

Một UI dùng mười lăm sắc xám ngẫu nhiên sẽ khó kiểm tra hơn UI dùng bộ token được phân loại. Có thể định nghĩa:

| Nhóm token | Vai trò | Mục tiêu kiểm tra |
|---|---|---|
| `surface` / `surfaceVariant` | Nền màn hình, card, bảng. | Tất cả nội dung đặt trên nền đó ở light/dark theme. |
| `onSurface` / `onSurfaceVariant` | Chữ chính và phụ. | 4,5:1 hoặc ngưỡng chữ lớn phù hợp; tránh token text phụ quá nhạt. |
| `primary` / `onPrimary` | Nút hành động chính và chữ/icon trên nút. | Nội dung trên màu brand, kể cả pressed/selected nếu khác. |
| `error` / `onError` | Trạng thái lỗi, banner, nhãn và icon. | Contrast và **lời giải thích bằng chữ**, không chỉ đổi đỏ. |
| `outline` / `focusRing` | Ranh giới trường nhập, focus và controls. | Tương phản đối với nền liền kề khi thuộc phạm vi phi văn bản. |
| `success` / `warning` | Biểu diễn trạng thái nhiệm vụ. | Kiểm tra icon/text/shape, không dùng hue làm mã hóa duy nhất. |
| `disabledContent` | Thành phần vô hiệu. | Kiểm tra cách giải thích disabled, không nhầm ngoại lệ với UX tốt. |

Mỗi token cần được kiểm tra **theo cặp dùng thực tế**, không chỉ đo `primary` so với trắng nếu nó còn được vẽ trên `surfaceVariant` hoặc màu trạng thái khác.

### 6.1. Ma trận trạng thái

Với một nút “Thử đồng bộ lại”, hãy kiểm tra:

| State | Nội dung nhìn thấy | Nội dung cần truyền đạt |
|---|---|---|
| Mặc định | Nhãn “Thử lại”, icon mũi tên, nền/border có thể phân biệt. | Đây là hành động kích hoạt được. |
| Focused | Chỉ báo focus rõ, không che nhãn. | Điều khiển đang nhận focus. |
| Pressed | Phản hồi chạm có thể nhìn thấy, không phá contrast quá mức. | Hành động đã được tương tác. |
| Loading | Spinner và nhãn “Đang đồng bộ”. | Đang xử lý, không gây nhầm là xong. |
| Success | Icon dấu kiểm **và chữ** “Đã đồng bộ”. | Hoàn thành một phiên bản dữ liệu cụ thể. |
| Error | Icon cảnh báo **và chữ** “Lỗi đồng bộ”. | Lỗi có thể xem chi tiết/thử lại. |
| Disabled | Cơ chế thông báo lý do nếu cần. | Hành động hiện không khả dụng. |

Nếu app offline-first, UI **không nên chuyển sang “Đã đồng bộ” chỉ vì Room đã lưu xong**. Nội dung, sắc thái và accessibility label đều phải phản ánh đúng **local commit** so với **server acknowledgement**.

## 7. Viết phép đo contrast có thể kiểm thử

Công cụ đo màu trong Figma, Xcode hay Android Studio rất hữu ích, nhưng một **hàm đơn vị thuần** có thể dùng để kiểm tra palette/token trong CI hoặc unit test. Dưới đây là phép tính tương phản WCAG với hai màu opaque sRGB 8-bit theo công thức ở mục 3.

### 7.1. Kotlin: từ RGB sang tỉ số

~~~kotlin
import android.graphics.Color
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow

object ContrastCalculator {
    private fun linearChannel(value: Int): Double {
        require(value in 0..255)
        val s = value / 255.0
        return if (s <= 0.04045) {
            s / 12.92
        } else {
            ((s + 0.055) / 1.055).pow(2.4)
        }
    }

    fun luminance(color: Int): Double {
        require(Color.alpha(color) == 255) {
            "Hãy compositing alpha lên nền trước khi tính"
        }
        val r = linearChannel(Color.red(color))
        val g = linearChannel(Color.green(color))
        val b = linearChannel(Color.blue(color))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }

    fun ratio(a: Int, b: Int): Double {
        val l1 = luminance(a)
        val l2 = luminance(b)
        return (max(l1, l2) + 0.05) /
            (min(l1, l2) + 0.05)
    }
}
~~~

Điểm quan trọng của code:

1. Các kênh màu được chuẩn hóa rồi **linear hóa** trước khi gộp luminance.
2. Tỉ số luôn lấy luminance lớn chia luminance nhỏ nên không phụ thuộc thứ tự màu.
3. Hàm **từ chối alpha khác 255** thay vì âm thầm tính sai màu chưa compositing.
4. Hàm trả về `Double` **chưa làm tròn** để so ngưỡng chính xác.

Ví dụ unit test:

~~~kotlin
import android.graphics.Color
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ContrastCalculatorTest {
    @Test
    fun blackAndWhiteHaveMaximumContrast() {
        val value = ContrastCalculator.ratio(
            Color.BLACK, Color.WHITE
        )
        assertEquals(21.0, value, 0.0001)
    }

    @Test
    fun gray777777DoesNotPassNormalTextAA() {
        val ratio = ContrastCalculator.ratio(
            Color.rgb(119, 119, 119),
            Color.WHITE
        )
        assertTrue(ratio < 4.5)
    }

    @Test
    fun gray767676PassesNormalTextAA() {
        val ratio = ContrastCalculator.ratio(
            Color.rgb(118, 118, 118),
            Color.WHITE
        )
        assertTrue(ratio >= 4.5)
    }
}
~~~

Vì `android.graphics.Color` là API Android, nếu chạy **local JVM unit test** không có Android runtime/đối tượng mô phỏng thích hợp, hàm gọi API này có thể cần Robolectric hoặc instrumented test. Để test số học trực tiếp trên JVM thuần, tách kênh RGB ra các tham số `r, g, b` Kotlin tiêu chuẩn thay vì phụ thuộc `android.graphics.Color`. Đây là phân biệt **môi trường test**, không phải vấn đề của công thức.

### 7.2. Khi dùng UI token trong code thật

Đừng test một màu xuất hiện không thực tế. Hãy tổ chức cặp test theo thiết kế:

~~~text
onSurface / surface (light)
onSurface / surface (dark)
onPrimary / primary (light + dark)
errorText / errorContainer
outline / surfaceVariant
focusIndicator / các nền lân cận
textOnSelectedRow / selectedRowBackground
~~~

Với màu dynamic và màu hệ thống chỉ quyết định lúc runtime, có thể dùng screenshot/instrumented test ở nhiều cấu hình. **Unit test palette không chứng minh được render cuối cùng** nếu UI tự pha alpha, có ảnh làm nền hoặc trạng thái thay đổi nội dung.

### 7.3. Phương pháp đo có thể lặp lại

Trong một báo cáo QA, đừng chỉ ghi “màu OK”. Nên có:

~~~text
screen: NoteList
component: pending-sync-caption
state: default
theme: light
foreground: #767676
background: #FFFFFF
contrast: 4.5422:1
criterion: WCAG 2.2 1.4.3 AA, normal text
result: PASS
evidence: screenshot + design token version
~~~

Với cặp `#777777`/`#FFFFFF`, ghi kết quả **FAIL** 4,4781:1, dù mắt thường khó phân biệt với `#767676`. Tạo **biên an toàn** tránh lệ thuộc một điểm sát ngưỡng, nhất là khi màu nền không đồng nhất.

## 8. Vùng chạm: phải đo vùng nhận thao tác, không đo hình vẽ

Một icon mũi tên kích thước 20 dp có thể nằm trong **nút chạm 48 × 48 dp**; ngược lại, icon vẽ to 48 dp chưa chắc toàn bộ vùng đó nhận touch nếu event handler chỉ gắn vào một phần View. Điểm cần kiểm tra là **hit target của action** trong hệ thống layout và input, không chỉ kích thước bitmap/SVG.

### 8.1. Bốn vùng cần phân biệt

| Vùng | Ví dụ | Vì sao khác nhau? |
|---|---|---|
| **Visual glyph** | Dấu `×` 16 dp. | Chỉ là hình vẽ. |
| **Layout bounds** | Một box 48 × 48 dp. | Kích thước View/Composable được phân bổ. |
| **Interactive hit region** | Box nhận click/touch sau modifiers, listener, hit-test và clipping. | **Đây là mục tiêu đánh giá chính**; có thể không trùng visual/layout. |
| **Khoảng cách với target khác** | Khoảng trống giữa hai nút Xóa và Sửa. | Giúp hạn chế chạm nhầm, đặc biệt khi hit region được mở rộng. |

Ví dụ một hàng ghi chú có hai icon `Xóa` và `Mở` kề nhau. Nếu icon chỉ 18 dp và vùng chạm cũng 18 dp, người dùng có run tay hoặc đầu ngón tay lớn sẽ khó chọn đúng. Nếu cả hai vùng được mở rộng đến 48 dp nhưng **đè lên nhau**, kết quả hit-test có thể bất định theo thứ tự view và lớp chồng. Cần thiết kế **vị trí và khoảng cách**, không chỉ tăng padding một cách mù quáng.

### 8.2. Các trường hợp thường bị bỏ sót

- Nút `×` đóng dialog hoặc chip lọc.
- Biểu tượng xem mật khẩu trong ô nhập.
- Checkbox/radio nhỏ nhưng nhãn bên cạnh không chạm được.
- Nút mở menu ba chấm ở cuối RecyclerView cell.
- Nút lịch/giờ, nút thử lại đồng bộ hoặc ảnh đính kèm.
- Link trong đoạn văn bản và footer; với web áp dụng ngoại lệ `inline` theo đúng 2.5.8, nhưng native vẫn nên hỗ trợ thao tác dễ dàng.
- Điểm nhỏ trên bản đồ, biểu đồ hoặc timeline; có thể cần danh sách/tác vụ thay thế.
- Chỉ báo hiện ra khi hover nhưng người dùng chỉ có touch.

### 8.3. Về ngoại lệ của WCAG 2.5.8

Ở mức AA dành cho **web**, tiêu chí 2.5.8 có những ngoại lệ cụ thể, như:

- **Spacing:** với target nhỏ hơn 24 × 24 CSS px, khi đặt một vòng tròn tưởng tượng đường kính 24 CSS px tại tâm bounding box của từng target, các vòng tròn không được cắt target khác hoặc cắt vòng tròn của target nhỏ khác theo quy tắc của tiêu chí.
- **Equivalent:** có một điều khiển khác trong cùng trang đạt tiêu chí và làm được chức năng tương đương.
- **Inline:** target nằm trong câu hoặc chiều của nó bị ràng buộc bởi line-height của text không phải target.
- **User agent control:** kích thước do user agent xác định và tác giả không sửa.
- **Essential:** trình bày/kích thước cụ thể là thiết yếu hoặc có yêu cầu pháp lý theo tiêu chí.

**Không diễn giải “có khoảng cách 8 px là luôn PASS”**. Cần tính đúng vòng tròn 24 CSS px và các target liền kề; cũng không được lấy ngoại lệ của web làm lý do giữ mọi nút native ở 18 dp. Đối với ứng dụng mobile thông thường, thiết kế target lớn và kiểm tra bằng ngón tay là hướng đáng tin hơn việc cố tìm ngoại lệ cho từng nút nhỏ.

## 9. Android Views: mở rộng vùng chạm đúng cách

### 9.1. XML đơn giản với vùng tương tác lớn

Ví dụ nút chỉ có biểu tượng thử lại:

~~~xml
<ImageButton
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/retrySyncButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:padding="12dp"
    android:background="?attr/selectableItemBackgroundBorderless"
    android:src="@drawable/ic_refresh"
    android:contentDescription="@string/retry_sync"
    android:scaleType="centerInside" />
~~~

`48dp` là kích thước **View nhận click** khi không bị parent/overlay cắt hoặc sự kiện bị chuyển nơi khác; `padding="12dp"` khiến icon có thể nhỏ hơn mà target vẫn đủ lớn. `contentDescription` truyền **ý nghĩa hành động**, ví dụ “Thử đồng bộ lại”, thay vì nói “biểu tượng mũi tên vòng”.

Đây là một mẫu XML trong màn hình Android Views, không phải file layout hoàn chỉnh. Cần bảo đảm tài nguyên `ic_refresh`, `retry_sync` tồn tại, kiểm tra theme attribute và test hit region thực tế, kể cả khi nút ở mép màn hình.

### 9.2. TouchDelegate cho một icon phải giữ kích thước visual nhỏ

Khi UI buộc giữ visual view nhỏ, Android có thể cho parent **chuyển một vùng touch lớn hơn** đến child qua `TouchDelegate`:

~~~kotlin
fun View.expandTouchArea(extraDp: Int) {
    val target = this
    val parentView = parent as? View ?: return
    parentView.post {
        val rect = Rect()
        target.getHitRect(rect)
        val extraPx = (
            extraDp * resources.displayMetrics.density
        ).toInt()
        rect.inset(-extraPx, -extraPx)
        parentView.touchDelegate = TouchDelegate(rect, target)
    }
}
~~~

Ví dụ này giả định mở rộng vùng tương tác đối với **một child trong parent**, chưa xử lý nhiều TouchDelegate trong cùng parent. Nếu parent đã dùng delegate cho mục tiêu khác, lời gán `touchDelegate` có thể ghi đè cấu hình trước. Khi hai vùng mở rộng chồng nhau, cần thiết kế một compound delegate hoặc **thay layout** để tránh tranh chấp. Hơn nữa, vùng delegate cần nằm trong không gian parent nhận sự kiện; đặt nút sát mép parent có thể làm phần mở rộng ra ngoài không có tác dụng.

Ưu tiên đầu tiên vẫn là **làm View tương tác đủ lớn**, dùng `TouchDelegate` khi có lý do giao diện rõ ràng và kiểm thử TalkBack/touch thực tế.

### 9.3. Không làm nhãn không thể chạm

Với một `CheckBox` có nhãn, kiểm tra người dùng có thể chạm vào chữ/row để đổi trạng thái, không chỉ trúng ô vuông nhỏ. Nếu gắn cả child và parent cùng clickable, cần thiết kế tránh **double toggling** hoặc ngữ nghĩa trùng trong TalkBack.

Một radio group hoặc form nhiều lựa chọn nên sử dụng controls native phù hợp và có target/label đủ lớn, thay vì tự vẽ một hình tròn bằng Canvas rồi tự bắt tọa độ touch.

## 10. Jetpack Compose: target, semantics và phản hồi trạng thái

### 10.1. Dùng Material IconButton khi phù hợp

~~~kotlin
@Composable
fun RetrySyncIconButton(
    onRetry: () -> Unit,
    enabled: Boolean,
    modifier: Modifier = Modifier
) {
    IconButton(
        onClick = onRetry,
        enabled = enabled,
        modifier = modifier.sizeIn(
            minWidth = 48.dp,
            minHeight = 48.dp
        )
    ) {
        Icon(
            imageVector = Icons.Default.Refresh,
            contentDescription = "Thử đồng bộ lại"
        )
    }
}
~~~

Các API icon tùy **gói material-icons và phiên bản** dự án; nếu dự án không có `Icons.Default.Refresh`, dùng vector resource hoặc icon tương đương và import phù hợp. Mục tiêu của ví dụ là cấu trúc `IconButton`/`sizeIn`; code cần đặt trong dự án đã có Compose Material/Material3 và thư viện icon.

Nhiều Material component đã cung cấp vùng tương tác tối thiểu và semantics, nhưng **không nên giả định mọi Composable tự vẽ hoặc mọi chuỗi Modifier đều đảm bảo 48 dp**. Kiểm tra effective touch target trong UI thật. `contentDescription` nên nói hành động cụ thể, không chỉ tên hình ảnh.

### 10.2. Tạo state không chỉ dựa vào màu

~~~kotlin
enum class SyncStatus {
    LOCAL_ONLY, SYNCING, SYNCED, FAILED
}

@Composable
fun SyncStatusChip(
    status: SyncStatus,
    modifier: Modifier = Modifier
) {
    val (label, icon) = when (status) {
        SyncStatus.LOCAL_ONLY -> "Chờ đồng bộ" to Icons.Default.Schedule
        SyncStatus.SYNCING -> "Đang đồng bộ" to Icons.Default.Sync
        SyncStatus.SYNCED -> "Đã đồng bộ" to Icons.Default.CheckCircle
        SyncStatus.FAILED -> "Lỗi đồng bộ" to Icons.Default.ErrorOutline
    }

    Row(
        modifier = modifier.semantics(mergeDescendants = true) {
            stateDescription = label
        },
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null
        )
        Spacer(Modifier.width(6.dp))
        Text(label)
    }
}
~~~

Ở ví dụ này:

- **Văn bản** truyền trạng thái bằng lời.
- **Icon có hình dạng khác nhau** cung cấp tín hiệu thị giác bổ sung.
- Màu sắc có thể tô theo theme phù hợp, nhưng **không là tín hiệu duy nhất**.
- `contentDescription = null` cho icon trang trí là có chủ đích vì **Text đã diễn đạt trạng thái**, tránh TalkBack đọc trùng “dấu kiểm, đã đồng bộ”.
- `stateDescription` có thể giúp người dùng trình đọc màn hình hiểu trạng thái; kiểm tra thông báo thực tế của TalkBack để không đọc lặp khi `Text` và state description cùng xuất hiện.

Nếu chip là **hành động bấm được**, phải thêm hành vi `clickable`/`Button` với role và kích thước target hợp lý. Mẫu ở trên là **nhãn chỉ đọc**, không phải nút.

### 10.3. Mở vùng chạm của custom Composable

~~~kotlin
@Composable
fun NoteAction(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Box(
        modifier = modifier
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
            .clickable(
                role = Role.Button,
                onClick = onClick
            ),
        contentAlignment = Alignment.Center
    ) {
        Text(label)
    }
}
~~~

Thứ tự Modifier có ý nghĩa. Ở đây `sizeIn` nằm **trước `clickable`**, để vùng click theo kích thước đã được xác định. Với custom layout có modifier thay đổi kích thước, clipping, pointer input hoặc container lồng nhau, phải kiểm tra vùng hit-test và semantics cuối cùng. Không tin rằng một `padding` bên ngoài thành phần clickable luôn giúp mở rộng target: nó có thể chỉ tạo khoảng trống không nhận touch, tùy thứ tự.

### 10.4. Tránh semantics bị nhân đôi

Một hàng RecyclerView hoặc Compose list có thể có:

- Hàng bấm được để mở ghi chú.
- Một nút thử lại riêng.
- Icon trạng thái chỉ đọc.

Nếu áp `clickable` lên toàn hàng rồi đồng thời gắn `clickable` lên từng Text và Icon, TalkBack có thể liệt kê nhiều action không cần thiết hoặc làm thứ tự focus khó hiểu. Nên thiết kế **một nhóm có tên rõ** cho hàng và các hành động con độc lập, với accessibility action và target tương ứng.

## 11. SwiftUI: nhãn, hit region và Dynamic Type

### 11.1. Một nút có nhãn thật và vùng tương tác rõ

~~~swift
import SwiftUI

struct RetrySyncButton: View {
    let onRetry: () -> Void

    var body: some View {
        Button(action: onRetry) {
            Label("Thử lại", systemImage: "arrow.clockwise")
                .frame(minWidth: 44, minHeight: 44)
                .contentShape(Rectangle())
        }
        .accessibilityLabel("Thử đồng bộ lại")
        .accessibilityHint("Gửi lại các thay đổi chưa đồng bộ")
    }
}
~~~

Ở đây kích thước 44 × 44 **point của hệ tọa độ SwiftUI** là mục tiêu thực hành thoải mái cho hành động phổ biến trên iOS/iPadOS. `Label` đã cung cấp text và hình, trong khi `accessibilityLabel` diễn giải hành động cụ thể cho VoiceOver. `contentShape(Rectangle())` giúp xác định vùng tương tác cho label; **vẫn cần kiểm tra frame thực và hit-testing**, đặc biệt khi parent phủ overlay hoặc cắt vùng chạm.

### 11.2. Chữ thích ứng thay vì cỡ cố định

~~~swift
struct NoteRowView: View {
    let title: String
    let statusText: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.headline)
                .fixedSize(horizontal: false, vertical: true)

            Text(statusText)
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .padding(.vertical, 8)
    }
}
~~~

`.headline` và `.subheadline` dùng kiểu chữ hệ thống phù hợp Dynamic Type; `.secondary` tạo phân cấp thị giác, nhưng **không bảo đảm tự động đạt contrast với nền tự thiết kế**. Phải đo cặp màu thực và thử ở tăng cỡ chữ/Increase Contrast. Cần đảm bảo row có thể tăng chiều cao; không cố khóa chiều cao 44 pt cho một hàng nhiều dòng chỉ vì kích thước tap target mặc định.

### 11.3. VoiceOver, Differentiate Without Color và Increase Contrast

iOS/iPadOS cung cấp các tùy chọn hỗ trợ người dùng như **Differentiate Without Color** và **Increase Contrast**. SwiftUI có environment values liên quan, ví dụ `accessibilityDifferentiateWithoutColor` và `colorSchemeContrast` ở các phiên bản hỗ trợ.

~~~swift
struct SyncIndicator: View {
    let isSynced: Bool

    @Environment(\.accessibilityDifferentiateWithoutColor)
    private var differentiateWithoutColor

    var body: some View {
        Label(
            isSynced ? "Đã đồng bộ" : "Chờ đồng bộ",
            systemImage: isSynced ? "checkmark.circle" : "clock"
        )
        .fontWeight(differentiateWithoutColor ? .semibold : .regular)
    }
}
~~~

Điểm quan trọng là **Label và SF Symbol đã mang thông tin từ trước khi tùy chọn hệ thống bật**. Không thiết kế sai bằng màu rồi **chỉ sửa khi Differentiate Without Color được bật**. Ví dụ chỉ tăng trọng lượng chữ khi cần; app thực tế có thể tăng độ rõ của pattern/outline/tách các vùng biểu đồ, nhưng phải đảm bảo contrast trong mọi trạng thái.

## 12. UIKit: UIButton phải có frame tương tác thực

Trong UIKit, kích thước hình SF Symbol **không xác định đầy đủ vùng hit test** của `UIButton`. Dùng Auto Layout hoặc cấu hình phù hợp để đảm bảo kích thước control.

~~~swift
import UIKit

final class SyncToolbar: UIView {
    let retryButton = UIButton(type: .system)

    override init(frame: CGRect) {
        super.init(frame: frame)

        var config = UIButton.Configuration.plain()
        config.image = UIImage(systemName: "arrow.clockwise")
        config.title = "Thử lại"
        retryButton.configuration = config
        retryButton.accessibilityLabel = "Thử đồng bộ lại"
        retryButton.accessibilityHint =
            "Thử gửi các thay đổi đang chờ"

        retryButton.translatesAutoresizingMaskIntoConstraints = false
        addSubview(retryButton)

        NSLayoutConstraint.activate([
            retryButton.leadingAnchor.constraint(
                equalTo: leadingAnchor
            ),
            retryButton.topAnchor.constraint(equalTo: topAnchor),
            retryButton.widthAnchor.constraint(
                greaterThanOrEqualToConstant: 44
            ),
            retryButton.heightAnchor.constraint(
                greaterThanOrEqualToConstant: 44
            )
        ])
    }

    required init?(coder: NSCoder) {
        fatalError("Sử dụng init(frame:) trong ví dụ")
    }
}
~~~

Đây là **mẫu thiết lập control**, chưa ràng buộc `retryButton.addTarget` với use case và chưa xác định constraints chiều rộng/chiều cao tổng của toolbar; trong dự án thực, phải hoàn thiện Auto Layout và tránh layout ambiguous. Lệnh `widthAnchor/heightAnchor ≥ 44` xác định **kích thước View**, nhưng target thực còn phụ thuộc clipping, hierarchy, overlay và hit-test.

Với UIKit, sử dụng `UIAccessibility` để đặt label, value, traits hoặc thông báo phù hợp khi semantic không được framework tự suy ra. Không gán cùng một `accessibilityLabel` “nút” cho mọi action; nhãn phải giải thích **chức năng**, ví dụ “Xóa ghi chú”, “Thử lại” hoặc “Mở chi tiết”.

## 13. Thông tin không chỉ dựa vào màu: áp dụng cho từng loại nội dung

**WCAG 1.4.1 Use of Color** không nói rằng ứng dụng “không được sử dụng màu”. Màu vẫn rất hữu ích để gợi sự chú ý, phân nhóm và tăng tốc độ nhận biết. Vấn đề là **màu không được là dấu hiệu duy nhất** mà người dùng cần có để xác định một trạng thái, ý nghĩa hoặc thao tác.

### 13.1. Danh sách ghi chú: thêm từ và hình dạng

| Trạng thái | Chỉ dùng màu — không đạt mục tiêu | Cách biểu diễn mạnh hơn |
|---|---|---|
| Đã đồng bộ | Chấm xanh bên cạnh ghi chú. | **Dấu kiểm + “Đã đồng bộ”**; icon và text đủ contrast. |
| Chờ đồng bộ | Chấm vàng. | **Biểu tượng đồng hồ + “Chờ đồng bộ”**. |
| Đang đồng bộ | Chấm xanh quay. | **Progress + “Đang đồng bộ”**, có ý nghĩa state cho assistive tech. |
| Lỗi đồng bộ | Chấm đỏ. | **Biểu tượng cảnh báo + “Lỗi đồng bộ” + nút “Thử lại”**. |
| Chỉ lưu cục bộ | Nền xám trên item. | **“Đã lưu trên thiết bị, chưa gửi lên máy chủ”**. |
| Ghi chú được chọn | Row có nền xanh nhạt. | **Selection indication** bằng checkmark/đường viền/focus và accessibility selected state. |

Một icon cảnh báo chỉ có hình tam giác vẫn có thể không đủ rõ ý nghĩa với mọi người. **Văn bản cụ thể**, đặc biệt khi lỗi cần hành động, giúp tránh phải đoán. Nhãn cũng nên nhất quán giữa các màn hình, ví dụ không gọi một trạng thái là “Chờ” ở danh sách nhưng “Hoàn tất” ở chi tiết.

### 13.2. Form: bắt buộc, lỗi và gợi ý

Một form đăng nhập hoặc tạo ghi chú có thể có ba loại thông tin:

1. **Trường bắt buộc:** không chỉ tô dấu sao đỏ; cung cấp chữ “Bắt buộc” hoặc giải thích chung có thể nhận biết và accessible semantics.
2. **Trường có lỗi:** không chỉ đổi border sang đỏ; thêm **mô tả lỗi cạnh trường**, ví dụ “Tiêu đề không được để trống”.
3. **Trường hợp lệ:** không chỉ đổi border sang xanh; khi cần xác nhận, thêm dấu kiểm hoặc thông điệp, nhưng tránh quá nhiều thông báo gây nhiễu.

Ví dụ giao diện:

~~~text
Tiêu đề ghi chú (bắt buộc)
[                                ]
⚠ Vui lòng nhập tiêu đề trước khi lưu.

[ Lưu ghi chú ]
~~~

Lỗi cần chỉ rõ **vấn đề và cách sửa**. “Đầu vào sai” không giúp bằng “Tiêu đề phải có ít nhất 1 ký tự không phải khoảng trắng”. Chỉ báo lỗi không được biến mất sau vài giây nếu người dùng chưa kịp đọc hoặc giải quyết; cần cân nhắc thông báo cho TalkBack/VoiceOver mà không làm focus nhảy tùy tiện.

### 13.3. Trạng thái nút và liên kết

- **Enabled/disabled:** không chỉ đổi màu nút, nếu hành động tạm khóa do lý do nghiệp vụ (ví dụ “Không có mạng”), nên hiển thị thông tin giải thích hoặc có lựa chọn thay thế.
- **Selected/unselected:** dùng selected state của control và icon/checkmark, không chỉ có một màu nền.
- **Visited/current link/tab:** sử dụng chữ, gạch chân, indicator hoặc role hiện hành; không chỉ phân biệt bằng màu xanh/đen.
- **Focus:** dùng outline, highlight hoặc dấu chỉ rõ và semantics; không thay focus indicator bằng việc đổi hue rất nhẹ.
- **Lỗi hành động:** snackbar hoặc banner cần văn bản và hướng xử lý; không chỉ rung nhẹ màn hình hoặc biến nút thành đỏ.

Các trạng thái **có thể nhìn thấy** và **accessible state** là hai phần cần cùng chính xác. Một control được tô nền như đã chọn nhưng `isSelected`/`accessibilityValue` vẫn báo không chọn sẽ tạo trải nghiệm mâu thuẫn.

### 13.4. Màu và ngôn ngữ

Tên màu không phải từ vựng trạng thái tốt trong mọi ngữ cảnh. Ví dụ thông báo “Đã chuyển từ vàng sang xanh” buộc người dùng tự nhớ bảng quy chiếu màu; nói “Đã đồng bộ lên máy chủ” rõ hơn. Trong sản phẩm đa ngôn ngữ, dùng **resource string** có ngữ cảnh và hỗ trợ dịch, không hardcode trạng thái vào logic màu.

## 14. Thông báo động phải có nội dung và tần suất phù hợp

### 14.1. Thay màu trên màn hình không tự truyền đạt cập nhật

Khi một worker đồng bộ thành công, ứng dụng có thể đổi badge đỏ thành xanh. Nhưng người dùng sử dụng TalkBack/VoiceOver **không nhất thiết được thông báo rằng nội dung chỉ thay màu**. Cần bảo đảm trạng thái mới có nhãn và xác định khi nào một **thông báo trạng thái** là cần thiết.

Không phải mọi thay đổi cần đọc to. Nếu hàng trăm ghi chú đồng bộ lần lượt và app thông báo mỗi hàng, người dùng có thể không thực hiện được thao tác khác. Quy tắc hợp lý:

- **Đang xử lý:** có trạng thái rõ trong UI; hạn chế thông báo lặp từng phần trăm.
- **Hoàn tất tác vụ người dùng vừa yêu cầu:** thông báo ngắn, không cắt ngang quá mức, khi màn hình còn liên quan.
- **Lỗi cần chú ý:** giải thích nguyên nhân và hành động; đưa focus/thông báo thích hợp theo nền tảng, tránh che mất nội dung.
- **Đồng bộ nền không gắn màn hình hiện hành:** cập nhật repository; thông báo cho người dùng khi có nhu cầu thực, không bắn cảnh báo theo mọi sự kiện worker.

### 14.2. Android Compose: state và live region

Với nội dung trạng thái quan trọng mà ứng dụng muốn trình đọc màn hình nhận biết khi thay đổi, Compose cung cấp semantics như `liveRegion`, `stateDescription` và các role tương ứng. Ví dụ:

~~~kotlin
@Composable
fun SaveFeedback(message: String) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
~~~

`Polite` giúp thông báo được cung cấp theo cơ chế live region thay vì yêu cầu cắt ngang bằng mọi giá; kết quả thực tế phụ thuộc TalkBack, vòng đời UI và ngữ nghĩa element. **Không gắn live region lên cả danh sách cập nhật liên tục**, vì có thể gây hàng loạt thông báo không cần thiết.

Đối với error của TextField, có thể dùng semantics `error("...")` trên thành phần phù hợp và **vẫn hiển thị text giải thích**. Đừng chỉ đặt content description “lỗi” cho cả ô nhập rồi bỏ thông tin cụ thể.

### 14.3. UIKit/SwiftUI và VoiceOver

UIKit có `UIAccessibility.post(notification:argument:)` cho các tình huống cần công bố thông báo hoặc điều phối focus theo loại notification thích hợp. SwiftUI có các API accessibility để biểu diễn trạng thái, giá trị và thông báo phù hợp với phiên bản SDK.

**Không bắn thông báo mỗi lần render hoặc mỗi lần cell reuse.** Hành động này có thể làm VoiceOver đọc dồn và khiến ứng dụng không thể dùng. Chỉ thông báo khi có **sự kiện có ý nghĩa đối với người dùng**, ưu tiên giữ thông tin trong semantic tree để người dùng tự tìm lại khi cần.

### 14.4. Mỗi thông báo phải phản ánh sự thật nghiệp vụ

Với app offline-first:

~~~text
SavingLocal → "Đang lưu trên thiết bị"
LocalSavedPending → "Đã lưu trên thiết bị, chờ đồng bộ"
Syncing → "Đang đồng bộ"
SyncedRevision(8) → "Đã đồng bộ phiên bản hiện tại"
SyncError → "Chưa đồng bộ được. Thử lại khi có mạng"
~~~

Nếu worker báo server đã chấp nhận revision 7 nhưng user đã sửa tiếp và local đang ở revision 8, UI **không được đổi sang “Đã đồng bộ” toàn bộ ghi chú**. Không có cơ chế accessibility nào sửa được một thông báo nghiệp vụ sai; repository cần versioning/idempotency đúng.

## 15. Biểu đồ, bản đồ và thông tin mang mã màu

Không thể chỉ kiểm tra nút và TextField rồi kết luận ứng dụng tiếp cận được. Dashboard, đồ thị, bản đồ tình trạng mạng hoặc biểu đồ tiến độ cũng có rủi ro **chỉ dùng hue để phân loại**.

### 15.1. Biểu đồ có hai đường màu đỏ và xanh

Không nên:

~~~text
Đường đỏ  —  Doanh thu
Đường xanh — Chi phí
Chỉ có chú giải bằng ô màu, không có tên gần đường.
~~~

Hướng tốt hơn:

- Đường A **liền nét**, đường B **nét đứt**.
- Mỗi đường có **nhãn văn bản** và marker hình dạng khác nhau.
- Tooltip hoặc phần chi tiết hiển thị **tên chuỗi, giá trị, đơn vị, thời điểm**.
- Có **bảng dữ liệu/tóm tắt** tương đương nếu thao tác đọc đồ thị không phù hợp với trình đọc màn hình.
- Đường nét/marker quan trọng đủ contrast so với nền và các vùng kề theo phạm vi 1.4.11.

Việc dùng hai đường có độ tương phản 5:1 với nền vẫn **không bảo đảm phân biệt hai chuỗi với nhau** nếu hình dáng y hệt và chỉ khác hue. Cần tín hiệu phi màu **trong mối quan hệ giữa các chuỗi**, không chỉ tương phản với nền.

### 15.2. Heatmap và sơ đồ trạng thái

Trong heatmap “số lỗi theo ngày”, màu từ xanh nhạt đến đỏ đậm mang thứ hạng. Hãy cung cấp:

1. Một **thang giá trị có nhãn bằng chữ/số**.
2. Cách đọc từng ô qua accessible label, ví dụ “Thứ Ba, 7 lỗi”.
3. Khi cần, pattern, nhãn mức độ hoặc số ngay trong ô.
4. Phần tóm tắt “Ngày nhiều lỗi nhất”, “Tổng lỗi”, “Xu hướng”.
5. Kịch bản thay thế khi không thể tương tác với vùng đồ họa nhỏ.

Đối với bản đồ, vị trí pin có thể là phần thông tin thiết yếu; ngoại lệ kích thước vùng chạm web có trường hợp đặc biệt, nhưng app vẫn nên có **danh sách địa điểm kết quả** với nút chạm đủ lớn để không bắt người dùng nhấn đúng pin bé xíu.

### 15.3. Tác động của giả lập mù màu và màn hình xám

Thử chuyển UI sang grayscale và mô phỏng các dạng color vision deficiency có thể phát hiện lỗi rõ ràng như chấm trạng thái mất khả năng phân biệt. Tuy nhiên, **grayscale PASS không chứng minh mọi dạng mù màu đều PASS**. Đây là công cụ bổ sung; phải xem bằng chứng về text/shape/semantic và kiểm thử với người dùng hoặc công nghệ hỗ trợ khi khả thi.

### 15.4. Đồ thị phải có dữ liệu tiếp cận được

Một Canvas hoặc custom chart view có thể đẹp nhưng không tự phơi bày cấu trúc dữ liệu ra VoiceOver/TalkBack. Nếu hệ thống không thể diễn tả từng điểm, cần cung cấp **accessible elements** hoặc bảng/danh sách khác để người dùng thực hiện cùng mục tiêu. Không chỉ gắn `contentDescription = "biểu đồ"` rồi coi là đủ; phải truyền **kết quả có ý nghĩa**.

## 16. Layout thích ứng có thể tạo lỗi tương phản và vùng chạm mới

### 16.1. Khi đổi kích thước, không được mất điều khiển

Một màn hình iPad rộng hiển thị ba cột: danh sách, chi tiết, trạng thái. Khi người dùng thu hẹp cửa sổ, layout có thể chuyển thành một cột. Các vấn đề thường phát sinh:

- Nút xóa/đính kèm bị ép nhỏ dưới kích thước target thiết kế.
- Text “Lỗi đồng bộ” bị cắt, chỉ còn chấm đỏ.
- Overlay mờ phía trên danh sách làm giảm contrast của text bên dưới hoặc một phần nút vẫn nhận touch.
- Focus indicator bị clipping khi sidebar bị ẩn.
- Dynamic Type lớn làm nút tràn khỏi card và bị đặt sát nút khác.
- Tăng font scale Android tạo hai hàng chồng nhau hoặc bấm vào nhãn của hàng khác.

**Không chỉ thử trên ảnh chụp iPhone cố định hoặc iPad fullscreen.** Với app native hiện đại, kích thước container đang có mới là biến thiết kế thực.

### 16.2. Android: dp, sp và font scale

`dp` thường dùng cho layout và kích thước hit target; `sp` dùng cho cỡ chữ để tôn trọng tùy chọn font scaling. Không cố định mọi TextView thành `14dp` hoặc tắt font scale chỉ để giữ layout khít.

Ví dụ:

~~~xml
<TextView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:text="@string/sync_error"
    android:textSize="14sp"
    android:maxLines="3"
    android:ellipsize="end" />
~~~

Ví dụ này vẫn giới hạn số dòng là 3 nên **có thể cắt thông tin quan trọng** ở font scale lớn. Với nội dung lỗi cần đọc trọn, ưu tiên cho phép wrap/scroll/expand, tránh dùng `maxLines` một cách vô điều kiện. Đặt `14sp` chỉ là minh họa đơn vị, **không phải quy định mọi lỗi đều dùng 14sp**.

### 16.3. iOS: Dynamic Type và thay đổi chiều cao

SwiftUI dùng semantic fonts như `.body`, `.headline`, `.caption`; UIKit dùng `UIFont.preferredFont(forTextStyle:)` và `adjustsFontForContentSizeCategory` trên các thành phần hỗ trợ. Nếu phải dùng font tùy chỉnh, cần scale theo text style phù hợp để không vô hiệu hóa tùy chọn chữ lớn.

Một nhãn “Thử đồng bộ lại” có thể chiếm hai dòng khi cỡ chữ tăng. **Chiều cao control nên tăng theo nội dung**, không ép chữ vào khung 44 pt cố định rồi cắt. Cấu trúc Auto Layout/SwiftUI layout cần ưu tiên nội dung, safe area, keyboard và target thực tế.

### 16.4. RTL, localization và phương thức nhập khác

Ở ngôn ngữ RTL, icon định hướng “trước/sau” cần xem xét mirroring đúng chức năng; không được để thông tin chỉ dựa vào icon một chiều mà không có nhãn. Khi bản dịch dài, khu vực có thể chuyển dòng hoặc giảm số cột, nhưng không giảm nút xuống kích thước khó chạm.

Với bàn phím, trackpad, Switch Control hoặc Voice Access, focus order và action label phải vẫn logic. Một target 48 dp không thay thế kiểm tra **thứ tự focus**, và một control có tên đúng không thay thế vùng chạm đủ lớn cho touch.

## 17. Kiểm thử thủ công theo ma trận có thể lặp lại

### 17.1. Không chỉ kiểm thử theme mặc định

Tối thiểu, với những màn hình trọng yếu cần thử:

| Trục kiểm thử | Cấu hình tiêu biểu | Lỗi cần phát hiện |
|---|---|---|
| **Theme** | Light, Dark và các chế độ tương phản tăng cường nếu thiết bị hỗ trợ. | Text/icon chìm, token sai trong Dark Mode. |
| **Font** | Cỡ mặc định, lớn, rất lớn; bold text khi hệ thống hỗ trợ. | Text cắt, nút bị ép, overflow. |
| **Màu sắc** | Grayscale, mô phỏng một số dạng color vision deficiency. | Chỉ báo trạng thái phụ thuộc màu. |
| **Độ rộng** | iPhone nhỏ/lớn, iPad cửa sổ hẹp/rộng; Android split screen/tablet. | Vùng chạm co nhỏ, focus/label bị khuất. |
| **Input** | Touch, bàn phím, pointer; Switch Control/Voice Access khi phù hợp. | Không focus được hoặc chỉ dùng hover. |
| **Screen reader** | TalkBack trên Android, VoiceOver trên iOS. | Thiếu tên/role/state, đọc trùng, thông báo quá nhiều. |
| **Trạng thái app** | Loading, error, selected, disabled, offline, sync success. | Màu/nhãn không đúng, thiếu retry. |
| **Ảnh/overlay** | Header có ảnh, modal, tooltip, snackbar. | Contrast thay đổi theo nền, overlay che control. |
| **Dữ liệu** | Danh sách dài, tên nhiều dòng, lỗi backend dài. | Mất nội dung, focus nhảy, target chồng nhau. |

### 17.2. Một ca kiểm thử “thất bại có giá trị”

Mở màn hình danh sách ghi chú ở Dark Mode, tăng font đến mức lớn nhất người dùng có thể chọn, bật TalkBack/VoiceOver rồi thực hiện:

1. Tìm một ghi chú đang chờ đồng bộ.
2. Nghe và đọc trạng thái bằng lời mà **không dựa vào màu**.
3. Chạm nút “Thử lại” ngay bên cạnh nút “Xóa”, kiểm tra không chạm nhầm.
4. Ngắt mạng, thử đồng bộ để phát sinh lỗi.
5. Đọc toàn bộ thông báo lỗi, kiểm tra có hướng xử lý.
6. Thu hẹp cửa sổ hoặc xoay thiết bị; thử lại các bước trên.

Một màn hình PASS ở Light Mode với font mặc định có thể FAIL khi tăng cỡ chữ hoặc thay theme. Vì vậy **trạng thái UI và thiết bị là một phần điều kiện test**, không phải chi tiết trang trí.

## 18. Công cụ và kiểm thử tự động trên Android/iOS

### 18.1. Công cụ giúp tìm lỗi, không thay đánh giá nghiệp vụ

| Môi trường | Công cụ tham khảo | Phù hợp để tìm lỗi nào? | Giới hạn |
|---|---|---|---|
| **Android** | **Accessibility Scanner** | Gợi ý mục tiêu chạm nhỏ, nhãn thiếu hoặc một số vấn đề contrast. | Không hiểu đầy đủ ngữ nghĩa “Chờ đồng bộ”; có thể có false positive/negative. |
| **Android Studio** | Layout Inspector, Compose semantics inspection, Lint. | Kích thước thực, hierarchy, thuộc tính view/semantics, code smells. | Không chứng minh hit region không chồng nhau trong mọi cấu hình. |
| **Espresso / Compose UI Test** | Assertion về label, action, state và behavior. | UI state có tên/role, event sau click, lỗi khi quay lại màn hình. | Không thay được việc đo contrast thực trên ảnh/gradient hoặc test touch bằng người dùng. |
| **iOS/macOS** | **Accessibility Inspector** trong Xcode và kiểm tra trên thiết bị. | Tên, role, value, hành vi VoiceOver, hierarchy và một số audit. | Không chứng minh mọi ý nghĩa nghiệp vụ chỉ bằng màu đã được bổ sung. |
| **XCTest/XCUITest** | UI test dựa trên accessible element/identifier. | Điều khiển có thể tìm và tương tác, trạng thái sau action. | Không thay được mắt thường, thử vùng chạm sát nhau và Dynamic Type thực. |
| **Thiết kế/QA** | Công cụ đo tỉ số màu, screenshot ở nhiều theme. | Tỉ số 4,5:1/3:1 theo cặp màu thực. | Cần chọn đúng loại nội dung, nền và trạng thái. |
| **Người dùng/công nghệ hỗ trợ** | TalkBack, VoiceOver, Switch Control, kiểm thử thao tác. | Khả năng hoàn thành nhiệm vụ và hiểu lỗi. | Cần kịch bản rõ; một người không đại diện tất cả nhu cầu. |

Nguồn: [Android Accessibility Scanner](https://support.google.com/accessibility/android/answer/6376570), [Android accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing), [Apple accessibility testing](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app).

**Không dùng một nhãn “PASS tự động” làm chứng nhận toàn bộ ứng dụng đạt WCAG hoặc App Store accessibility.** Những tiêu chí như “màu có phải cách duy nhất truyền thông tin?” đòi hỏi hiểu sản phẩm; máy quét thấy icon có `contentDescription` cũng chưa chứng minh nhãn ấy đúng.

### 18.2. Compose UI test kiểm tra action có thể truy cập

Ví dụ nút `RetrySyncIconButton` đã được cấu hình trong mục 10:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class RetrySyncAccessibilityTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun retryButtonHasNameAndCanBeActivated() {
        var tapped = false

        rule.setContent {
            RetrySyncIconButton(
                onRetry = { tapped = true },
                enabled = true
            )
        }

        rule
            .onNodeWithContentDescription("Thử đồng bộ lại")
            .assertHasClickAction()
            .performClick()

        rule.runOnIdle {
            assertTrue(tapped)
        }
    }
}
~~~

Test này xác nhận **semantics của nút và event click**, không đo diện tích vùng chạm bằng dp; để xác nhận kích thước, cần kiểm tra bounds của semantics/layout và test UI trên thiết bị. API test cần dependency và import tương ứng với phiên bản Compose đang dùng; nếu semantics của IconButton bị merge theo cách khác, cần chọn matcher cho **node có click action** thay vì giả định icon con luôn là node độc lập.

Đừng so sánh một chuỗi label tiếng Việt hardcode trong test với bản app đã dịch sang ngôn ngữ khác nếu đây là test đa ngôn ngữ. Hãy xác định locale cho test hoặc lấy expected string từ tài nguyên phù hợp.

### 18.3. Kotlin test palette có giới hạn rõ ràng

Khi tạo một danh sách token, có thể viết test:

~~~kotlin
@Test
fun accessibleBodyTextPairPassesAA() {
    val ratio = ContrastCalculator.ratio(
        Color.rgb(0, 105, 92),  // #00695C
        Color.WHITE
    )
    assertTrue(
        "Body text trên nền trắng phải >= 4.5:1",
        ratio >= 4.5
    )
}
~~~

Test này sử dụng cùng implementation Android Color như mục 7; nếu chạy local unit test không có Android runtime, dùng Robolectric/instrumented hoặc tách hàm tính RGB thuần. Giá trị `#00695C` tương phản khoảng 6,614:1 với trắng. **Không viết test chỉ xác nhận “tên token có chữ Accessible”**: phải đo cặp màu thật.

### 18.4. XCTest/XCUITest với nhãn hành động

Ví dụ Swift UI test:

~~~swift
import XCTest

final class AccessibilityFlowUITests: XCTestCase {
    func testRetryActionIsReachable() {
        let app = XCUIApplication()
        app.launch()

        let retry = app.buttons["Thử đồng bộ lại"]
        XCTAssertTrue(retry.waitForExistence(timeout: 5))
        XCTAssertTrue(retry.isHittable)

        retry.tap()
        // Assertion thực tế nên kiểm tra trạng thái mới
        // hoặc lệnh nghiệp vụ được gọi bằng fake/backend test.
    }
}
~~~

`isHittable` cho biết element có thể tương tác trong ngữ cảnh hiện tại theo XCUITest; **nó không chứng minh kích thước target đủ lớn hoặc thao tác chính xác với ngón tay**. Bổ sung kiểm tra frame/layout, thử trên thiết bị và chú ý khoảng cách với nút nguy hiểm bên cạnh.

### 18.5. Đánh giá contrast từ screenshot

Quy trình kiểm tra có thể:

1. Dùng **một bản build xác định** với theme, locale, cỡ chữ và trạng thái rõ.
2. Chụp màn hình thực; chọn pixel bên trong vùng chữ/nền không chịu anti-aliasing nếu đo màu phẳng.
3. Với chữ có anti-aliasing, xác định foreground/background theo token thiết kế và quan sát những vùng rủi ro; đừng dùng một pixel viền glyph có alpha như màu chữ gốc.
4. Với overlay/ảnh/gradient, kiểm tra cả vùng có contrast thấp nhất trong những vị trí có nội dung.
5. Ghi lại **màu, tỉ số, tiêu chí, điều kiện và ảnh chứng cứ**.
6. Sau khi sửa token, chụp lại cả light/dark, selected, focused, error.

Một công cụ đo tự động có thể bỏ sót chữ đặt trên ảnh hoặc đánh giá nhầm ranh giới trang trí là thành phần thiết yếu. Số liệu cần **người có hiểu biết về UI xác nhận**.

## 19. Bài thực hành: kiểm tra danh sách ghi chú ngoại tuyến

### 19.1. Yêu cầu

Nhóm mobile nhận một màn hình **Danh sách ghi chú** trên iOS và Android. Thiết kế đang có:

1. Tiêu đề phụ “Cập nhật lần cuối” dùng chữ `#999999` trên nền `#FFFFFF`.
2. Một liên kết thao tác “Xem chi tiết” dùng chữ `#777777` trên nền trắng, kích thước chữ thông thường.
3. Một biểu tượng đồng bộ vẽ bằng `#BDBDBD` trên nền trắng; đó là biểu tượng **duy nhất** cho biết hàng có thể mở thông tin sync.
4. Nút Xóa có glyph 16 × 16 dp trong View clickable **32 × 32 dp** trên Android và 32 × 32 pt trên iOS.
5. Nút Thử lại nằm ngay cạnh nút Xóa, cả hai không có nhãn ngoài icon.
6. Trạng thái ghi chú chỉ là chấm **xanh, vàng, đỏ**, không có chữ hay icon hình dạng khác.
7. Khi user bấm Lưu offline, màu chấm lập tức đổi sang xanh dù chưa có server ACK.
8. Màn hình iPad/fullscreen nhìn ổn, nhưng khi co cửa sổ và tăng cỡ chữ, badge bị cắt chỉ còn chấm màu.

**Dữ liệu ví dụ**:

| Ghi chú | ID | Trạng thái nghiệp vụ |
|---|---|---|
| Họp nhóm | `N-101` | Đã lưu cục bộ, **chưa đồng bộ server**. |
| Kiểm tra thiết bị | `N-202` | Đồng bộ thành công revision `7`. |
| Danh sách vật tư | `N-303` | Lỗi đồng bộ, cần thử lại. |

Đây là tình huống đào tạo tự chứa; các mã ID và màu không đại diện một sản phẩm thật.

### 19.2. Nhiệm vụ của người học

1. Tính hoặc tra tỉ số contrast cho ba cặp màu được chỉ ra; xác định tiêu chí nào có khả năng không đạt.
2. Đề xuất token chữ phụ đạt 4,5:1 trên trắng **có biên an toàn**, không chỉ đổi `#777777` thành `#767676` rồi kết thúc.
3. Chỉnh biểu tượng đồng bộ và cách người dùng nhận ra nút bằng nhãn, icon, hit target, accessibility label.
4. Đặt mục tiêu hit area thực cho nút Xóa/Thử lại trên Android và iOS; giải quyết khoảng cách để tránh chạm nhầm thao tác nguy hiểm.
5. Viết ít nhất ba biến thể status **không chỉ dựa vào màu** cho N-101/N-202/N-303.
6. Đưa ra thông điệp sau khi người dùng lưu N-101 offline và sau khi server xác nhận revision mới.
7. Mô tả một đường test bằng TalkBack/VoiceOver để tìm N-303 và thực hiện Thử lại.
8. Kiểm tra màn hình trên light/dark, font lớn và iPad window hẹp; xác nhận không mất nội dung và không có target overlap.
9. Đề xuất ít nhất một unit test contrast, một UI test action name/semantics và một test nghiệp vụ cho trạng thái sync.
10. Phác thảo cách ưu tiên sửa theo rủi ro người dùng, không chỉ ưu tiên phần dễ chỉnh CSS/màu.

### 19.3. Đáp án để tự đối chiếu

| Thành phần | Kết quả ban đầu | Hướng sửa |
|---|---|---|
| Chữ phụ `#999999` trên trắng | Khoảng **2,849:1**, không đạt 4,5:1 cho chữ thường. | Dùng token text tối hơn, đo lại cả dark theme. |
| Link `#777777` trên trắng | Khoảng **4,478:1**, **không đạt** 4,5:1 dù gần ngưỡng. | Chọn màu có biên an toàn, không dựa vào rounding. |
| Icon `#BDBDBD` trên trắng | Khoảng **1,879:1**; không đạt 3:1 nếu icon thiết yếu theo 1.4.11. | Tăng contrast, thêm tên và affordance hành động. |
| Android nút 32 × 32 dp | Nhỏ hơn khuyến nghị **48 × 48 dp**. | Mở rộng View hoặc hit region hợp lệ; không overlap nút kế bên. |
| iOS nút 32 × 32 pt | Nhỏ hơn **44 × 44 pt mặc định khuyến nghị** của HIG, mặc dù không nhỏ hơn ngưỡng tối thiểu 28 pt được nêu trong hướng dẫn hiện hành. | Ưu tiên 44 pt hoặc giải pháp đạt thao tác thoải mái; xem bố cục/hit-test thật. |
| Chấm xanh/vàng/đỏ | Chỉ dựa vào màu, thiếu thông tin ngôn ngữ. | Icon khác hình dạng + nhãn “Chờ đồng bộ/Đã đồng bộ/Lỗi đồng bộ”. |
| N-101 đổi xanh sau lưu local | **Sai nghiệp vụ**: chưa có server ACK. | “Đã lưu trên thiết bị, chờ đồng bộ”; chỉ đổi thành synced khi xác nhận revision hiện hành. |
| Badge bị cắt khi font lớn | Mất thông tin/trải nghiệm ở layout thích ứng. | Cho wrap/reflow, tăng chiều cao, cung cấp text ở vị trí khác nếu cần. |

Một **mẫu nhãn tốt**:

~~~text
N-101  Họp nhóm
       🕒 Đã lưu trên thiết bị · Chờ đồng bộ

N-202  Kiểm tra thiết bị
       ✓ Đã đồng bộ

N-303  Danh sách vật tư
       ⚠ Lỗi đồng bộ · [Thử lại]
~~~

Các ký hiệu Unicode ở trên **chỉ minh họa văn bản**, không bắt buộc dùng emoji trong UI production. Dùng SF Symbols/Material Icons hoặc vector của dự án khi cần, và đảm bảo semantic tree truyền **nhãn tương đương**. Khi app dùng i18n, hiển thị các string từ resource.

### 19.4. Tiêu chí nghiệm thu của bài thực hành

- Chữ quan trọng đủ contrast theo loại và nền, có bản đo **không làm tròn**.
- Nút chạm quan trọng có target thực đủ lớn/được bố trí hợp lý theo nền tảng, không chồng với nút nguy hiểm.
- Lỗi, trạng thái chọn và trạng thái sync có ít nhất một **dấu hiệu ngoài màu**.
- TalkBack/VoiceOver đọc được hành động “Thử đồng bộ lại”, thông báo lỗi có nghĩa, không lặp vô hạn.
- Font lớn/Dark Mode/cửa sổ hẹp không khiến nội dung quan trọng biến mất.
- Ghi local và server ACK thể hiện khác nhau; callback đồng bộ cũ không đánh dấu revision mới thành synced.
- Mỗi kết luận QA có thể truy vết đến **màn hình, state, hệ điều hành, thiết bị hoặc ảnh bằng chứng**.

## 20. Những sai lầm phổ biến cần tránh

| Sai lầm | Hậu quả | Cách xử lý đúng |
|---|---|---|
| Dùng `#777777` trên trắng và làm tròn 4,478 thành 4,5. | Báo PASS sai ở ngưỡng 4,5:1. | So sánh giá trị tính **chưa làm tròn**, thiết kế có biên an toàn. |
| Dùng ngưỡng 3:1 cho mọi text vì “app dùng chữ khá lớn”. | Chữ thường có thể không đạt 1.4.3 AA. | Xác định đúng chữ thường/chữ lớn theo định nghĩa. |
| Đo icon màu gốc mà không tính alpha. | Tỉ số thực khác bản tính. | Compositing theo nền thật, kiểm tra render cuối. |
| Cho rằng màu hệ thống luôn PASS trên nền tùy chỉnh. | Sai cặp màu, đặc biệt Dark Mode/overlay. | Đo foreground và background liền kề ở từng theme. |
| Kiểm tra contrast mà không kiểm tra semantic. | Icon đủ đậm nhưng người dùng không biết chức năng. | Label/role/state và non-color cue. |
| Tô đỏ viền ô nhập mà không có thông báo. | Người dùng khó biết trường nào sai và sửa thế nào. | Text lỗi cụ thể + semantics + focus phù hợp. |
| Chỉ có chấm màu đỏ/xanh/vàng ở danh sách. | Người dùng không phân biệt màu không nhận biết trạng thái. | Văn bản/icon/pattern và label cho assistive tech. |
| Icon 24 dp nhưng hitbox cũng chỉ 24 dp. | Dễ chạm nhầm dù icon trông “đúng kích thước”. | Tăng clickable region, ưu tiên control 48 dp trên Android. |
| Gọi 44 pt là “Apple bắt buộc tối thiểu” ở mọi trường hợp. | Mô tả không đúng HIG hiện hành. | Phân biệt **mặc định khuyến nghị 44 pt** và **tối thiểu 28 pt** đang được Apple nêu; đánh giá UX thực tế. |
| Nghĩ WCAG 24 CSS px = Android 24 dp = iOS 24 pt. | Trộn hệ đơn vị và phạm vi quy định. | Phân biệt tiêu chí web/ICT và hướng dẫn nền tảng native. |
| Mở rộng vùng chạm bằng overlay đè nút khác. | Hit-test khó đoán, action nguy hiểm bị chạm nhầm. | Sửa layout, đo vùng tương tác và khoảng cách. |
| Vô hiệu font scaling để giữ màn hình đẹp. | Người dùng chữ lớn không thể đọc app. | Layout reflow/scroll/wrap và semantic typography. |
| Gắn live region cho mọi hàng đồng bộ. | TalkBack đọc liên tục, khó tương tác. | Thông báo có chọn lọc theo event cần thiết. |
| Screenshot light mode đạt nên bỏ qua dark mode. | Token/alpha có thể không đạt khi nền đổi. | Test ma trận theme và UI state. |
| Dùng Accessibility Scanner là chứng nhận duy nhất. | Bỏ sót ngữ nghĩa và điều kiện sử dụng. | Kết hợp máy quét, test code, người kiểm thử và công nghệ hỗ trợ. |
| Chỉ đo nhãn khi màn hình tĩnh. | Overlay, snackbar, chọn item hoặc focus có thể phá contrast. | Test default/pressed/selected/error/focus/loading. |
| Chỉ dùng icon kiểm tra trạng thái sync nhưng server ACK sai. | Thông tin nghiệp vụ sai dù accessibility token đúng. | Revision-aware state, pending queue và dữ liệu từ repository. |

## 21. Checklist rà soát trước khi phát hành

### 21.1. Tương phản và khả năng đọc

- [ ] Có danh sách token màu và cặp foreground/background được dùng thực tế, gồm Light và Dark Mode.
- [ ] Chữ thông thường quan trọng được đo theo ngưỡng **≥ 4,5:1** khi áp dụng WCAG 1.4.3 AA; chữ lớn theo đúng định nghĩa được đo **≥ 3:1**.
- [ ] Những phần phi văn bản cần thiết như icon, ranh giới và trạng thái được kiểm tra theo **≥ 3:1** khi thuộc phạm vi WCAG 1.4.11.
- [ ] Chỉ số tính bằng tỉ số thực **chưa làm tròn**; có biên an toàn cho palette mới.
- [ ] Đã kiểm tra alpha/overlay, ảnh/gradient, selected/pressed/focus/error, không chỉ bản thiết kế mặc định.
- [ ] Text phụ, placeholder, timestamp và text trên button được kiểm tra, không mặc định “phụ” có thể nhạt tùy ý.
- [ ] Đã thử chữ lớn, Dynamic Type/font scale, đảo màu/tăng tương phản khi OS hỗ trợ.
- [ ] Không khóa chiều cao hàng hoặc cắt mất lỗi quan trọng khi font tăng.

### 21.2. Target và khả năng tương tác

- [ ] Kiểm tra **hit region** của mọi nút quan trọng chứ không chỉ kích thước icon.
- [ ] Android hướng tới **48 × 48 dp** cho mục tiêu chạm; chọn khoảng cách để giảm chạm nhầm theo bối cảnh.
- [ ] iOS/iPadOS ưu tiên **44 × 44 pt** cho control thường dùng và tham khảo mức tối thiểu HIG hiện hành khi cần thiết.
- [ ] Những mục tiêu nhỏ không được mở rộng thành vùng chạm chồng lấn nhau, nhất là Xóa/Thử lại/Đóng.
- [ ] Nhãn của checkbox/radio/list item có thể kích hoạt hoặc điều hướng theo UX hợp lý.
- [ ] Không có hành động thiết yếu chỉ thực hiện được bằng hover hoặc kéo-thả khi có thể cung cấp cách khác.
- [ ] Focus keyboard/Switch Control và thứ tự focus được kiểm tra riêng với touch.
- [ ] Target vẫn dễ dùng trên màn hình hẹp, cửa sổ iPad resize và cỡ chữ lớn.

### 21.3. Không chỉ dựa vào màu

- [ ] Success, warning, error, selected, syncing và disabled có dấu hiệu ngoài màu khi truyền thông tin cần thiết.
- [ ] Mỗi lỗi có **mô tả bằng lời** và gợi ý giải quyết, không chỉ border đỏ.
- [ ] Các nút icon-only có tên accessible nói **hành động**, không chỉ tên hình vẽ.
- [ ] Biểu đồ có nhãn, marker/nét/pattern hoặc bảng dữ liệu tương đương, không chỉ chú giải hue.
- [ ] Trạng thái hiển thị bằng chữ và state cho TalkBack/VoiceOver nhất quán.
- [ ] Notification/live region chỉ phát sự kiện quan trọng, không đọc lại mọi thay đổi UI.
- [ ] Đã kiểm tra bằng grayscale/mô phỏng color deficiency như một phương pháp bổ trợ.

### 21.4. Chất lượng ứng dụng Android/iOS

- [ ] Chỉ báo “đã lưu cục bộ” và “đã đồng bộ máy chủ” đúng với repository/revision, không báo sai vì UI đổi màu.
- [ ] Màn hình vẫn truy cập được khi bị tạo lại, app chuyển nền và một số tác vụ trả kết quả muộn.
- [ ] Permission dialog và ảnh đính kèm không che vĩnh viễn nút, không làm mất focus/điều hướng khi quay lại.
- [ ] Có test cả Android Views/Compose hoặc UIKit/SwiftUI tùy nền tảng đang dùng.
- [ ] Accessibility Scanner/Inspector, TalkBack/VoiceOver và test tương tác thực tế đã được thực hiện với phạm vi đã xác định.
- [ ] Có bằng chứng QA gắn với màn hình, state, theme, font, thiết bị, build và tiêu chí kiểm tra.
- [ ] Các lỗi nặng (không thể đọc, không thể chạm, chạm nhầm Xóa, không biết dữ liệu đã lưu hay chưa) được ưu tiên xử lý trước các khác biệt thẩm mỹ nhỏ.
- [ ] Kết quả kiểm thử accessibility được ghi nhận như một phần review phát hành, không chỉ là kiểm tra cuối cùng của đội thiết kế.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Một nhãn ghi chú thông thường có màu `#777777` trên trắng, công cụ hiển thị tỉ số 4,48:1. Nhãn có đạt WCAG 1.4.3 AA không? Vì sao không nên làm tròn trước khi kết luận?

**Câu 2.** Một tiêu đề rất lớn có tỉ số contrast 3,2:1. Trường hợp nào có thể chấp nhận ngưỡng 3:1 cho text và trường hợp nào vẫn cần 4,5:1?

**Câu 3.** Một biểu tượng cảnh báo là dấu hiệu duy nhất người dùng nhìn thấy khi đồng bộ lỗi; icon có tỉ số 2,9:1 với nền. Nên đánh giá những tiêu chí nào và bổ sung tín hiệu gì?

**Câu 4.** Android có icon hình vẽ 20 dp nằm trong `IconButton` với target thực 48 dp. Có nhất thiết phóng hình vẽ lên 48 dp không? Khi nào vẫn có thể khó chạm nhầm?

**Câu 5.** Apple HIG hiện hành mô tả 44 × 44 pt và 28 × 28 pt cho iOS/iPadOS ra sao? Vì sao ứng dụng không nên coi việc đạt 28 pt là đủ cho mọi nút quan trọng?

**Câu 6.** Một nhóm nói “chúng tôi đã đạt WCAG 2.5.8 vì nút Android rộng 24dp”. Nhận định này đúng không? Đâu là sự khác nhau giữa CSS px, dp và pt?

**Câu 7.** Hai nút Xóa và Lưu đều được mở rộng hit area nhưng vùng chạm chồng nhau. Cần sửa ở đâu và vì sao việc chỉ tăng padding là chưa đủ?

**Câu 8.** Một ô nhập có border đỏ khi lỗi, không có text và TalkBack vẫn đọc “Tiêu đề, ô nhập”. Điều gì thiếu và cần thay đổi như thế nào?

**Câu 9.** Đồ thị doanh thu/chi phí có hai đường đỏ và xanh, cả hai đều đủ 3:1 với nền trắng. Vì sao vẫn có thể không đạt yêu cầu thông tin không chỉ dựa vào màu?

**Câu 10.** Trong Dark Mode, text semantic `secondary` vốn ổn trên nền hệ thống nhưng bị đặt lên card tự định nghĩa có opacity. Vì sao phải đo lại?

**Câu 11.** Sổ tay hiển thị chấm xanh và “Đã đồng bộ” ngay khi database local commit, trong khi server chưa xác nhận. Đây là lỗi accessibility hay lỗi nghiệp vụ, và xử lý ra sao?

**Câu 12.** Mỗi lần một ghi chú trong danh sách 100 hàng đồng bộ xong, app phát VoiceOver/TalkBack thông báo. Trải nghiệm nào có thể bị ảnh hưởng và nên thiết kế thông báo ra sao?

**Câu 13.** Một màn hình có font scale lớn khiến nút “Thử lại” bị cắt thành một icon không nhãn. Cần kiểm tra gì ngoài việc tăng contrast của icon?

**Câu 14.** Một bài test Compose xác nhận `assertHasClickAction()` và một UI test XCUITest xác nhận `isHittable`. Hai phép thử đó có đủ để khẳng định các nút có target lớn, không chồng nhau và dễ thao tác không?

**Câu 15.** Khi một bản thiết kế vượt mọi ngưỡng màu trên Figma nhưng bị lỗi ở thiết bị thực, cần kiểm tra các yếu tố nào trước khi kết luận công cụ đo sai?

### Gợi ý tự đối chiếu

1. **Không đạt**, vì 4,478...:1 nhỏ hơn 4,5:1. Ngưỡng phải so giá trị chưa làm tròn; chọn màu có biên an toàn.
2. Chỉ áp dụng 3:1 khi text thực sự thuộc định nghĩa **large text** của WCAG hoặc điều kiện tương đương được đánh giá đúng; text thường cần 4,5:1 AA.
3. Icon thiết yếu có thể thuộc 1.4.11 (ít nhất 3:1 với nền liền kề) và cả 1.4.1 vì chỉ dùng màu; thêm nhãn **“Lỗi đồng bộ”**, icon/hình dạng rõ, và action thử lại.
4. Không. **Glyph nhỏ trong target lớn** là cách làm hợp lý. Vẫn phải kiểm tra khoảng cách, hit area chồng lấn, parent clipping và việc action chỉ có thể chạm ở phần visual nhỏ.
5. Apple nêu **44 × 44 pt là kích thước control mặc định**, **28 × 28 pt là tối thiểu** trong HIG iOS/iPadOS hiện hành. Với nút dùng thường xuyên, người dùng có hạn chế vận động hoặc bố cục dày đặc, nên ưu tiên vùng lớn và thử thực tế.
6. **Không chính xác**. WCAG 2.5.8 quy định 24 × 24 **CSS px** cho web cùng ngoại lệ; Android native dùng **dp** với khuyến nghị phổ biến 48 dp, Apple dùng **pt**. Không được tự quy đổi một-một để tuyên bố đạt chuẩn.
7. Phải đo lại hit-testing, layout và khoảng cách; tách vùng chạm bằng kích thước/position rõ, tránh delegate/overlay đè lên nút khác.
8. Thiếu mô tả lỗi bằng chữ, gợi ý sửa, và semantics trạng thái/lỗi phù hợp. Hiển thị “Vui lòng nhập tiêu đề”, kết nối với control và bảo đảm screen reader nhận được.
9. Hai đường chỉ khác hue; có thể không phân biệt được với một số người dùng. Thêm **nét liền/nét đứt, marker hình dạng, nhãn và dữ liệu tương đương**.
10. Màu nền thật sau compositing khác nền hệ thống; tỉ số phải tính lại theo **cặp màu render cuối** với theme/state cụ thể.
11. **Trước hết là lỗi nghiệp vụ** làm thông tin UI và accessible label sai. Phải phân biệt local saved/pending/synced và dựa vào server ACK cho revision hiện tại.
12. Thông báo quá nhiều cắt ngang việc đọc/sử dụng màn hình. Chỉ công bố **kết quả quan trọng** hoặc tóm tắt thay đổi, giữ state có thể tra cứu trong UI.
13. Reflow, wrap, chiều cao row, vùng chạm, thứ tự focus, khả năng hiển thị nhãn và tính đúng đắn của state; không chỉ icon contrast.
14. **Không đủ**. Chúng kiểm tra sự tồn tại của action/hittability trong điều kiện test; còn phải đo vùng tương tác, khoảng cách, clip/overlay và thử bằng touch/assistive tech.
15. Kiểm tra theme, alpha, ảnh/gradient, pressed/selected/focus/disabled states, font scale, hệ màu, clipping, thiết bị, đường đi của token và liệu pixel được đo có thật là màu foreground/background thiết yếu hay không.

## 23. Tài liệu tham khảo và kết luận

### W3C — tiêu chí và cách áp dụng

- [WCAG 2.2 — W3C Recommendation](https://www.w3.org/TR/WCAG22/)
- [Understanding SC 1.4.3 — Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum)
- [Understanding SC 1.4.11 — Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast)
- [Understanding SC 1.4.1 — Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color)
- [Understanding SC 2.5.8 — Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum)
- [Understanding SC 2.5.5 — Target Size (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced)
- [WCAG2ICT — Guidance on Applying WCAG to Non-Web ICT](https://www.w3.org/TR/wcag2ict-22/)

### Android

- [Android Developers — Make apps more accessible](https://developer.android.com/guide/topics/ui/accessibility/apps)
- [Android Developers — Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility)
- [Android Developers — Accessibility semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Developers — Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing)
- [Google Accessibility Help — Touch target size](https://support.google.com/accessibility/android/answer/7101858?hl=en)
- [Google Accessibility Help — Accessibility Scanner](https://support.google.com/accessibility/android/answer/6376570)
- [Android Developers — Font and text scaling](https://developer.android.com/develop/ui/views/text-and-emoji/scaling)

### Apple

- [Apple Human Interface Guidelines — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility)
- [Apple Developer — Accessibility framework](https://developer.apple.com/documentation/accessibility)
- [Apple Developer — UIAccessibility](https://developer.apple.com/documentation/uikit/uiaccessibility)
- [Apple Developer — SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility)
- [Apple Developer — Dynamic Type](https://developer.apple.com/documentation/uikit/scaling-fonts-automatically)
- [Apple Developer — Accessibility Inspector](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app)

**Ghi chú về áp dụng:** các tỉ số WCAG và ngưỡng tương tác tham chiếu cần được đọc đúng mức tiêu chí, đơn vị và phạm vi; đặc biệt, WCAG viết cho web còn app native cần xem hướng dẫn ứng dụng WCAG2ICT và ràng buộc của sản phẩm. Các đoạn Kotlin/Swift, XML, Compose/SwiftUI trong bài là **mẫu hướng dẫn**, có thể thiếu import/dependency Gradle, resources, layout đầy đủ, test runner và cấu hình nền tảng; khi triển khai cần kiểm tra API availability, phiên bản Android/iOS và kết quả trên thiết bị thật. Đây là bài kiến thức STEP 4, không phải một báo cáo chứng nhận accessibility cho ứng dụng cụ thể.

**Kết luận:** kiểm tra tiếp cận không thể dừng ở việc chọn một palette đẹp. **Tương phản** cần được đo theo đúng loại nội dung và nền thực tế, không làm tròn để vượt ngưỡng. **Vùng chạm** phải đủ lớn và không chồng lấn, được kiểm tra bằng hit-testing thực chứ không chỉ kích thước icon. **Trạng thái, lỗi và biểu đồ** phải có tín hiệu ngoài màu như chữ, hình dạng, pattern và semantics để người dùng vẫn hiểu được khi không phân biệt màu hoặc sử dụng TalkBack/VoiceOver. Kết hợp những kiểm tra này với Dynamic Type, layout thích ứng, trạng thái offline/sync và test theo nhiều cấu hình sẽ giúp ứng dụng Android/iOS dễ đọc, dễ thao tác và truyền đạt thông tin đáng tin cậy hơn.
