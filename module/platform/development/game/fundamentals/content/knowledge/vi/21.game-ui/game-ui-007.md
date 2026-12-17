# Hiển thị thanh tiến trình, thông báo và phản hồi tương tác

> **Trọng tâm bài học:** Thiết kế thanh tiến trình, thông báo và phản hồi tương tác để người chơi phân biệt thao tác đã được nhận, công việc đang xử lý và kết quả đã xác nhận. **Nguyên tắc cốt lõi:** State gameplay có thẩm quyền quyết định điểm và hoàn tất; lớp trình bày chỉ chiếu state, giữ lỗi còn tồn tại và có thể bỏ hiệu ứng phụ mà không làm sai kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tiếp nhận thao tác, đang xử lý, hoàn thành một giai đoạn và xác nhận toàn tác vụ.
- Chọn thanh có số đo, trạng thái chưa biết tổng, nhãn tại chỗ, thông báo thoáng qua hoặc lỗi còn lưu.
- Tính phần trăm theo đúng đơn vị; giải thích vì sao phần trăm công việc không tự suy ra thời gian còn lại.
- Thiết kế hàng chờ thông báo có giới hạn mà không làm mất trạng thái gameplay hay che lỗi quan trọng.
- Dựng lại giao diện từ dữ liệu đã xác nhận, chống phát thông báo lặp khi nhận bản sao hoặc mở lại HUD.
- Kiểm tra hủy, timeout, đổi cảnh, giảm chuyển động và nguồn dữ liệu không hợp lệ bằng mô hình chạy được.

## 1. Bối cảnh và kiến thức chuẩn bị

Trong trò chơi, một lần nhấn nút có thể được nhận ngay nhưng kết quả của nó chỉ được xác nhận ở tick sau. Một tệp có thể đã tải đủ byte nhưng chưa giải mã xong. Một thông báo có thể biến mất sau hai giây trong khi lỗi mà nó nói tới vẫn tồn tại. Nếu giao diện gộp những sự việc này thành một màu xanh và dòng “Xong”, người chơi sẽ hành động dựa trên điều chưa xảy ra.

Bài học xây dựng lớp phản hồi cho một trò chơi chăm vườn: robot kiểm tra nhãn hạt giống, nhận điểm sau khi luật chơi xác nhận, và giao diện mô tả đúng tiến trình. Ta tập trung vào hợp đồng dữ liệu, cách chọn hình thức phản hồi, ưu tiên và vòng đời; không xem hiệu ứng đẹp là bằng chứng cho tính đúng.

Bạn cần biết hàm, mảng, đối tượng và vòng lặp trong JavaScript. Không cần engine hay thư viện giao diện để chạy ví dụ. Khi đưa vào engine, bạn vẫn phải kiểm tra rendering, điều khiển, hỗ trợ đọc màn hình và trải nghiệm người thật trên nền tảng đích.

## 2. Bốn câu hỏi trước khi vẽ thanh hay bật thông báo

### 2.1. Ta đang mô tả sự thật nào?

Có bốn lớp khác nhau:

| Lớp | Ví dụ trong nhà kính | Điều chưa thể kết luận |
|---|---|---|
| Đầu vào tại thiết bị | Nút kiểm tra đang được nhấn | Luật chơi đã chấp nhận yêu cầu |
| Biên nhận của ứng dụng | Đã tiếp nhận request `r17` | Hạt giống hợp lệ hoặc đã được cộng điểm |
| Tiến trình được đo | Kiểm tra xong 2 trong 4 khay | Toàn tác vụ đã ghi kết quả thành công |
| Kết quả đã xác nhận | State mới có tổng điểm 1 | Người chơi đã nhìn hoặc nghe được thông báo |

Phản hồi chạm/nhấn có thể xảy ra trước kết quả. Điều này không phải nói dối nếu nhãn phản hồi cũng đúng: “Đã nhận thao tác”, không phải “Đã trồng cây”. Âm thanh xác nhận phần thưởng chỉ được gắn với sự kiện phần thưởng đã được luật chơi chấp nhận.

Cùng một hành động có thể đi qua:

`sẵn sàng → yêu cầu đang chờ → đang xử lý → đã xác nhận`

Ngoài đường thành công phải có các nhánh bị từ chối, yêu cầu hủy, hủy đã xác nhận và chưa rõ kết quả. Không lấy việc hết một animation làm điều kiện xác nhận dữ liệu.

### 2.2. Thông tin này tồn tại trong bao lâu?

- **Trạng thái hiện hành:** tổng điểm, tác vụ đang chạy, cài đặt chưa lưu. Cần dựng lại được khi HUD mở lại.
- **Sự kiện đã xảy ra:** một lần xác nhận nhận điểm. Có danh tính ổn định nhưng không phải tất cả sự kiện đều cần hiện thành toast.
- **Ý định/yêu cầu:** người chơi muốn hủy. Chưa đồng nghĩa tác vụ đã hủy.
- **Trình bày tạm thời:** thanh lóe sáng, tiếng “tách”, dòng thông báo. Có thể bị tắt, bỏ qua hoặc kết thúc mà không thay đổi luật chơi.

Một cách tự kiểm tra: nếu xóa toàn bộ lớp giao diện, điểm và trạng thái tác vụ có còn đúng không? Nếu không, bạn đã đặt nghiệp vụ vào hiệu ứng.

### 2.3. Người chơi cần làm gì tiếp theo?

Nội dung tốt thường trả lời một hoặc nhiều câu hỏi:

1. Tôi vừa tác động vào đâu?
2. Yêu cầu có được nhận không?
3. Điều gì đang diễn ra?
4. Tôi có thể tiếp tục việc khác hay cần chờ?
5. Có thể hủy, thử lại hoặc xem chi tiết ở đâu?

“Có lỗi” không cho biết điều nào trong số đó. Trong nhà kính, “Chưa lưu được âm lượng. Giá trị đang dùng vẫn giữ nguyên; mở Tùy chọn để thử lại” rõ hơn, nếu đúng với hợp đồng lưu của trò chơi. Không hứa “không mất dữ liệu” khi hệ thống chưa kiểm chứng điều đó.

### 2.4. Có cần chiếm sự chú ý ngay lúc này không?

Một cue gần đối tượng thường ít làm gián đoạn hơn một bảng giữa màn hình. Một toast thông thường không cần lấy focus. Một lỗi cần quyết định rõ ràng có thể cần khu vực thao tác riêng; khi thật sự dùng modal thì phải có hợp đồng focus, quay lại và hủy, không chỉ phủ lớp nền tối.

Đừng để toàn bộ hệ thống phản hồi chỉ có hai lựa chọn “im lặng” và “hộp thoại bắt xác nhận”.

## 3. Đo tiến trình mà không tạo phần trăm giả

### 3.1. Chọn đại lượng có ý nghĩa

Với khối lượng đã biết:

`p = done / total`, với `0 ≤ done ≤ total` và `total > 0`.

Ví dụ đã kiểm tra 12 trong 20 khay: `p = 0,6`, tương ứng 60% số khay. Đây chưa phải 60% thời gian nếu mỗi khay có độ phức tạp khác nhau.

Ghi rõ đơn vị trong hợp đồng: byte đã nhận, đối tượng đã kiểm tra, gói công việc đã xử lý hoặc thời gian giữ nút. Không cộng trực tiếp 4 tệp với 12 MiB rồi chia cho một tổng chung.

Đối với đại lượng hiện hành như mức pin robot, một thanh đo mức và thanh tiến trình của tác vụ có nghĩa khác nhau. Theo hướng dẫn ngữ nghĩa của W3C, `meter` phù hợp cho giá trị trong một khoảng, còn hoàn thành tác vụ dùng `progressbar`; không đổi nghĩa chỉ vì hai hình chữ nhật trông giống nhau. [W3C: Meter Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/meter/)

### 3.2. Chưa biết tổng không phải là 0%

Tổng chưa biết nên được biểu diễn bằng giá trị riêng như `null`, không dùng `0` vừa để chỉ chưa biết vừa để chỉ số đo bằng không.

| Dữ kiện | Biểu diễn trung thực |
|---|---|
| Đã biết tổng 20, chưa xong đơn vị nào | 0/20, thanh xác định |
| Đang khám phá danh sách, chưa có tổng | “Đang tìm khay cần kiểm tra”, chưa có phần trăm |
| Đã xử lý 20/20, đang xác nhận lưu kết quả | “Kiểm tra khay: 20/20; đang xác nhận kết quả” |
| Đã xác nhận toàn tác vụ | “Đã hoàn tất” |
| Đã gửi hủy, chưa có kết quả hủy | “Đang chờ xác nhận hủy” |
| Quá hạn phản hồi tại giao diện | “Chưa nhận được kết quả”, không tự suy ra thất bại |

HTML định nghĩa trạng thái tiến trình chưa xác định khi không có `value`. WAI-ARIA cũng quy định không cung cấp `aria-valuenow` khi giá trị tiến trình chưa xác định. Đây là ngữ nghĩa trên web, không phải yêu cầu engine phải dùng thuộc tính HTML. [HTML Standard](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element), [WAI-ARIA 1.2: progressbar](https://www.w3.org/TR/wai-aria-1.2/#progressbar)

### 3.3. 100% của giai đoạn không phải toàn tác vụ đã thành công

Giả sử backend báo:

1. Tải xong 20/20 tệp.
2. Bắt đầu giải mã.
3. Hoàn thành kiểm tra tính hợp lệ.
4. Gắn tài nguyên vào cảnh thành công.

Ở bước 1, có thể hiển thị 100% **giai đoạn tải tệp**, nhưng chưa nên ghi “Sẵn sàng chơi”. Cách sửa không phải giữ thanh ở 99% giả tạo. Hãy đặt nhãn theo giai đoạn và biểu diễn công đoạn chưa có số đo bằng trạng thái chờ rõ ràng.

Ví dụ trong mã trả cả `percent` và `complete`. `percent = 100` cùng `complete = false` là hợp lệ khi toàn bộ đơn vị được đếm đã xong nhưng xác nhận toàn tác vụ chưa tới. Renderer không được suy ra `complete` từ `percent`.

Nếu sản phẩm không muốn người chơi hiểu nhầm, không cần trình bày số phần trăm ở giai đoạn đó: hiển thị “4/4 khay; đang xác nhận” là đủ.

### 3.4. Tổng thay đổi và tiến trình nhiều giai đoạn

Nếu đang khám phá nội dung, tổng có thể tăng từ 10 lên 15. `done = 6` sẽ chuyển từ 60% xuống 40%. Không sửa bằng cách chỉ lấy `max(percentCũ, percentMới)`: con số đó sẽ không còn khớp khối lượng.

Chọn một trong các hợp đồng:

- Chưa hiện phần trăm cho tới khi chốt tập công việc.
- Ghi “Đã xử lý 6; đang tìm thêm”, không giả tổng ổn định.
- Cho phép cập nhật tổng và giải thích rằng khối lượng đã thay đổi.
- Tách đợt mới bằng danh tính hoặc giai đoạn mới, thay vì lén đặt lại số.

Với các giai đoạn có trọng số đã định nghĩa, có thể dùng:

`P = w1 × p1 + w2 × p2 + … + wn × pn`, với mọi `wi ≥ 0` và tổng trọng số bằng 1.

Ví dụ ba giai đoạn có trọng số 0,2; 0,6; 0,2. Khi `p1 = 1`, `p2 = 0,5`, `p3 = 0`, ta có `P = 0,5`. Đây là 50% theo mô hình trọng số được công bố, không phải 50% thời gian thực tế. Trọng số cần có căn cứ từ cấu trúc công việc hoặc dữ liệu của dự án; bài này không cung cấp benchmark để chọn chúng.

Nếu một giai đoạn chưa biết tiến trình thì không thay `null` bằng 0 và gọi kết quả là chính xác. Hoặc giữ trạng thái chưa xác định, hoặc chỉ nêu cận dưới có nhãn rõ. Ví dụ đã chắc chắn hoàn thành phần có trọng số 0,2 thì có thể nói “đã hoàn thành ít nhất phần tải dữ liệu”; không cần sản sinh một số dễ bị hiểu sai.

### 3.5. Làm mượt hình ảnh nhưng không sửa sự thật

Có thể nội suy chiều dài hình vẽ giữa hai mẫu để giảm giật, nhưng:

- Nhãn số và trạng thái nghiệp vụ phải lấy từ dữ liệu có thẩm quyền.
- Không cho thanh chạy vượt giá trị mới nhất chỉ vì chưa nhận mẫu tiếp theo.
- Khi đổi `jobId`, `attempt` hoặc giai đoạn, reset đường nội suy theo hợp đồng mới.
- Thành công không phải chờ hiệu ứng fill kết thúc rồi mới được ghi nhận.
- Giảm chuyển động không làm mất khả năng biết tác vụ đang chạy hay đã kết thúc.

Thời gian còn lại là một ước lượng riêng. Lấy `đã chạy / percent` ở đầu quá trình rất dễ dao động; một spinner không phải nguồn dữ liệu cho ETA. Nếu có ước lượng, gắn nhãn “ước tính”, phạm vi áp dụng và chính sách khi nó không còn tin cậy.

## 4. Chọn kênh phản hồi, mức ưu tiên và cách đọc

### 4.1. Một hệ phân cấp đủ dùng

| Dạng phản hồi | Dùng khi | Cần tránh |
|---|---|---|
| Nhấn/hover/focus tại điều khiển | Xác nhận vị trí đầu vào | Âm thành công nghiệp vụ ngay khi bấm |
| Nhãn trạng thái tại đối tượng | Công việc đang diễn ra tại chỗ | Chỉ đổi màu, không có nghĩa bằng chữ/cue khác |
| Thanh/nhãn tiến trình | Có quá trình kéo dài | Phần trăm giả hoặc không ghi giai đoạn |
| Toast thông thường | Kết quả phụ, có thể đọc lại từ state | Chiếm focus hoặc chặn thao tác |
| Banner/trạng thái lỗi còn lưu | Vấn đề còn cần biết hoặc hành động | Tự biến mất chỉ vì TTL đã hết |
| Modal có thao tác | Quyết định thực sự cần ngắt ngữ cảnh | Dùng cho mọi việc nhỏ |

Mức ưu tiên của thông báo không quyết định tính đúng của gameplay. Một thông báo thấp bị bỏ khỏi hàng chờ không được làm mất vật phẩm hay điểm đã xác nhận.

### 4.2. Hàng chờ hữu hạn phải nói rõ cái gì được bỏ

Trong mô hình của bài:

- Một toast đang hiển thị.
- Tối đa hai toast chờ.
- Ưu tiên 3 trước 2 trước 1; cùng ưu tiên thì thứ tự sớm hơn được giữ trước.
- Không cắt ngang toast đang đọc; ưu tiên mới chỉ ảnh hưởng hàng chờ.
- Toast quá tuổi tại thời điểm xét không được phát bù.
- Khi đầy, bỏ thông báo chờ ưu tiên thấp nhất; nếu hòa thì bỏ cái mới hơn.
- Vấn đề quan trọng vẫn có banner hoặc trạng thái bền; không chỉ gửi một toast rồi hy vọng người chơi thấy.

Đây là chính sách minh họa, không phải thời lượng hay giới hạn tối ưu cho mọi trò chơi. Nếu thật sự cần thông báo quan trọng có thể tìm lại sau nhiều phút, xây nhật ký có thể mở lại và chính sách lưu rõ ràng. Bộ đếm `dropped` trong ví dụ chỉ phục vụ kiểm thử, không phải nhật ký cho người chơi.

Không dùng một `Set` chứa mọi ID từ đầu phiên cho tới vô hạn mà không tính giới hạn bộ nhớ. Ví dụ dùng cursor thứ tự đơn điệu do nguồn dữ liệu cấp. Đổi lại, hợp đồng nguồn phải ổn định: một sự kiện đã xác nhận không được gán một cursor mới chỉ vì gửi lại.

### 4.3. Phản hồi dễ tiếp cận không đồng nghĩa nhiều hiệu ứng hơn

Một thông tin cần thiết nên vẫn hiểu được khi tắt âm hoặc không phân biệt được màu dùng trong thiết kế. Kết hợp chữ, hình dạng/biểu tượng có nhãn và cue tùy chọn thay vì chỉ thêm tiếng “bíp”. Hướng dẫn Xbox về cue bổ sung là một nguồn thiết kế cho cách truyền thông tin qua nhiều kênh. [Xbox XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues)

Ví dụ:

- “Đã kiểm tra 4/4 khay; đang xác nhận” kèm biểu tượng trạng thái.
- “Chưa lưu cài đặt” và một đường đi mở Tùy chọn.
- “Đã ghi 1 điểm: hạt giống đã được kiểm tra” có thể dùng cho dòng xác nhận, không phải chỉ số `1` bị đọc trơ ra.
- Giảm hoặc bỏ hiệu ứng trượt/phóng; giữ nhãn tĩnh có ý nghĩa.
- Cho phép thời gian đọc dài hơn hoặc tắt toast phụ; thông tin thiết yếu vẫn ở HUD/banner.

Trên web, thay đổi trạng thái không cần giành focus có thể được đưa qua `role="status"` và vùng thông báo phù hợp. Không biến từng phần trăm ở mỗi frame thành một lần đọc mới. Hướng dẫn về status messages của W3C giải thích mục tiêu truyền thay đổi mà không ngắt ngữ cảnh; mức độ nói nhiều vẫn cần kiểm tra với người dùng và công nghệ hỗ trợ. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Không đồng nhất “priority 3” trong hàng chờ sản phẩm với `aria-live="assertive"`. Cái trước là chính sách xếp hàng nội bộ; cái sau có thể ngắt lời công nghệ hỗ trợ. Độ khẩn cần được xét về nghĩa. Nút để xử lý lỗi cũng cần điều hướng/focus riêng; một live region không thay thế được điều khiển thật.

## 5. Sản phẩm mẫu: lớp phản hồi cho nhà kính

### 5.1. Dữ kiện và đầu ra

Robot kiểm tra nhãn hạt giống. Giao diện nhận snapshot đầy đủ do lớp gameplay có thẩm quyền tạo, không nhận lệnh “hãy tự cộng một điểm”.

| Thời điểm | Dữ liệu mới | HUD phải cho biết |
|---|---|---|
| Baseline, revision 1 | Điểm 0, chưa có tác vụ | Điểm 0 |
| Tick 2, revision 2 | Tác vụ đang chờ | Đã nhận/đang chờ; điểm vẫn 0 |
| Tick 3, revision 3 | Đang kiểm tra 2/4 đơn vị | 50% giai đoạn kiểm tra; điểm vẫn 0 |
| Tick 4, revision 4 | Tác vụ thành công, tổng điểm 1 | Điểm 1, hoàn tất và một thông báo xác nhận |
| Gửi lại revision 4 | Cùng gói cũ | Không cộng điểm hoặc tạo toast nữa |
| Revision 5, cùng cursor thông báo | State mới vẫn điểm 1 | Điểm 1; không phát lại sự kiện cũ |
| Đóng rồi mở HUD | Không có sự kiện gameplay mới | Dựng điểm 1 từ state; không phát lại toast |

Sự kiện xác nhận có ID `garden-1:helper:1`, cursor thông báo bằng 1. Mở HUD không được tạo ID khác cho cùng sự kiện. Đóng HUD không xóa bộ nhớ cursor thuộc phiên.

### 5.2. Hợp đồng snapshot

Snapshot gồm:

- `scene`: danh tính lượt cảnh, không chỉ tên tài nguyên “nhà kính”.
- `rev`: revision đơn điệu trong lượt cảnh.
- `score`: giá trị tuyệt đối đã xác nhận.
- `job`: tác vụ hiện tại hoặc `null`.
- `banners`: danh sách đầy đủ các vấn đề hiện hành, tối đa bốn trong mô hình.
- `noticeCursor`: thứ tự thông báo đã được nguồn phát hành.
- `notice`: một thông báo tùy chọn gắn đúng cursor, hoặc `null`.

`job` có `id`, `attempt`, trạng thái, nhãn giai đoạn, `done` và `total`. Lặp lại công việc dùng attempt mới; callback cũ không được áp vào attempt mới chỉ vì cùng tên công việc.

Mỗi gói là **snapshot đầy đủ**, nên revision nhảy từ 4 lên 7 vẫn đủ dựng trạng thái hiện hành. Điều này không đúng nếu gói chỉ chứa delta “+1”. Nếu dùng delta trong sản phẩm, bạn cần cơ chế phát hiện khoảng trống, baseline lại hoặc replay có thẩm quyền.

Một snapshot chỉ mang tối đa một toast. Nếu có nhiều thông báo giữa hai mẫu, ví dụ này có thể không trình bày hết. Điểm, tác vụ và banner vẫn đủ vì chúng là state đầy đủ. Không dùng hợp đồng này cho lịch sử bắt buộc phải đọc đủ mọi mục.

### 5.3. Vì sao chia thành model và renderer?

Model giữ:

- Dữ liệu đã xác nhận và revision.
- Cursor chống phát lại.
- Chính sách ưu tiên và hết hạn.
- Preference giảm chuyển động.
- Token binding để callback từ view cũ không vẽ vào view mới.

Renderer chỉ lấy projection để vẽ. Nó không tự cộng điểm, không tự xác nhận hoàn tất sau animation và không giữ tham chiếu ghi được vào snapshot gốc.

Hai lớp `Feedback` và `Receipt` có nhiệm vụ độc lập. `Feedback` nhận state/thông báo; `Receipt` thể hiện biên nhận một yêu cầu tương tác. Adapter phải liên kết kết quả của request đúng ID; không lấy “job gần đây nhất thành công” để resolve mọi request đang chờ.

### 5.4. Đồng hồ và quyền sở hữu vòng đời

Thời gian trong ví dụ là số nguyên mili giây đơn điệu do test truyền vào, không phải tick gameplay hay thời gian lịch. Miền kiểm thử cho phép tới `10^12 ms` để phép cộng deadline vẫn an toàn với số nguyên của JavaScript.

- TTL toast và timeout biên nhận dùng đồng hồ UI không bị dừng bởi pause gameplay.
- Revision xác định thứ tự state; không dùng `now` để đoán revision.
- Tuổi toast ở đây tính từ lúc model nhận, không phải tuổi đầu cuối qua mạng.
- Khi kết nối lại, lấy baseline mới và không phát bù toast lịch sử. Muốn bảo toàn thông báo qua offline cần giao thức bổ sung.
- Service thuộc phiên sống lâu hơn HUD; đóng view gọi `unbind`, không dựng lại service với cursor bằng 0.
- Đổi lượt cảnh bằng `switchScene`; nguồn phải cấp ID lượt cảnh không tái sử dụng cho callback còn có thể tới.

Hàng chờ bị xóa khi HUD đóng. Đây là chủ đích chống toast cũ đột nhiên dồn lên khi mở lại, không phải cam kết mọi phản hồi đã được người chơi nhận.


### 5.5. Đầu ra và các quyết định thiết kế

Sản phẩm của ca là toàn bộ chương trình ở mục 6, projection điểm/thanh/banner/toast, cùng trace và JSON thực thi ở mục 7. Bảng ở mục 5.1 là đầu ra quan sát được theo từng bước của kịch bản; JSON cuối còn bao gồm các ca đổi cảnh và stress nên không được đọc nhầm là kết quả riêng tick 4. Có bốn lựa chọn cần bảo vệ bằng lập luận:

| Lựa chọn | Vì sao chọn | Nhánh biên cần giữ đúng |
|---|---|---|
| Chiếu score tuyệt đối và kiểm tra revision | Gửi lại snapshot không phải thêm một phần thưởng | Cùng revision hoặc cùng cursor không sinh lần cộng/toast mới |
| Giữ state và cursor ở service, view chỉ giữ token | Có thể mở lại HUD mà không phát lại lịch sử | Callback view cũ không vẽ vào view mới; đổi lượt cảnh cần baseline mới |
| Tách queue thoáng qua khỏi banner hiện hành | Giới hạn chú ý/bộ nhớ không được làm mất lỗi hoặc điểm | Queue đầy có thể bỏ notice, nhưng banner còn cho tới snapshot giải quyết |
| Biên nhận dùng unknown sau timeout | Không có phản hồi chưa xác định tác dụng đã xảy ra hay chưa | Không tự start lại; kết quả muộn chỉ resolve request có ID khớp |

Điều kiện nghiệm thu logic: tick 2–3 vẫn 0 điểm; tick 4 là 1 điểm và một notice; bản sao/rebind vẫn 1 điểm, không replay; stage đủ đơn vị nhưng chưa xác nhận vẫn có `complete = false`. Gói sai cấu trúc phải bị từ chối trước khi làm đổi một phần state. Đạt những điều này chưa chứng minh người chơi đọc được hoặc nghe được thông báo; renderer và kiểm tra thật vẫn là phần việc riêng.

```mermaid
flowchart TD
  A["Nhấn hoặc kích hoạt tương tác"] --> B["Phản hồi tại điều khiển"]
  B --> C["Biên nhận pending theo request ID"]
  C --> D{"Kết quả có thẩm quyền?"}
  D -->|"Chưa tới và đã timeout"| E["Chưa rõ; đối soát, không tự thử lại"]
  E --> D
  D -->|"Bị từ chối hoặc hủy"| F["Nhãn nguyên nhân và đường xử lý"]
  D -->|"Đã xác nhận"| G["Snapshot: điểm và tác vụ thực"]
  G --> H{"Đúng lượt cảnh và revision mới?"}
  H -->|"Không"| I["Bỏ mẫu cũ, không sửa HUD"]
  H -->|"Có"| J["Thay state đầy đủ và cursor"]
  J --> K["Chiếu thanh, nhãn, banner"]
  J --> L{"Thông báo mới và view đang mở?"}
  L -->|"Có"| M["Hàng chờ hữu hạn theo ưu tiên"]
  L -->|"Không"| N["Không replay khi mở lại"]
  M --> O["Toast có thời hạn; không chiếm focus"]
  K --> P["Renderer và kênh hỗ trợ cần kiểm tra thật"]
  O --> P
```

## 6. Ví dụ hoàn chỉnh chạy được: model phản hồi có trạng thái và giới hạn

Mã sau chỉ chạy logic xác định trong Node.js. Nó không gọi engine, DOM, âm thanh hoặc API đọc màn hình. Các chuỗi tiếng Việt được viết trực tiếp để dễ theo dõi; sản phẩm thật nên dùng khóa bản địa hóa và dữ liệu tham số, không nối câu tùy tiện.

```javascript
"use strict";

let checks = 0;
function check(ok, message) {
  checks += 1;
  if (!ok) throw new Error(message);
}
function same(actual, expected, message) {
  check(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function throws(fn, message) {
  let failed = false;
  try { fn(); } catch (_) { failed = true; }
  check(failed, message);
}
function requireThat(ok, message) {
  if (!ok) throw new Error(message);
}
function integer(n, min = 0) {
  return Number.isSafeInteger(n) && n >= min;
}
function text(s, max = 240) {
  return typeof s === "string" && s.trim().length > 0 && s.length <= max;
}
function copy(value) {
  return JSON.parse(JSON.stringify(value));
}

const MAX_CLOCK_MS = 1e12;
const JOB_STATES = new Set([
  "pending", "running", "cancel-requested",
  "succeeded", "failed", "cancelled"
]);

function cleanJob(j) {
  if (j === null) return null;
  requireThat(j && text(j.id, 80) && integer(j.attempt, 1), "job identity");
  requireThat(JOB_STATES.has(j.state) && text(j.stage, 120), "job state");
  const unknown = j.done === null && j.total === null;
  const measured = integer(j.done) && integer(j.total, 1) && j.done <= j.total;
  requireThat(unknown || measured, "invalid progress units");
  requireThat(j.state !== "succeeded" || unknown || j.done === j.total,
              "success contradicts measured progress");
  return {
    id: j.id, attempt: j.attempt, state: j.state,
    stage: j.stage, done: j.done, total: j.total
  };
}

function cleanPacket(p) {
  requireThat(p && text(p.scene, 64), "scene");
  requireThat(integer(p.rev) && integer(p.score) && integer(p.noticeCursor),
              "revision, score or cursor");
  const job = cleanJob(p.job);
  requireThat(Array.isArray(p.banners) && p.banners.length <= 4, "banner budget");
  const codes = new Set();
  const banners = p.banners.map(b => {
    requireThat(b && text(b.code, 64) && text(b.text), "banner");
    requireThat(!codes.has(b.code), "duplicate banner code");
    codes.add(b.code);
    return {code: b.code, text: b.text};
  });
  let notice = null;
  if (p.notice !== null) {
    const n = p.notice;
    requireThat(n && integer(n.seq, 1) && n.seq === p.noticeCursor, "notice cursor");
    requireThat(text(n.id, 100) && text(n.text) &&
                integer(n.priority, 1) && n.priority <= 3, "notice");
    notice = {seq: n.seq, id: n.id, text: n.text, priority: n.priority};
  }
  return {
    scene: p.scene, rev: p.rev, score: p.score,
    job, banners, noticeCursor: p.noticeCursor, notice
  };
}

function progressView(j) {
  if (j === null) return null;
  const stateNames = {
    pending: "Đang chờ bắt đầu",
    running: "Đang xử lý",
    "cancel-requested": "Đã gửi yêu cầu hủy; đang chờ xác nhận",
    succeeded: "Đã hoàn tất",
    failed: "Chưa hoàn tất; cần xem lỗi",
    cancelled: "Đã hủy"
  };
  let ratio = j.total === null ? null : j.done / j.total;
  if (j.state === "succeeded") ratio = 1;
  const units = j.total === null
    ? (j.state === "succeeded" ? "hoàn tất theo xác nhận" : "chưa có tổng khối lượng")
    : j.done + "/" + j.total + " đơn vị";
  return {
    key: j.id + ":" + j.attempt,
    state: j.state,
    label: stateNames[j.state] + ": " + j.stage,
    units, ratio,
    // Đây là % của khối lượng được đếm, không tự xác nhận toàn tác vụ.
    percent: ratio === null ? null : Math.floor(ratio * 100),
    complete: j.state === "succeeded",
    reducedMotionAlternative: "Nhãn trạng thái tĩnh; không cần quay vòng"
  };
}

class Feedback {
  constructor(scene, {holdMs = 2000, freshMs = 6000, maxWaiting = 2} = {}) {
    requireThat(text(scene, 64), "scene");
    requireThat(integer(holdMs, 1) && holdMs <= 30000, "holdMs");
    requireThat(integer(freshMs, holdMs) && freshMs <= 120000, "freshMs");
    requireThat(integer(maxWaiting) && maxWaiting <= 8, "maxWaiting");
    this.holdMs = holdMs;
    this.freshMs = freshMs;
    this.maxWaiting = maxWaiting;
    this.scene = scene;
    this.state = null;
    this.cursor = 0;
    this.now = 0;
    this.visible = false;
    this.binding = 0;
    this.active = null;
    this.waiting = [];
    this.optionalNotices = true;
    this.reducedMotion = false;
    this.dropped = 0;
  }

  clock(now) {
    requireThat(integer(now) && now <= MAX_CLOCK_MS && now >= this.now,
                "clock must be monotonic bounded ms");
  }

  bind() {
    requireThat(!this.visible, "unbind current view first");
    this.binding += 1;
    this.visible = true;
    return this.binding;
  }

  unbind() {
    this.binding += 1;
    this.visible = false;
    this.active = null;
    this.waiting = [];
  }

  switchScene(scene) {
    requireThat(text(scene, 64), "scene");
    if (scene === this.scene) return false;
    this.unbind();
    this.scene = scene;
    this.state = null;
    this.cursor = 0;
    this.dropped = 0;
    // Giữ đồng hồ và preference; scene mới cần baseline mới.
    return true;
  }

  preferences({optionalNotices, reducedMotion}) {
    requireThat(typeof optionalNotices === "boolean" &&
                typeof reducedMotion === "boolean", "preferences");
    this.optionalNotices = optionalNotices;
    this.reducedMotion = reducedMotion;
    if (!optionalNotices) {
      this.active = null;
      this.waiting = [];
    }
  }

  tick(now) {
    this.clock(now);
    this.now = now;
    if (this.active && now >= this.active.endAt) this.active = null;
    this.waiting = this.waiting.filter(n => now < n.expiresAt);
    if (!this.active && this.waiting.length) {
      this.waiting.sort((a, b) => b.priority - a.priority || a.seq - b.seq);
      const n = this.waiting.shift();
      this.active = {...n, endAt: Math.min(n.expiresAt, now + this.holdMs)};
    }
  }

  baseline(packet, now) {
    requireThat(this.state === null, "baseline only once per scene");
    return this.apply(packet, now, true);
  }

  receive(packet, now) {
    requireThat(this.state !== null, "baseline required");
    return this.apply(packet, now, false);
  }

  apply(packet, now, baseline) {
    // Hoàn tất validation trước mọi thay đổi của model.
    this.clock(now);
    const p = cleanPacket(packet);
    if (p.scene !== this.scene) return false;
    if (!baseline && p.rev <= this.state.rev) return false;
    requireThat(baseline || p.noticeCursor >= this.cursor, "cursor regressed");

    const isNewNotice = !baseline && p.notice && p.notice.seq > this.cursor;
    this.tick(now);
    this.state = p;
    this.cursor = p.noticeCursor;
    if (isNewNotice && this.visible && this.optionalNotices) {
      const n = {...p.notice, expiresAt: now + this.freshMs};
      this.waiting.push(n);
      // Chỉ hàng chờ bị thay thế. Không cắt ngang thông báo đang đọc.
      this.waiting.sort((a, b) => b.priority - a.priority || a.seq - b.seq);
      while (this.waiting.length > this.maxWaiting && this.active !== null) {
        this.waiting.pop();
        this.dropped += 1;
      }
      // Với maxWaiting=0, vẫn cho phép một thông báo active nếu rảnh.
      this.tick(now);
      while (this.waiting.length > this.maxWaiting) {
        this.waiting.pop();
        this.dropped += 1;
      }
    }
    return true;
  }

  project(token) {
    if (!this.visible || token !== this.binding || this.state === null) return null;
    return copy({
      scene: this.scene,
      rev: this.state.rev,
      score: this.state.score,
      progress: progressView(this.state.job),
      banners: this.state.banners,
      toast: this.active === null ? null : {
        id: this.active.id, text: this.active.text,
        priority: this.active.priority, endAt: this.active.endAt,
        announcement: "polite"
      },
      motion: this.reducedMotion ? "none" : "optional"
    });
  }
}

class Receipt {
  constructor(scene, timeoutMs = 3000) {
    requireThat(text(scene, 64) && integer(timeoutMs, 1) && timeoutMs <= 120000, "receipt config");
    this.scene = scene;
    this.timeoutMs = timeoutMs;
    this.next = 0;
    this.current = null;
    this.now = 0;
  }

  start(now) {
    requireThat(integer(now) && now <= MAX_CLOCK_MS && now >= this.now,
                "receipt clock");
    if (this.current && ["pending", "unknown"].includes(this.current.state)) return null;
    requireThat(this.next < Number.MAX_SAFE_INTEGER, "request sequence exhausted");
    this.now = now;
    this.next += 1;
    this.current = {
      id: this.scene + ":request:" + this.next,
      state: "pending", deadline: now + this.timeoutMs
    };
    return this.current.id;
  }

  tick(now) {
    requireThat(integer(now) && now <= MAX_CLOCK_MS && now >= this.now,
                "receipt clock");
    this.now = now;
    if (this.current && this.current.state === "pending" &&
        now >= this.current.deadline) this.current.state = "unknown";
  }

  settle(id, result) {
    requireThat(["confirmed", "rejected", "cancelled"].includes(result), "result");
    if (!this.current || this.current.id !== id ||
        !["pending", "unknown"].includes(this.current.state)) return false;
    this.current.state = result;
    return true;
  }
}

function packet(rev, overrides = {}) {
  return {
    scene: "garden-1", rev, score: 0, job: null,
    banners: [], noticeCursor: 0, notice: null, ...overrides
  };
}
function notice(seq, priority = 2, id = "notice-" + seq) {
  return {seq, id, priority, text: "Thông báo " + seq};
}
function job(state, done = null, total = null, overrides = {}) {
  return {
    id: "label-seed", attempt: 1, state, stage: "Kiểm tra hạt giống",
    done, total, ...overrides
  };
}

// 1. Fixture gameplay: chuẩn bị không phải đã ghi điểm.
const f = new Feedback("garden-1");
let token = f.bind();
f.baseline(packet(1), 0);
f.receive(packet(2, {job: job("pending")}), 100);
same(f.project(token).score, 0, "tick 2 chưa ghi điểm");
f.receive(packet(3, {job: job("running", 2, 4)}), 200);
same(f.project(token).score, 0, "tick 3 chưa ghi điểm");
const committed = packet(4, {
  score: 1, job: job("succeeded", 4, 4), noticeCursor: 1,
  notice: {...notice(1, 2, "garden-1:helper:1"),
           text: "Đã ghi 1 điểm: hạt giống đã được kiểm tra"}
});
f.receive(committed, 300);
same(f.project(token).score, 1, "tick 4 chiếu số điểm tuyệt đối");
same(f.project(token).toast.id, "garden-1:helper:1", "thông báo xác nhận");
same(f.project(token).progress.percent, 100, "100% sau xác nhận");
check(!f.receive(committed, 300), "bản sao revision không đổi state");
f.tick(2300);
same(f.project(token).toast, null, "hết hạn đúng biên");
f.receive({...committed, rev: 5}, 2301);
same(f.project(token).toast, null, "cùng cursor không phát lại");
same(f.project(token).score, 1, "revision mới không cộng dồn điểm");
f.unbind();
same(f.project(token), null, "callback cũ không được render");
token = f.bind();
same(f.project(token).score, 1, "rebind dựng lại số điểm từ state");
same(f.project(token).toast, null, "rebind không phát lại toast");

// 2. Phần trăm trung thực: đủ count chưa đồng nghĩa hoàn tất công việc.
same(progressView(job("running", 4, 4)).percent, 100, "100% của stage đếm");
check(!progressView(job("running", 4, 4)).complete, "stage 100% chưa xong toàn tác vụ");
same(progressView(job("running", 0, 4)).percent, 0, "0 là determinate");
same(progressView(job("running")).ratio, null, "unknown không giả 0");
same(progressView(job("cancel-requested", 2, 4)).percent, 50, "hủy còn chờ");
same(progressView(job("failed", 2, 4)).ratio, 0.5, "lỗi không giả hoàn thành");
same(progressView(job("succeeded")).percent, 100, "authority báo success không cần tổng");
throws(() => cleanJob(job("running", 1, 0)), "total 0 không chia");
throws(() => cleanJob(job("running", 5, 4)), "count vượt tổng bị chặn");
throws(() => cleanJob(job("running", null, 4)), "unknown phải là một cặp null");
throws(() => cleanJob(job("succeeded", 3, 4)), "success mâu thuẫn bị chặn");

// 3. Ưu tiên hữu hạn, không cắt ngang nội dung active.
const q = new Feedback("garden-1");
const qt = q.bind();
q.baseline(packet(0), 0);
for (let i = 1; i <= 4; i++) {
  const priority = i === 4 ? 3 : 1;
  q.receive(packet(i, {noticeCursor: i, notice: notice(i, priority)}), i);
}
same(q.project(qt).toast.id, "notice-1", "active không bị cắt ngang");
same(q.waiting.map(n => n.seq), [4, 2], "giữ quan trọng và cũ hơn khi hòa");
same(q.dropped, 1, "drop được đo đếm");
q.tick(2001);
same(q.project(qt).toast.id, "notice-4", "priority cao ra tiếp theo");
q.tick(4001);
same(q.project(qt).toast.id, "notice-2", "priority thấp vẫn còn hạn");
q.tick(6002);
same(q.project(qt).toast, null, "không kéo notice quá freshness");
same(q.waiting.length, 0, "không tồn hàng chờ vô hạn");

// 4. Banner là trạng thái bền theo snapshot, không chịu TTL toast.
q.receive(packet(5, {
  noticeCursor: 4,
  banners: [{code: "store-unavailable",
             text: "Chưa lưu được cài đặt. Mở Tùy chọn để thử lại."}]
}), 7000);
q.tick(50000);
same(q.project(qt).banners.length, 1, "lỗi còn tồn tại thì banner còn");
q.preferences({optionalNotices: false, reducedMotion: true});
q.receive(packet(6, {
  noticeCursor: 5, notice: notice(5),
  banners: [{code: "store-unavailable",
             text: "Chưa lưu được cài đặt. Mở Tùy chọn để thử lại."}]
}), 50001);
same(q.project(qt).toast, null, "tắt optional không phát toast");
same(q.project(qt).banners.length, 1, "preference không xóa lỗi");
same(q.project(qt).motion, "none", "tắt motion không xóa ý nghĩa");
q.preferences({optionalNotices: true, reducedMotion: false});
q.receive(packet(7, {noticeCursor: 5, notice: notice(5)}), 50002);
same(q.project(qt).toast, null, "bật lại không đọc bù notice cũ");
same(q.project(qt).banners.length, 0, "chỉ snapshot mới giải quyết banner");

// 5. Baseline và scene: nhận state mới nhưng không replay lịch sử.
const oldToken = token;
check(f.switchScene("garden-2"), "đổi scene");
same(f.project(oldToken), null, "scene mới hủy token cũ");
const newToken = f.bind();
same(f.project(newToken), null, "chưa baseline thì chưa dựng state");
check(!f.baseline(packet(10), 3000), "scene cũ không được dùng làm baseline");
f.baseline({...packet(20), scene: "garden-2", score: 8,
            noticeCursor: 9, notice: notice(9)}, 3000);
same(f.project(newToken).score, 8, "baseline lấy tổng đã xác nhận");
same(f.project(newToken).toast, null, "baseline không replay event mới nhất");
check(!f.receive(packet(99), 3001), "callback scene cũ bị bỏ qua");
check(!f.switchScene("garden-2"), "enter cùng scene không reset cursor");

// 6. Validation phải nguyên tử, bản chiếu không lộ tham chiếu ghi.
const before = JSON.stringify({
  state: f.state, cursor: f.cursor, now: f.now,
  active: f.active, waiting: f.waiting
});
throws(() => f.receive({...packet(21), scene: "garden-2",
  job: job("running", -1, 4), noticeCursor: 10, notice: notice(10)}, 3002),
  "gói không hợp lệ");
same(JSON.stringify({
  state: f.state, cursor: f.cursor, now: f.now,
  active: f.active, waiting: f.waiting
}), before, "validation lỗi không tiến clock hay một phần state");
throws(() => f.receive({...packet(21), scene: "garden-2",
  noticeCursor: 8}, 3002), "revision mới không lùi cursor");
throws(() => f.tick(2000), "đồng hồ không được lùi");
const projected = f.project(newToken);
projected.score = 999;
same(f.project(newToken).score, 8, "consumer không sửa projection gốc");
const raw = {...packet(21), scene: "garden-2", score: 9, noticeCursor: 9};
f.receive(raw, 3002);
raw.score = 999;
same(f.project(newToken).score, 9, "producer không sửa sau receive");

// 7. Receipt: timeout chỉ là chưa rõ; kết quả đến muộn vẫn đối soát.
const r = new Receipt("garden-1");
const requestId = r.start(0);
same(r.current.state, "pending", "nhận nhấn không phải confirmed");
same(r.start(1), null, "chặn thao tác chồng trong model");
r.tick(2999);
same(r.current.state, "pending", "trước timeout");
r.tick(3000);
same(r.current.state, "unknown", "đúng hạn là unknown");
same(r.start(3001), null, "không tự tạo action mới khi chưa rõ");
check(!r.settle("wrong-id", "confirmed"), "kết quả request khác không khớp");
check(r.settle(requestId, "confirmed"), "kết quả muộn vẫn giải quyết");
check(!r.settle(requestId, "confirmed"), "không resolve hai lần");
check(r.start(3002) !== requestId, "request mới có id mới");

// 8. Stress giới hạn bộ nhớ và tính đúng của điểm.
const stress = new Feedback("garden-1", {maxWaiting: 2});
let st = stress.bind();
stress.baseline(packet(0), 0);
for (let i = 1; i <= 1000; i++) {
  stress.receive(packet(i, {
    score: i, noticeCursor: i, notice: notice(i, 1 + i % 3)
  }), i * 10);
  check(stress.waiting.length <= 2, "queue không vượt cap");
  same(stress.project(st).score, i, "score không phụ thuộc drop notice");
  check(stress.active === null || stress.active.seq <= i, "active hợp lệ");
  if (i % 100 === 0) {
    stress.unbind();
    st = stress.bind();
    same(stress.project(st).toast, null, "rebind dưới tải không replay");
  }
}
stress.tick(100000);
same(stress.waiting.length, 0, "hàng chờ đã quá hạn được dọn");
same(stress.project(st).score, 1000, "state cuối không mất vì toast bị drop");
console.log(JSON.stringify({
  checks,
  fixture: {score: f.project(newToken).score, scene: f.project(newToken).scene},
  stress: {score: stress.project(st).score, waiting: stress.waiting.length},
  receipt: r.current.state
}, null, 2));
```

## 7. Đọc chương trình theo các đường quan trọng

### 7.1. Hướng dẫn chạy và kết quả

Dán toàn bộ khối JavaScript phía trên vào `feedback-demo.cjs` ở môi trường học tập của bạn, rồi chạy `node feedback-demo.cjs`. Chương trình dùng thư viện ngôn ngữ chuẩn, không tải tài nguyên mạng và không tạo giao diện.

Kết quả của bản mã trong bài:

```json
{
  "checks": 3071,
  "fixture": {
    "score": 9,
    "scene": "garden-2"
  },
  "stress": {
    "score": 1000,
    "waiting": 0
  },
  "receipt": "pending"
}
```

`fixture.score = 9` ở báo cáo cuối không phải tác vụ tick 4 đã cộng chín lần. Nhóm kiểm thử đầu tiên xác nhận điểm 1 trong `garden-1`; các nhóm sau chủ động chuyển sang `garden-2`, đặt baseline 8 rồi nhận tổng mới 9 để kiểm tra vòng đời và cách ly tham chiếu. Tương tự, `receipt = pending` cuối cùng là request mới được tạo sau khi request trước đã được đối soát thành công.

Bộ kiểm thử là các so sánh xác định trên dữ liệu tổng hợp. Số lượng check không đo độ mượt, thời gian đọc, tốc độ engine hoặc mức tiếp cận thực tế.

### 7.2. Vì sao score là phép gán?

Dòng quan trọng trong `apply` là thay `this.state = p`, không phải:

`this.score += packet.reward`.

Một gói được gửi lại có thể mang cùng điểm 1. Chiếu giá trị tuyệt đối giữ điểm 1. Cộng dồn từ một sự kiện trình bày sẽ tạo điểm 2 dù gameplay chỉ xác nhận một lần.

Đây cũng là lý do stress test vẫn có điểm 1000 dù nhiều toast bị bỏ: state và hàng chờ hiệu ứng không cùng chịu chính sách mất dữ liệu.

Không suy rộng rằng gửi snapshot tuyệt đối tự giải quyết mọi vấn đề đồng bộ. Mô hình giả định nguồn duy nhất cấp `rev` đúng; nó không phân xử hai nguồn cùng nhận là authoritative, không xác thực client từ xa, và không tính lại luật cộng điểm.

### 7.3. Vì sao baseline không phát toast?

Khi HUD mở, baseline cho biết hiện tại đã có gì. Nó không chứng minh người chơi vừa làm những việc ấy.

Một baseline có thể chứa điểm 11 và cursor 7. Renderer nên hiện 11; nó không nên phát bảy tiếng chúc mừng, cũng không cần phát lại sự kiện cursor 7. Vì vậy `baseline` nạp cursor nhưng không đưa notice vào queue.

Nếu sản phẩm cần báo những kết quả đã bỏ lỡ khi người chơi vắng mặt, thiết kế một màn hình “Kết quả chưa xem” có trạng thái đã xem riêng. Không lén biến baseline thành lịch sử sự kiện.

### 7.4. Cursor thay thế điều gì, và không thay thế điều gì?

Cursor là một số thứ tự đơn điệu trong một scene. Nó cho phép nhớ phần thông báo đã đi qua mà không giữ một tập ID tăng mãi.

Đổi lại, cần các bất biến nguồn:

1. Một scene mới có identity mới; callback cũ không được giả làm scene mới.
2. Cùng một sự kiện phát lại giữ nguyên cursor và ID.
3. Cursor không lùi trong revision state mới.
4. Notice nếu có phải khớp `noticeCursor` của snapshot.
5. Một revision không được đại diện cho hai state khác nhau.

Chương trình kiểm tra cấu trúc, cursor lùi và cảnh không khớp. Nó bỏ revision cũ, nhưng không lưu mọi snapshot trước đây để phát hiện nguồn sửa ngầm nội dung của cùng revision. Đó là trách nhiệm của giao thức nguồn và công cụ chẩn đoán.

Cursor chống phát lại trong phạm vi phiên model này; nó không bảo đảm “người chơi đã đọc đúng một lần”. Queue có thể bỏ mục, HUD có thể đóng, thiết bị có thể mất điện, renderer có thể chưa vẽ hoặc người chơi nhìn chỗ khác.

### 7.5. Vì sao kiểm tra gói trước khi tick?

Nếu vừa đọc `score` thì gán ngay, sau đó mới thấy `done = -1`, một gói lỗi có thể để hệ thống ở trạng thái nửa cũ nửa mới. `cleanPacket` kiểm tra toàn bộ, sao chép phần được chấp nhận, rồi mới tiến đồng hồ và thay state.

Với gói không hợp lệ, revision, score, cursor và queue không được thay đổi một phần. Khi chuyển sang engine, không bắt exception rồi âm thầm cho renderer tiếp tục dùng một nửa gói. Ghi lỗi chẩn đoán có giới hạn, giữ state trước đó và lấy baseline lại nếu hợp đồng kết nối yêu cầu.

Mô hình không âm thầm clamp `done > total` thành 100%. Clamp có thể che lỗi dữ liệu. Nếu sản phẩm có miền đầu vào bẩn và cần cách phục hồi, hãy quy định rõ “không có số đo hợp lệ” thay vì bịa số.

### 7.6. Timeout không phải bằng chứng tác vụ thất bại

`Receipt` giữ trạng thái `unknown` khi quá hạn. Nó không tự hoàn tiền tài nguyên, xóa tác vụ hay gửi yêu cầu mới.

Trong hệ thống thật, có thể xảy ra:

- Yêu cầu chưa được nhận.
- Yêu cầu đã được nhận nhưng xử lý chậm.
- Kết quả đã được ghi nhưng phản hồi chưa tới.
- Giao diện đã đổi cảnh trong khi công việc vẫn tồn tại ở nơi khác.

Nếu người chơi thử lại ngay với ID mới, có thể tạo tác dụng hai lần. Adapter cần hỏi trạng thái hoặc thử lại theo hợp đồng idempotency của nghiệp vụ. Mô hình biên nhận không triển khai nghiệp vụ đó; nó chỉ không nói dối rằng timeout đã giải quyết xong.

Sau `cancel-requested` cũng vậy: chỉ xác nhận hủy từ nguồn có thẩm quyền mới cho phép ghi “Đã hủy”. Một tác vụ không thể hủy ở giai đoạn cuối cần thông tin rõ, không chỉ vô hiệu hóa nút không lời giải thích.

## 8. Nối với renderer và engine

### 8.1. Bảng nối dữ liệu với thành phần

| Dữ liệu từ model | Việc của renderer/adapter | Không nên làm |
|---|---|---|
| `progress.ratio = null` | Nhãn chờ, tiến trình chưa xác định | Đặt value 0 rồi gọi đó là chưa biết |
| `progress.percent` | Vẽ phần trăm của giai đoạn có nhãn | Dùng nó tự quyết định tác vụ thành công |
| `progress.complete` | Chuyển trạng thái kết thúc theo authority | Chờ animation kết thúc để quyết định dữ liệu |
| `banners` | Dựng danh sách vấn đề hiện hành và đường xử lý | Tự xóa sau TTL toast |
| `toast` | Vẽ tối đa một mục tạm, không tự giành focus | Ghi score khi toast bắt đầu/kết thúc |
| `motion = none` | Bỏ chuyển động trang trí, giữ ngữ nghĩa | Xóa luôn nhãn đang xử lý |
| `project(token) = null` | Hủy cập nhật cho view không còn hợp lệ | Tìm view mới rồi áp callback cũ vào |

Trong Godot 4.5, `ProgressBar` có thuộc tính `indeterminate` cho trạng thái không có tỷ lệ xác định; khi dùng chế độ đó thanh không trình bày số fill như một phần trăm đo được. Hãy đặt `min_value`, `max_value`, `value` theo cùng đơn vị, và giữ nhãn giai đoạn ở thành phần văn bản riêng nếu cần. [Godot 4.5: ProgressBar](https://docs.godotengine.org/en/4.5/classes/class_progressbar.html)

Tên node và thuộc tính không thay thế hợp đồng dữ liệu. Một thanh có `max = 100` vẫn có thể nói sai nếu lấy số từ thời gian hiệu ứng thay vì công việc.

### 8.2. Khi trình bày trên web

Ví dụ markup sau chỉ minh họa ngữ nghĩa, không phải ứng dụng chạy đầy đủ:

```html
<section aria-labelledby="check-heading">
  <h2 id="check-heading">Kiểm tra hạt giống</h2>
  <label for="check-progress">Tiến trình kiểm tra khay</label>
  <progress id="check-progress" max="4" value="2">2/4</progress>
  <p id="check-stage">Đã kiểm tra 2/4 khay; đang xử lý.</p>
</section>

<p id="feedback-status" role="status" aria-atomic="true"></p>
```

Khi biết `done = 2`, `total = 4`, đặt số đo đúng và cập nhật nhãn đi kèm. Khi chưa biết tổng, bỏ thuộc tính `value`, không đặt chuỗi “unknown” vào nó. Có thể dùng nhãn chờ tĩnh thay chuyển động trang trí. Khi hoàn tất, thông báo kết thúc bằng văn bản thay vì chỉ xóa spinner.

Vùng `feedback-status` dành cho thông báo chọn lọc, không phải bản sao live của toàn bộ cây HUD. Không ghi vào đó ở mỗi frame. Phải kiểm tra cách trình duyệt/công nghệ hỗ trợ thực sự công bố nội dung; thêm role không tạo ra bảo đảm đã nghe được.

Nếu dùng node canvas hoặc UI native, thông tin có thể cần đi qua accessibility API của nền tảng chứ không có DOM. Nội dung và thứ tự cần giữ tương đương về nghĩa, không sao chép mù các thuộc tính web vào engine.

### 8.3. Chữ, bố cục và chuyển động

- Kiểm tra văn bản tiếng Việt có dấu trong đúng font, mức phóng chữ, độ phân giải xuất bản và vùng an toàn.
- Cho phép dòng nhãn xuống hàng mà không che nút hủy hoặc số liệu quan trọng.
- Không đặt cả số đo, nhãn giai đoạn và phần trăm cùng một hàng hẹp rồi cắt bỏ phần giải thích.
- Không dùng flash/phóng lớn liên tiếp làm cue bắt buộc. Giảm chuyển động giữ được nhãn, trạng thái và đường xử lý.
- Một toast không được buộc người chơi nhả điều khiển chỉ để đọc hoặc đóng nó, trừ khi thiết kế thực sự là tương tác có thể focus và đã tính tới việc đó.

Hướng dẫn W3C về chuyển động từ tương tác nêu khả năng tắt chuyển động không thiết yếu. Áp dụng cho trò chơi cần xét cả phần gameplay thiết yếu và phần UI trang trí, không xem mọi chuyển động đều cùng một loại. [W3C: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)

Đây là các mục cần kiểm tra, không phải kết quả kiểm tra của bài. Chạy JavaScript trong terminal chưa kiểm chứng font, độ tương phản, hỗ trợ đọc hay mức thoải mái của người chơi.

### 8.4. Công việc nền, pause và mất focus cửa sổ

Nếu gameplay pause nhưng tác vụ nền vẫn tiếp tục, lớp hiển thị cần phân biệt hai đồng hồ. Khi quay lại, lấy state mới nhất rồi dựng lại; không phát hàng trăm bước tiến trình từ lúc cửa sổ ẩn.

Nếu hệ điều hành suspend ứng dụng, đồng hồ thực tế có thể có hợp đồng khác nhau. Adapter phải chọn nguồn thời gian và cách tái đồng bộ sau suspend. Trong ví dụ, `tick` không cần chạy từng mili giây: gọi muộn sẽ loại các toast đã hết hạn và không chạy lại từng khung hình cũ.

Một spinner còn chuyển động chỉ chứng minh renderer đang cập nhật, không chứng minh worker nền còn tiến triển. Để chẩn đoán treo, cần heartbeat/tiến độ có ý nghĩa từ công việc, deadline có hợp đồng và đường hủy/phục hồi.

## 9. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa hoặc phép kiểm tra |
|---|---|---|
| Bấm nút là nghe âm nhận thưởng nhưng request bị từ chối | Trộn phản hồi đầu vào với kết quả gameplay | Tách cue “đã nhận thao tác” khỏi sự kiện kết quả có ID |
| Thanh lên 100% rồi đứng lâu mà ghi “Xong” | Đếm xong một stage nhưng còn xác nhận | Hiện nhãn stage và trạng thái tác vụ riêng |
| Thanh đứng 99% giả dù mọi số đo đã đủ | Tự cap để che thiếu hợp đồng cuối | Hiện “4/4, đang xác nhận” hoặc bỏ phần trăm toàn tác vụ |
| Chưa biết tổng nhưng nhãn là 0% | Dùng 0 làm sentinel | Dùng `null` và đường render chưa xác định |
| Tổng tăng nhưng UI không cho phần trăm giảm | Lấy max với giá trị cũ bất kể dữ liệu | Khóa tập công việc, đổi stage hoặc giải thích thay đổi tổng |
| Hai lần nhận event làm tăng hai điểm | UI xử lý reward thay nguồn luật chơi | Chiếu giá trị tuyệt đối theo revision; giữ ID sự kiện |
| Mở lại HUD là hiện lại hàng loạt chúc mừng | Reset cursor theo tuổi view | Service sống theo phiên; baseline không replay |
| Màn cũ hiện lỗi trong cảnh mới | Callback chỉ biết tên node | Kiểm tra lượt cảnh, attempt và binding token phù hợp |
| Thông báo quan trọng bị chôn trong hàng chờ | Tất cả cùng một kênh transient | Giữ vấn đề hiện hành trong banner/nhật ký có thể truy cập |
| Toast liên tục đổi trước khi đọc xong | Preempt mọi mục khi có priority mới | Chính sách không cắt ngang hoặc chỉ ngắt cho nghĩa thực sự khẩn |
| Narration đọc lại mỗi frame | Mọi giá trị render đều phát live | Phát các thay đổi ngữ nghĩa có chọn lọc; kiểm tra tần suất |
| Tắt âm là không biết thao tác đã thành công | Cue thành công chỉ có âm | Thêm nhãn/biểu tượng và kênh phù hợp khác |
| Timeout tự tạo yêu cầu thứ hai | Xem không có phản hồi là thất bại chắc chắn | Trạng thái chưa rõ; đối soát theo request ID |
| Nhấn Hủy là ghi “Đã hủy” trong khi điểm vẫn tăng | Hủy được xem là kết quả tại chỗ | Chờ xác nhận; quy định giai đoạn không thể hủy |
| Queue hoặc tập ID tăng mãi | Không có ngân sách và phạm vi giữ state | Cap, cursor/sequence hoặc kho có retention được định nghĩa |
| Một payload lỗi vẫn làm điểm đổi | Gán từng field trước khi validate xong | Validate/copy toàn gói rồi thay state nguyên tử |

Khi sửa lỗi, ghi lại trace nhỏ: scene, revision, request/job identity, cursor, state trước/sau và quyết định admission. Không cần log toàn bộ nội dung người chơi hoặc dữ liệu nhạy cảm. Chẩn đoán nên đủ truy dấu mà vẫn có giới hạn và tắt được ở bản phát hành.

## 10. Bài thực hành

Mỗi bài độc lập; không sử dụng state cuối của chương trình chính cho bài sau. Các mốc mili giây đều là đồng hồ UI đơn điệu.

### Bài 1: Chọn lời phản hồi đúng cho một yêu cầu

Một nút kiểm tra khay có các quan sát sau:

1. Tại 0 ms, nhận đầu vào nhấn.
2. Tại 10 ms, ứng dụng tạo request `garden-a:request:4`.
3. Tại 100 ms, nguồn báo đang kiểm tra 6/12 khay.
4. Tại 700 ms, nguồn báo đã kiểm tra đủ 12/12, còn chờ xác nhận kết quả.
5. Tại 900 ms, nguồn xác nhận từ chối vì danh tính khay đã thay đổi.

Hãy viết nhãn cho từng mốc, xác định mốc nào được phát âm nhận thưởng và mốc nào được bật lại thao tác. Nêu điều kiện để hủy/phục hồi không dựa vào màu thanh.

Đầu ra cần có: bảng năm mốc và một giải thích ngắn về sự khác nhau giữa `percent` của giai đoạn và kết quả toàn tác vụ.

### Bài 2: Tính phạm vi tiến trình khi một phần chưa biết

Ba phần công việc có trọng số 0,25; 0,50; 0,25, tổng bằng 1. Phần đầu đã xong; phần thứ hai xong 6/12 đơn vị; phần cuối chưa biết tiến trình nhưng được bảo đảm nằm trong [0, 1].

Tính:

- Phần trăm chính xác của riêng phần thứ hai.
- Cận dưới và cận trên của tiến trình tổng theo trọng số.
- Có thể công bố một giá trị chính xác cho tiến trình tổng không?
- Có thể suy ra thời gian còn lại từ các dữ kiện này không?

Giả định mô hình trọng số là hợp đồng của bài tập, không phải số liệu hiệu năng thật.

### Bài 3: Truy vết hàng chờ ưu tiên

Tạo `Feedback("garden-1")` mặc định, bind một view và baseline bằng `packet(0)` ở 0 ms: score 0, job null, banners rỗng, noticeCursor 0, notice null. Các notice có ID `notice-1` tới `notice-4`, cursor và revision đều bằng số thứ tự tương ứng; score giữ 0, job null, banners rỗng.

| Notice | Lúc nhận | Priority |
|---|---:|---:|
| 1 | 1000 ms | 1 |
| 2 | 1100 ms | 1 |
| 3 | 1200 ms | 2 |
| 4 | 1300 ms | 3 |

Hãy xác định active, waiting và dropped sau notice 4; sau đó gọi tick lần lượt ở 3000, 5000 và 7000 ms. Tại mỗi mốc ghi ID active và thời điểm nó kết thúc. Không giả sử có tick trung gian hoặc thay đổi bất kỳ preference nào.

### Bài 4: Đóng HUD, nhận state rồi chuyển cảnh

Tạo service `garden-1`, bind và baseline ở 0 ms với revision 10, score 11, noticeCursor 7, notice số 7. Sau đó:

1. Unbind.
2. Nhận revision 11, score 12, noticeCursor 8, notice số 8 lúc 10 ms.
3. Bind lại view.
4. Switch sang scene `garden-2`, bind view mới, baseline revision 0, score 0, cursor 0 lúc 20 ms.
5. Callback scene `garden-1`, revision 99 tới lúc 21 ms.

Các job đều null và banners rỗng. Mỗi notice có priority 2 và ID ổn định. Hãy ghi score/toast sau baseline, sau bước 3 và sau bước 5; xác định token view cũ còn dùng được không.

### Bài 5: Biên nhận quá hạn

Tạo `Receipt("garden-1", 3000)`, gọi start lúc 100 ms và giữ ID trả về. Gọi tick ở 3099 và 3100 ms. Thử start lần nữa tại 3100 ms; tiếp theo settle một ID sai thành confirmed, rồi settle ID ban đầu thành confirmed.

Hãy xác định state và giá trị trả về từng thao tác. Đề xuất một lời thông báo ngắn tại 3100 ms không tự suy ra thành công hoặc thất bại. Nêu một điều mà lớp Receipt không bảo đảm cho nghiệp vụ.

### Bài 6: Đặc tả renderer và kiểm tra trên bản chạy thật

Bạn có ba projection riêng biệt:

- A: đang tìm danh sách khay, `ratio = null`, `complete = false`.
- B: đã kiểm tra 4/4 khay, `percent = 100`, `complete = false`, đang chờ xác nhận.
- C: `complete = true`, tổng điểm 1; thông báo “Đã ghi 1 điểm: hạt giống đã được kiểm tra”.
- Ngoài ra có banner còn tồn tại: “Chưa lưu cài đặt. Mở Tùy chọn để thử lại.”

Thiết kế một bảng ánh xạ hình vẽ, nhãn, cue không chỉ màu/âm, thông báo cho công nghệ hỗ trợ và hành vi khi tắt chuyển động. Viết ít nhất sáu phép kiểm tra thực tế cho font tiếng Việt, phóng chữ, vùng hẹp, focus, tắt âm và thời gian đọc.

Đây là bài đặc tả và kiểm tra thủ công; không được ghi “đã đạt accessibility” chỉ vì dữ liệu projection hợp lệ.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài tập</summary>

**Bài 1.** Một lời giải: 0 ms có hiệu ứng nhấn tại nút; 10 ms ghi “Đã nhận yêu cầu kiểm tra”; 100 ms ghi “Kiểm tra khay: 6/12”; 700 ms ghi “12/12 khay; đang xác nhận kết quả”; 900 ms ghi “Chưa thực hiện được: khay đã thay đổi. Chọn lại khay để thử”. Không mốc nào trong đề được phát cue nhận thưởng vì không có kết quả thưởng đã xác nhận. Có thể bỏ khóa pending sau khi nhận kết quả từ chối đúng request, nhưng điều kiện bật thao tác còn phải được đánh giá lại theo state hiện hành. Không tự bật lại chỉ vì thanh đủ 12/12.

**Bài 2.** Phần thứ hai đạt 50%. Phần đóng góp chắc chắn là `0,25 × 1 + 0,50 × 0,5 = 0,50`. Phần cuối có thể đóng góp từ 0 tới 0,25, nên tổng thuộc [50%, 75%]. Chưa có một giá trị chính xác. Có thể hiển thị “Phần 2: 6/12; đang xử lý phần cuối”, hoặc phạm vi nếu người chơi thật sự cần và hiểu mô hình. Không có dữ liệu tốc độ/chi phí để suy ra ETA.

**Bài 3.** Sau notice 4: active là 1, kết thúc ở 3000 ms; waiting theo ưu tiên là [4, 3]; notice 2 bị bỏ, dropped bằng 1. Ở 3000 ms chọn notice 4, kết thúc 5000 ms. Ở 5000 ms chọn notice 3, kết thúc 7000 ms. Freshness của notice 3 là tới 7200 ms nhưng thời gian hiển thị tối đa từ lúc chọn là 2000 ms, nên kết thúc ở 7000 ms. Ở 7000 ms active null, waiting rỗng. Không có hiệu ứng tới điểm vì score luôn 0.

**Bài 4.** Baseline hiển thị score 11 và không phát toast 7. Khi HUD ẩn, service vẫn nhận score 12 và cursor 8; mở lại hiển thị 12, không phát toast 8. Sau đổi cảnh, baseline mới hiển thị 0 và không có toast; callback cảnh cũ bị bỏ. Mọi token view cũ bị vô hiệu qua unbind/switch/bind, dù tên node hoặc màn hình có giống trước.

**Bài 5.** Deadline là 3100 ms. Ở 3099 vẫn pending; ở 3100 thành unknown. Start mới trả null. Settle ID sai trả false; settle ID gốc trả true và state chuyển confirmed. Lời nhãn có thể là “Chưa nhận được kết quả kiểm tra. Đang đối soát yêu cầu cũ.” Chỉ ghi “đang đối soát” nếu adapter thực sự làm việc đó; nếu chưa triển khai, dùng “Chưa nhận được kết quả kiểm tra” và cung cấp đường kiểm tra trạng thái phù hợp. Receipt không bảo đảm request đã tới backend, không xử lý tác dụng đúng một lần và không lưu bền qua khởi động lại.

**Bài 6.** A dùng nhãn chưa biết tổng, không phần trăm bịa; B ghi 4/4 của giai đoạn nhưng vẫn “đang xác nhận”, không thưởng; C dựng tổng điểm 1 và cue xác nhận có ngữ cảnh. Banner giữ lại cho tới state giải quyết; không biến mất theo toast hay khi tắt optional notices. Ở reduced motion, giữ văn bản và trạng thái tĩnh, không cần quay/trượt/phóng.


Một bảng đặc tả tối thiểu cho sáu yêu cầu đầu ra của bài 6:

| Projection | Hình/nhãn trung thực | Cue bổ sung và công bố | Khi giảm chuyển động |
|---|---|---|---|
| A: chưa biết tổng | Nhãn “Đang tìm danh sách khay”; không số phần trăm | Biểu tượng có nhãn; công bố bắt đầu một lần khi có đổi nghĩa | Dùng nhãn và biểu tượng tĩnh thay spinner |
| B: 4/4, chưa complete | Thanh của giai đoạn đầy và chữ “4/4; đang xác nhận” | Không cue nhận thưởng; không đọc lại 100% mỗi frame | Giữ số đo và nhãn tĩnh |
| C: đã confirmed | HUD lấy tổng điểm 1 từ state và câu xác nhận có ngữ cảnh | Chữ/biểu tượng cùng cue âm tùy chọn; thông báo chọn lọc không giành focus | Bỏ trượt/phóng nhưng giữ thông báo tĩnh đúng thời gian đọc đã chọn |
| Banner chưa lưu | Nhãn lỗi còn hiện và đường mở Tùy chọn có thể điều hướng | Không chỉ màu/âm; có thể tìm lại và focus điều khiển xử lý | Giữ nguyên lỗi và đường xử lý, không phụ thuộc animation |

Bảng này là đặc tả đầu ra, không phải kết quả đã chạy trên thiết bị. Với lỗi cần thao tác, thông báo công nghệ hỗ trợ không thay thế nút hoặc đường điều hướng thực.

Các phép kiểm tra cần được thực thi và ghi kết quả, chẳng hạn: đúng dấu “Đã”, “điểm”, “hạt giống” trong font xuất bản; phóng chữ vẫn thấy nút hủy; màn hình hẹp xuống dòng không đè số; toast không giành focus khỏi nút đang dùng; tắt âm vẫn nhận biết thành công và lỗi; không phân biệt màu vẫn hiểu nhãn; công nghệ hỗ trợ công bố thông báo có chọn lọc thay vì mỗi frame; tăng thời gian đọc không làm tác vụ chạy lại. Nêu nền tảng, build, thiết bị, preference và quan sát thực tế, không chỉ đánh dấu “PASS” chung.

</details>

## 11. Câu hỏi tự kiểm tra

1. Một spinner vẫn quay có chứng minh công việc nền không bị treo không?
2. Tại sao 100% số khay chưa chắc là trạng thái tác vụ thành công?
3. Vì sao timeout của Receipt chuyển sang unknown thay vì rejected?
4. Tại sao service giữ cursor lâu hơn tuổi của HUD?
5. Khi notice bị bỏ do cap, điều gì vẫn phải đúng với score và banner?
6. Cursor bảo đảm đã đọc một lần hay chỉ hỗ trợ kiểm soát phát lại theo giao thức?
7. Tại sao một toast priority 3 không tự đồng nghĩa với assertive live region?
8. Những gì còn phải kiểm tra ngoài bộ test JavaScript?

<details>
<summary>Gợi ý trả lời các câu hỏi tự kiểm tra</summary>

1. Không. Spinner thuộc renderer; cần số đo hoặc trạng thái có nghĩa từ công việc và cơ chế đối soát/khôi phục.
2. Mẫu số chỉ mô tả giai đoạn được đếm. Toàn tác vụ còn có thể cần xác nhận, lưu, giải mã hoặc gắn vào cảnh. Dùng trạng thái authoritative riêng.
3. Thiếu phản hồi không xác định liệu yêu cầu chưa tới hay kết quả đã được ghi. Tự kết luận thất bại có thể dẫn tới thử lại sai.
4. Để mở lại view không làm sự kiện cũ trông như mới. State/cursor thuộc phiên; view chỉ giữ token binding và thành phần vẽ.
5. Score vẫn chiếu đúng giá trị đã xác nhận; lỗi hiện hành vẫn có kênh bền. Queue hiệu ứng không được là nơi duy nhất giữ kết quả.
6. Chỉ kiểm soát phát lại theo thứ tự nguồn trong phạm vi model. Mất toast, HUD ẩn, suspend hoặc khả năng chú ý của người chơi đều nằm ngoài bảo đảm đã đọc.
7. Priority hàng chờ là quyết định nội bộ; assertive có thể ngắt công nghệ hỗ trợ. Xét nghĩa khẩn thực sự và kiểm tra trải nghiệm thay vì ánh xạ máy móc.
8. Bản chạy thật của engine/UI, bố cục/font, thiết bị điều khiển, công nghệ hỗ trợ, âm thanh, thời gian đọc, suspend, tải thật và người dùng đa dạng. Test tổng hợp chưa xác minh các mục này.

</details>

## 12. Quy trình áp dụng vào một tính năng thật

1. **Viết bảng trạng thái trước hình vẽ.** Đặt tên cho pending, running, cancel requested, terminal và unknown; xác định nguồn được quyền chốt từng chuyển tiếp.
2. **Chốt đại lượng đo.** Ghi đơn vị, cách biết tổng, điều kiện đổi giai đoạn và liệu phần trăm có áp dụng cho toàn tác vụ không.
3. **Chia state và notice.** Số liệu/lỗi phải dựng lại được; hiệu ứng phụ phải có cap, TTL và quy tắc khi view đóng.
4. **Chốt identity.** Scene/run, revision, job/attempt và request cần đủ để không áp callback cũ vào công việc mới.
5. **Xác định cái gì phải đọc lại được.** Vấn đề bắt buộc hành động cần banner, màn trạng thái hoặc nhật ký; đừng chỉ tăng priority.
6. **Dựng renderer từ projection.** Tách nội suy hình ảnh khỏi state; chỉ báo completion theo dữ liệu có thẩm quyền.
7. **Viết trace kiểm thử nhỏ.** Thành công, từ chối, timeout rồi kết quả muộn, bản sao, out-of-order, rebind, đổi cảnh và lỗi payload.
8. **Kiểm tra preference.** Tắt âm, tắt toast phụ, giảm chuyển động, tăng chữ và thời gian đọc không được làm mất thông tin cần thiết.
9. **Thử trên nền tảng xuất bản.** Ghi nhận font/layout, đầu vào, accessibility bridge và suspend bằng build thật.
10. **Đo việc người chơi hiểu được.** Quan sát họ có biết đang chờ gì, có thể làm gì tiếp theo và có nhầm chuẩn bị với thành công không.

Không chuyển một phép kiểm tra “logic đúng” thành lời khẳng định “người chơi sẽ hiểu”. Cả hai cần bằng chứng riêng.

## 13. Checklist nghiệm thu

- [ ] Phân biệt được ít nhất bốn nhãn: đầu vào được nhận, đang xử lý, đủ đơn vị của stage và kết quả đã xác nhận; không phát cue thưởng từ nhấn nút.
- [ ] Mỗi tỷ lệ ghi đúng đơn vị và tổng; unknown dùng giá trị riêng, không giả 0% hoặc cap giả ở 99%.
- [ ] Kiểm thử `percent = 100`, `complete = false`: nhãn vẫn nói đang xác nhận, không tự chốt tác vụ.
- [ ] Bản sao revision/cursor và rebind không cộng điểm hoặc phát lại notice; HUD dựng score tuyệt đối từ state.
- [ ] Gói sai progress, cursor lùi hoặc banner trùng bị chặn trước mọi thay đổi state/clock/queue; callback cảnh cũ không áp vào cảnh mới.
- [ ] Queue giữ cap, thứ tự ưu tiên/hòa và hai biên TTL đã định nghĩa; bỏ toast không làm mất score hoặc banner.
- [ ] Banner chỉ biến mất khi state xác nhận vấn đề được giải quyết, không theo TTL hoặc preference tắt notice phụ.
- [ ] Receipt ở đúng deadline chuyển unknown; start mới bị chặn và kết quả muộn phải khớp request ID, không hứa tác dụng đúng một lần.
- [ ] Dùng đồng hồ UI phù hợp khi pause/suspend; khi quay lại lấy state mới, không replay hàng loạt thông báo lịch sử.
- [ ] Trên bản chạy đích, ghi kết quả kiểm tra chữ tiếng Việt, phóng chữ/vùng hẹp, nút hủy và focus: toast không che hoặc giành quyền điều khiển trái hợp đồng.
- [ ] Kiểm tra khi tắt âm, không dựa màu và giảm chuyển động: vẫn phân biệt chờ/thành công/lỗi và tìm được đường xử lý; narration không lặp mỗi frame.
- [ ] Báo cáo tách rõ PASS logic tổng hợp khỏi kiểm tra renderer, công nghệ hỗ trợ, thiết bị và người chơi; không tự kết luận đạt accessibility từ JavaScript.

## 14. Tài liệu tham khảo

Các nguồn được đối chiếu khi soạn bài. Số liệu nhà kính, thời lượng 2000/6000 ms, cap hàng chờ và chương trình JavaScript là mô hình học tập tự xây dựng, không phải khuyến nghị thời gian phổ quát hay benchmark của các nguồn.

1. [WHATWG: HTML, the progress element](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element). Ngữ nghĩa `value`, `max` và tiến trình chưa xác định trong HTML.
2. [W3C: WAI-ARIA 1.2, progressbar](https://www.w3.org/TR/wai-aria-1.2/#progressbar). Vai trò và trạng thái truy cập của thanh tiến trình trên web; không xem ARIA là triển khai renderer cho engine.
3. [W3C APG: Meter Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/meter/). Phân biệt một mức hiện hành trong khoảng với mức hoàn thành tác vụ.
4. [W3C: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Truyền thay đổi trạng thái mà không cần chuyển focus; lưu ý về số lượng thông báo.
5. [W3C APG: Alert Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/alert/). Đối chiếu vai trò thông báo quan trọng và lưu ý khi làm thông báo tự biến mất; không dùng alert như modal có tương tác.
6. [Godot 4.5: ProgressBar](https://docs.godotengine.org/en/4.5/classes/class_progressbar.html). Thành phần thanh tiến trình và chế độ `indeterminate`; dùng tài liệu khớp phiên bản engine.
7. [Xbox XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues). Thiết kế thông tin có cue bổ sung, không chỉ dựa vào một kênh.
8. [W3C: Understanding Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html). Bối cảnh giảm chuyển động không thiết yếu do tương tác. Đây là hướng dẫn cần đọc đúng phạm vi, không phải chứng nhận cho trò chơi của bạn.

