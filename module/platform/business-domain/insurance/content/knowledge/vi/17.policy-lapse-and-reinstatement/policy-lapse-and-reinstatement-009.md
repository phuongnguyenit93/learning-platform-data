# Bài tập khôi phục có tiền thu trước nhưng quyết định chấp thuận sau

> **Trọng tâm:** Tiền khách hàng nộp để đề nghị khôi phục là một dòng bằng chứng và một nguồn tiền cần quản lý, không tự thay thế quyết định khôi phục. Bài tập yêu cầu BA bảo hiểm giải thích riêng tiền đã vào đâu, điều kiện nào đã hoàn tất, phần bảo vệ nào bắt đầu lại và phiên bản nào được dùng khi giải quyết từng sự kiện.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tái dựng một hồ sơ khôi phục từ dữ liệu thu phí, thẩm định, chấp thuận và xác nhận hợp đồng mà không gộp các mốc thành ngày nộp tiền.
2. Phân biệt vai trò của bên mua, người được bảo hiểm, người thụ hưởng và người thực tế chuyển tiền trong quá trình xử lý.
3. Tính phần tiền đủ để thực hiện phương án cuối cùng, phần còn thiếu và phần được phép hoàn theo từng nguồn.
4. Lập lịch hiệu lực riêng cho sản phẩm chính, bổ trợ, khoảng gián đoạn và thời gian chờ của từng quyền lợi.
5. Giải quyết hồ sơ đến trước quyết định, hồ sơ bổ sung và bản ghi nhập trùng theo phiên bản áp dụng tại sự kiện.
6. Kiểm soát khấu trừ, đồng chi trả, trần mỗi sự kiện và hạn mức năm dùng chung mà không khấu trừ hai lần.
7. Viết kết quả bàn giao và tiêu chí nghiệm thu giúp các nhóm thu phí, hợp đồng và quyền lợi làm việc trên cùng một căn cứ.

## 1. Phạm vi và cách làm bài

Đây là bài tập tổng hợp về **khôi phục một hợp đồng đã mất hiệu lực**, không phải bài tập phát hành mới, tái tục hoặc đính chính một quyết định mất hiệu lực sai. Người học cần sử dụng đồng thời lịch sử bảo vệ và lịch sử dòng tiền, nhưng không được lấy kết quả ở sổ này để tự suy ra kết quả ở sổ kia.

Ca học tập dưới đây là giả lập hoàn toàn. Tên người, mã hợp đồng, ngày giờ, mức phí, điều kiện chờ, quyền lợi và phương pháp giữ hạn mức đều được đặt riêng để có thể giải và kiểm tra. Chúng không phải điều khoản của các doanh nghiệp được dẫn nguồn, cũng không phải hướng dẫn xử lý một hợp đồng khách hàng thực tế.

Không cần thiết kế cơ sở dữ liệu kỹ thuật hoặc viết chương trình tính phí. Đầu ra mong đợi là các bảng quyết định nghiệp vụ, phép đối chiếu và thông điệp bàn giao mà người thẩm định, nhân viên thu phí, quản lý hợp đồng và chuyên viên quyền lợi đều đọc được.

Bài có một ca xuyên suốt và ba nhánh ngoại lệ độc lập. Khi chuyển sang một nhánh, chỉ thay dữ kiện mà nhánh đó nói rõ; không cộng tiền, sự kiện hoặc kết quả của các nhánh với nhau.

### 1.1. Hồ sơ nào phải tách khỏi ca khôi phục?

| Tình huống | Hướng phân loại | Không được làm tắt |
|---|---|---|
| Tiền đúng hạn đã có nhưng doanh nghiệp ghi nhận muộn, quyết định mất hiệu lực có thể sai | Điều tra và đính chính căn cứ trước | Ép khách xin khôi phục để che sai lệch dữ liệu |
| Hợp đồng thật sự mất hiệu lực, khách đề nghị bảo vệ trở lại | Khôi phục theo điều kiện áp dụng | Lấy ngày nhận tiền làm ngày bảo vệ mặc định |
| Kỳ bảo hiểm năm cũ kết thúc và cần kỳ mới | Xem cơ chế tái tục | Dùng thời hạn khôi phục thay thời hạn tái tục |
| Đề nghị mua thêm một quyền lợi chưa từng được bảo hiểm | Bổ sung quyền lợi theo quy tắc riêng | Gắn vào quyết định khôi phục rồi cho rằng không cần chấp thuận |
| Chỉ yêu cầu báo số tiền cần nộp | Báo giá hoặc hướng dẫn thủ tục | Tự mở hiệu lực hoặc tự ghi nhận khách chấp nhận phương án |

## 2. Căn cứ: đủ tiền là một điều kiện, không phải toàn bộ quyết định

Trong quy định về đóng phí nhân thọ, khoản 3 Điều 37 cho phép các bên thỏa thuận khôi phục trong hai năm từ khi hợp đồng bị chấm dứt theo căn cứ được dẫn chiếu và bên mua đã đóng phí còn thiếu. Điều này không biến chứng từ thu thành chấp thuận tự động. Cần đọc đúng luật và điều khoản áp dụng cho hợp đồng. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 37(3)](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21).

Hai ví dụ sản phẩm cho thấy vì sao phải giữ các cổng quyết định riêng:

- **SUN–Sống Chủ Động, Điều 10.1–10.2:** có điều kiện yêu cầu, điều kiện tham gia và tiền cần đóng; hiệu lực khôi phục gắn với xác nhận chấp thuận bằng văn bản, cùng điều kiện cả bên mua và người được bảo hiểm còn sống tại thời điểm chấp thuận. Tài liệu cũng phân biệt sự kiện trong khoảng mất hiệu lực. Đây là quy tắc của sản phẩm đó, không phải mốc mặc định của ca giả lập. [Quy tắc sản phẩm, Điều 10](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/sun-song-chu-dong-quy-tac-dieu-khoan.pdf#page=11).
- **Manulife Xanh Tương Lai — phiên bản phí ổn định, Điều 22.2 và phần định nghĩa:** phân biệt phạm vi khôi phục sản phẩm chính với toàn bộ hợp đồng; ngày khôi phục được ghi nhận trong xác nhận thay đổi khi được chấp thuận. Những khoản cần nộp còn phụ thuộc phạm vi và giai đoạn hợp đồng. [Điều 22.2](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-tuong-lai-phi-on-dinh/quy_tac_dieu_kien_dieu_khoan_san_pham.pdf#page=15), [phần định nghĩa](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-tuong-lai-phi-on-dinh/quy_tac_dieu_kien_dieu_khoan_san_pham.pdf#page=25).

Trong bài tập, mọi kết luận tính toán phải xuất phát từ **bộ quy tắc giả lập RST-177.2** được cung cấp ở mục 8. Không ghép điều kiện của một ví dụ sản phẩm vào nửa đầu ca rồi dùng điều kiện của ví dụ khác cho nửa sau.

Cũng không được coi việc nhận tiền trong một yêu cầu khôi phục là tự động mở một giai đoạn bảo hiểm tạm thời. Nếu có cơ chế bảo vệ trong lúc xem xét, phải có căn cứ riêng về đối tượng, phạm vi, thời hạn và điều kiện; ca này quy định rõ **không có cơ chế đó**.

## 3. Giữ đúng người và đúng quyền ở từng quyết định

Một người có thể cùng lúc giữ nhiều vai trò, nhưng vai trò không tự chuyển theo dòng tiền. Người chuyển khoản có thể giúp bên mua nộp tiền mà không có quyền trả lời câu hỏi sức khỏe hoặc đổi người thụ hưởng.

| Vai trò | Việc cần xác minh trong bài | Không tự suy ra |
|---|---|---|
| Bên mua bảo hiểm | Quyền đề nghị khôi phục, chấp nhận phương án và chỉ định xử lý tiền dư | Luôn là người được bảo hiểm |
| Người được bảo hiểm | Đúng người được đánh giá rủi ro, cung cấp thông tin liên quan và chịu tác động bảo vệ | Có quyền quyết định mọi cách sử dụng tiền hợp đồng |
| Người thụ hưởng | Quyền nhận theo loại quyền lợi và chỉ định hợp lệ | Được nhận tiền hoàn phí chỉ vì được chỉ định nhận quyền lợi tử vong |
| Người chuyển tiền | Nguồn thu, chủ thể chi tiền, căn cứ liên kết với yêu cầu | Đã chấp nhận mọi phản đề nghị mới |
| Bộ phận thẩm định | Kết luận rủi ro trong phạm vi thẩm quyền | Đã phát hành quyết định hợp đồng cuối cùng |
| Người có thẩm quyền chấp thuận khôi phục | Phạm vi, điều kiện, mốc áp dụng và căn cứ quyết định | Có thể đổi ngày thu tiền thật cho khớp quyết định |
| Nhóm quyền lợi | Sự kiện, phiên bản, chứng từ và số được chi | Dùng trạng thái hiện tại để xét mọi ngày quá khứ |

BA cần yêu cầu mỗi thông tin nhạy cảm có phạm vi người được nhận. Nhóm thu phí có thể cần biết phương án tiền đã chốt, không nhất thiết cần toàn bộ chi tiết bệnh án mà thẩm định đã sử dụng. Thông báo về yêu cầu bổ sung cho người được bảo hiểm cũng không được gửi cho người chuyển tiền chỉ vì số điện thoại đó có trong biên nhận.

Trong đầu ra, nên ghi riêng `người yêu cầu`, `người chấp nhận phương án`, `người được đánh giá`, `người nhận quyền lợi`, `người nhận hoàn tiền`. Không dùng một cột chung tên “khách hàng” cho cả năm chức năng.

## 4. Bốn vòng đời phải nối được nhưng không nhập làm một

### 4.1. Yêu cầu và thẩm định

Yêu cầu có thể đi từ tiếp nhận sang thiếu hồ sơ, đang thẩm định, có phản đề nghị, chờ khách chấp nhận và đủ điều kiện trình quyết định. Các trạng thái này mô tả tiến độ công việc, không tự mang nghĩa bảo vệ đã bắt đầu.

Kết luận “đề nghị chấp thuận” của người thẩm định khác với “chấp thuận cuối cùng” của người có thẩm quyền. Nếu còn điều kiện phải xác minh, phải viết cụ thể điều kiện đó, người chịu trách nhiệm và việc gì bị chặn. Không dùng nhãn “đã duyệt” cho cả hai.

### 4.2. Tiền và phân bổ

```text
Đã có ảnh chuyển tiền
    ≠ Tiền đã được doanh nghiệp xác minh nhận
    ≠ Đã liên kết đúng hợp đồng/yêu cầu
    ≠ Đã giữ nguồn cho phương án cuối
    ≠ Đã phân bổ hợp lệ
    ≠ Đã được phép mở bảo vệ
```

Khi phương án thay đổi, phải tính lại theo dòng nghĩa vụ. Không chỉ so tổng tiền nộp với tổng báo giá cũ. Một phần tiền có thể đã bị yêu cầu hoàn, bị ngân hàng thu hồi hoặc được dùng cho giao dịch khác nên không còn sẵn sàng tại điểm chốt.

### 4.3. Hiệu lực và phạm vi quyền lợi

Mỗi sản phẩm hoặc quyền lợi phải có khoảng hiệu lực. Sản phẩm chính có thể bắt đầu lại trước bổ trợ. Bổ trợ đã khôi phục còn có thể áp dụng chờ riêng với bệnh, trong khi tai nạn có cơ chế khác theo bộ quy tắc của bài.

Một quyết định được in sau không mặc nhiên dời ngày bảo vệ sang ngày in. Ngược lại, một ngày mong muốn được nhập trước không cho phép bảo vệ bắt đầu sớm hơn mốc có căn cứ. Cần lưu cả mốc áp dụng và mốc doanh nghiệp ghi nhận, biết hoặc sửa thông tin đó.

### 4.4. Quyền lợi và thanh toán

Hồ sơ quyền lợi có vòng đời tiếp nhận, kiểm tra phạm vi, xác minh, tính toán, phê duyệt, giữ hạn mức, phát lệnh và đối soát. “Được chi trả” trong một kết luận nghiệp vụ không đồng nghĩa người nhận đã có tiền trong tài khoản.

Việc một lệnh chi bị trả lại không làm sự kiện bảo hiểm biến mất. Việc một yêu cầu hoàn tiền dư của khôi phục chưa xong cũng không tự chặn quyền lợi khác đã đủ điều kiện. Những việc còn tồn cần được bàn giao rõ, không nhập vào một nút “đóng hợp đồng”.

## 5. Các mốc thời gian và phiên bản cần có

| Mốc | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| Mất hiệu lực | Kết thúc khoảng bảo vệ cũ theo căn cứ đã xác nhận | Dùng ngày chạy tác vụ thay mốc có hiệu lực |
| Nhận yêu cầu khôi phục | Mở thủ tục xem xét | Coi đã nhận là đã chấp thuận |
| Tiền được xác minh nhận | Dòng tiền thực tế có bằng chứng | Lấy ngày kế toán nhập bù làm ngày tiền thật về |
| Báo giá hoặc phương án | Bộ khoản cần nộp tại một phiên bản | Tiếp tục dùng tổng của phương án đã bị thay thế |
| Đủ hồ sơ và đáp ứng điều kiện tiền | Đủ một số cổng để trình quyết định | Gọi là ngày khôi phục nếu quy tắc không nói vậy |
| Chấp thuận cuối cùng | Quyết định đúng thẩm quyền và phạm vi | Nhầm với đề xuất thẩm định nội bộ |
| Bắt đầu bảo vệ lại | Mốc áp dụng riêng theo sản phẩm/quyền lợi | Dồn sản phẩm chính và bổ trợ vào một ngày |
| Kết thúc chờ | Ranh giới do quy tắc quyền lợi xác định | Lấy ngày bổ sung chứng từ hoặc ngày nhận hồ sơ làm mốc bệnh |
| Phát hành/giao nhận xác nhận | Bằng chứng văn bản và thông tin tới người liên quan | Ghi đè ngày hiệu lực bởi ngày in hoặc gửi email |

Tất cả ngày giờ của ca chính dùng **giờ Việt Nam, UTC+07:00**. Mốc có giờ được so sánh đến phút; mốc chỉ ghi ngày bắt đầu ở 00:00 khi quy tắc ca nói rõ. Các khoảng thời gian được mô tả dạng `[bắt đầu, kết thúc)`: gồm điểm bắt đầu nhưng không gồm điểm kết thúc.

Với hồ sơ quyền lợi, phải xác định **sự kiện được dùng theo quyền lợi** trước khi so mốc. Trong ca chính, quyền lợi sức khỏe dùng ngày giờ bắt đầu đợt điều trị được xác minh. Không tự thay bằng ngày có hóa đơn cuối, ngày xuất viện hay ngày nộp hồ sơ.

## 6. Luồng quyết định và những điểm không được bỏ qua

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu khôi phục"] --> B{"Đúng người, đúng phạm vi và còn điều kiện xem xét?"}
    B -- "Chưa" --> C["Bổ sung có mục tiêu hoặc trả kết quả có căn cứ"]
    B -- "Có" --> D["Xác minh tiền và hồ sơ, khóa phiên bản phương án"]
    D --> E{"Điều kiện tiền và thẩm định đã hoàn tất?"}
    E -- "Chưa" --> F["Theo dõi phần thiếu, chưa hứa bảo vệ"]
    F --> D
    E -- "Có" --> G["Trình chấp thuận cuối đúng thẩm quyền"]
    G --> H{"Quyết định cuối có chấp thuận?"}
    H -- "Không" --> I["Thông báo, xử lý tiền theo căn cứ riêng"]
    H -- "Có" --> J["Ghi lịch hiệu lực và thời gian chờ từng quyền lợi"]
    J --> K["Phân bổ tiền, phát hành xác nhận và bàn giao"]
    K --> L["Tiếp nhận sự kiện hoặc hồ sơ quyền lợi"]
    L --> M{"Phiên bản tại sự kiện và điều kiện khác đã đủ?"}
    M -- "Chưa hoặc không" --> N["Xác minh hoặc kết luận phần không thuộc phạm vi"]
    M -- "Đủ" --> O["Tính lũy kế, kiểm tra trùng và khả năng hạn mức"]
    O --> P["Phê duyệt, giữ hạn mức, thanh toán và đối soát"]
```

Luồng trên không phải lời hứa rằng mọi hồ sơ qua được bước chờ đều được phê duyệt. Tại nút kiểm tra quyền lợi vẫn phải xem đối tượng, phạm vi, loại trừ, chi phí hợp lệ, hồ sơ, hạn mức và thẩm quyền. Khi chỉ một phần chưa rõ, chỉ giữ phần cần xác minh; không mặc định chặn tất cả những quyền lợi độc lập đã đủ căn cứ.

### 6.1. Ma trận xử lý trước khi có quyết định cuối

| Quan sát | Việc được làm | Việc không được tự làm |
|---|---|---|
| Tiền đủ báo giá Q1, Q1 còn đang xem lại | Giữ nguồn có căn cứ, thông báo đang xử lý | Báo khôi phục theo Q1 |
| Q2 cao hơn Q1 | Tính phần thiếu trên Q2, gửi phương án rõ ràng | Thu lại toàn bộ tổng Q2 mà bỏ tiền đã nhận |
| Khách chấp nhận phản đề nghị nhưng tiền chưa đủ | Lưu chấp nhận, theo dõi phần thiếu | Ghi đã thỏa mọi điều kiện |
| Tiền đủ nhưng sức khỏe cần bổ sung | Tiếp tục xác minh, giữ rõ quyền xử lý nguồn | Coi tiền đã vào là bỏ qua thẩm định |
| Thẩm định đề nghị chấp thuận, còn chờ phê duyệt cuối | Trình quyết định và ghi phạm vi đề xuất | Gửi xác nhận bảo vệ cuối cùng |
| Sự kiện xảy ra khi đang xem xét | Mở hồ sơ, giữ bằng chứng và đánh giá theo lịch tại sự kiện | Dời ngày chấp thuận về trước để cho khớp sự kiện |
| Quyết định cuối chấp thuận một phần | Thực hiện đúng phần được chấp thuận; xử lý phần còn lại riêng | Mở mọi bổ trợ từ trạng thái hợp đồng tổng |

## 7. Bộ thông tin tối thiểu để bàn giao và kiểm tra lại

Một bộ hồ sơ giải được bài cần giữ tối thiểu sáu nhóm liên kết:

1. **Định danh và thẩm quyền:** hợp đồng, bên mua, từng người được bảo hiểm, người thụ hưởng theo quyền lợi, yêu cầu và người ký/chấp nhận phương án.
2. **Lịch sử bảo vệ:** phiên bản trước mất hiệu lực, căn cứ mất hiệu lực, phạm vi được khôi phục, phiên bản sau và các khoảng thời gian áp dụng.
3. **Phương án tiền:** Q1, Q2, dòng nghĩa vụ theo sản phẩm/kỳ, thời điểm thay thế và căn cứ không còn dùng Q1.
4. **Nguồn tiền:** mã khoản thu thật, bằng chứng, ngày nhận, số được dùng, số đang giữ, số đã phân bổ, số hoàn và trạng thái đối soát.
5. **Quyết định:** đề xuất, chấp thuận cuối, thẩm quyền, điều kiện còn tồn, mốc hiệu lực, xác nhận và bằng chứng giao nhận.
6. **Quyền lợi:** mã sự kiện, hồ sơ gốc/bổ sung, chứng từ định danh, phiên bản tại sự kiện, phần khấu trừ còn lại, trần và quỹ dùng chung.

Giữ một mã sự kiện ổn định khi khách bổ sung chứng từ cho cùng đợt điều trị. Phiên bản tính mới phải tham chiếu phiên bản cũ, số đã duyệt, số đã thanh toán và số đang giữ. Không tạo một “sự kiện khôi phục mới” chỉ vì nhân viên tiếp nhận hồ sơ bằng một kênh khác.

Có thể ghi một ảnh chụp quyết định để tái lập kết quả, nhưng ảnh chụp không có nghĩa đóng băng toàn bộ vận hành. Khi có bằng chứng mới, tạo lần đánh giá mới có liên kết, nêu ai thay đổi căn cứ nào và vì sao. Không sửa âm thầm ngày tiền nhận hoặc số tiền đã chi của quá khứ.

## 8. Đề bài ca xuyên suốt: tiền nhận trước, chấp thuận sau

### 8.1. Đối tượng và bộ quy tắc giả lập

| Dữ kiện | Giá trị dùng trong bài |
|---|---|
| Hợp đồng | `HD-177`, năm hạn mức sức khỏe từ 01/01/2026 00:00 đến trước 01/01/2027 00:00 |
| Bên mua | Bà An; có quyền yêu cầu khôi phục và chấp nhận phương án |
| Người được bảo hiểm | Ông Minh, áp dụng cho MAIN và HEALTH |
| Người thụ hưởng tử vong | Bà Mai; không có chỉ định mặc định nhận hoàn phí trong ca |
| Người chuyển ba khoản tiền | Bà An, từ tài khoản đã xác minh của chính bà |
| Mất hiệu lực hợp lệ | Cả MAIN và HEALTH từ 01/10/2026 00:00; không có tranh chấp về căn cứ này trong ca chính |
| MAIN trước gián đoạn | Số tiền bảo hiểm 800.000.000 đồng |
| HEALTH trước gián đoạn | Hạn mức năm 100.000.000; khấu trừ năm 2.000.000; đồng chi trả của khách 20%; trần mỗi sự kiện 40.000.000 |
| Tình trạng quỹ cũ | Đã thanh toán quyền lợi sức khỏe hợp lệ 30.000.000; đã đáp ứng khấu trừ năm 1.200.000; không còn giữ chỗ cũ |
| Bộ quy tắc xử lý | `RST-177.2`, `HL-177.2`; giả lập, không gán cho sản phẩm được dẫn nguồn |

Các quy tắc cố định của bài:

- Yêu cầu còn trong điều kiện được xem xét; bên mua và người được bảo hiểm đúng thẩm quyền, đáp ứng điều kiện cuối cùng được nêu trong hồ sơ.
- Không có bảo vệ trong khoảng mất hiệu lực và không có bảo vệ tạm thời chỉ vì đã nộp tiền.
- Báo giá không phải chấp thuận. Ý kiến thẩm định ngày 16/10 là đề xuất, không phải quyết định cuối.
- Khi Q2 thay Q1, mọi kiểm tra tiền tại điểm chốt dùng Q2. Các khoản đã nhận, còn khả dụng và đúng chỉ định vẫn được dùng, không bắt khách nộp lại cùng số tiền.
- Quyết định cuối được phép ghi lịch MAIN và HEALTH khác nhau. Chính lịch được chấp thuận này quyết định ca, không phải ngày in xác nhận.
- Không hồi tố bảo vệ vào khoảng gián đoạn; khoản 6 triệu thuộc phí cũ hợp lệ cần hoàn tất trước khôi phục, không mua bảo vệ cho thời gian gián đoạn.
- HEALTH khôi phục không tạo năm hạn mức mới. Khấu trừ và quyền lợi đã sử dụng trong năm 2026 tiếp tục được tính.
- Với một sự kiện HEALTH đủ phạm vi: lấy chi phí hợp lệ lũy kế trừ phần khấu trừ năm còn thiếu trước sự kiện, không thấp hơn 0; doanh nghiệp chịu 80% phần còn lại, rồi áp trần mỗi sự kiện và hạn mức năm còn dùng. Phần bổ sung dùng lại cùng phép tính lũy kế, không trừ khấu trừ lần thứ hai.
- HEALTH có chờ 30 ngày đúng từ 21/10/2026 00:00 đối với bệnh; không có chờ này đối với tai nạn đã xác minh sau mốc HEALTH hiệu lực. Các điều kiện khác vẫn phải đạt.
- Mốc hết 30 ngày là 20/11/2026 00:00. Sự kiện bệnh trước mốc đó không thuộc phạm vi theo quy tắc giả lập; sự kiện tại hoặc sau mốc đó được đi tiếp để xét các điều kiện còn lại.
- Chi phí không thuộc phạm vi bảo vệ không làm đáp ứng khấu trừ hoặc tiêu hao hạn mức HEALTH trong ca.
- Giữ chỗ chỉ dành cho số đã phê duyệt chưa chi; chuyển từ giữ sang đã thanh toán không được trừ hạn mức lần thứ hai.
- Mỗi quyết định mới kiểm tra quỹ còn dùng tại thời điểm cam kết. Thứ tự xử lý C-B trước C-C được cho sẵn, không phải quy tắc chung rằng hồ sơ đến trước luôn có ưu tiên.

### 8.2. Yêu cầu, báo giá và các khoản tiền

| Thời điểm | Sự kiện và bằng chứng |
|---|---|
| 10/10, 09:00 | Nhận `RST-177`; bà An xin khôi phục cả MAIN và HEALTH |
| 10/10, 10:00 | `R1`: nhận thực tế và xác minh 8.000.000 đồng; liên kết đúng yêu cầu |
| 11/10, 09:00 | Q1: phí cũ MAIN 6.000.000, phí kỳ mới MAIN 2.000.000, HEALTH 1.500.000; tổng 9.500.000 |
| 12/10, 11:00 | `R2`: nhận thực tế và xác minh 1.500.000 đồng; không trùng R1 |
| 13/10, 14:00 | Yêu cầu bổ sung thông tin thẩm định; chưa có quyết định cuối |
| 16/10, 10:00 | Đề xuất thẩm định và Q2: giữ MAIN 8.000.000; HEALTH là 1.800.000; tổng 9.800.000; Q1 bị thay thế |
| 17/10, 09:00 | Bà An chấp nhận đúng phương án Q2 và các mốc đề nghị; nội dung được lưu |
| 17/10, 10:00 | `R3`: nhận thực tế và xác minh 600.000 đồng; không có khoản thu hồi hoặc sử dụng khác |
| 18/10, 15:00 | `DEC-177`: chấp thuận cuối đúng thẩm quyền, MAIN từ chính mốc này; HEALTH từ 21/10 00:00 |
| 19/10, 09:00 | Phát hành `CONF-177`, phản ánh đúng lịch DEC-177 |
| 19/10, 10:00 | Xác nhận giao thông báo cho bà An; không làm thay đổi mốc hiệu lực |
| 20/10, 09:00 | Bà An yêu cầu hoàn phần dư về tài khoản nguồn R3 đã xác minh; không có yêu cầu cạnh tranh |
| 22/10, 16:00 | Đối soát xác nhận phần hoàn hợp lệ đã thanh toán thành công |

Không tính lãi, phí khám, phí chuyển tiền hoặc khoản phạt bổ sung nào trong ca. Không giả lập thêm khoản nợ ngoài các dòng Q2. Tiền dùng cho HEALTH không đồng nghĩa toàn bộ các khoản khấu trừ trong một sản phẩm tài khoản khác đều đã được miễn hoặc ngừng.

### 8.3. Các sự kiện và hồ sơ quyền lợi

Mọi khoản dưới đây là chi phí hợp lệ **nếu vượt qua cổng hiệu lực và chờ**. Không có loại trừ hoặc tranh chấp y khoa khác trong dữ kiện. Mỗi mã sự kiện có chi phí riêng, không dùng lại hóa đơn của mã khác.

| Mã | Mốc sự kiện đã xác minh | Dữ liệu hồ sơ |
|---|---|---|
| C-GAP | 14/10, 08:00; bệnh | Chi phí 20.000.000; nộp hồ sơ ngày 15/10 khi yêu cầu khôi phục đang xem xét |
| C-WAIT | 25/10, 09:00; bệnh | Chi phí 10.000.000; khác sự kiện và chứng từ của C-A |
| C-A | 25/10, 14:00; tai nạn | Chi phí ban đầu 32.000.000; đánh giá ban đầu ngày 28/10 |
| C-A bổ sung | Vẫn sự kiện 25/10, 14:00 | Ngày 30/10 nhận thêm 8.000.000 chi phí hợp lệ chưa tính; có một bản sao bộ chứng từ 32.000.000 gửi kèm |
| C-B | 03/11, 10:00; tai nạn | Chi phí hợp lệ 30.000.000; phê duyệt giữ quỹ trước C-C |
| C-C | 22/11, 08:00; bệnh | Chi phí hợp lệ 25.000.000; xét sau khi C-B đã giữ quỹ |

Ảnh chụp thanh toán HEALTH tại các điểm cần tính:

- Ngay trước C-A: số đã dùng của năm là 30.000.000 và không có giữ chỗ; khấu trừ còn thiếu 800.000.
- Sau phê duyệt ban đầu C-A ngày 28/10: đã chi 20.000.000 cho C-A; phần được duyệt còn lại giữ chỗ.
- Khi chốt bổ sung C-A ngày 30/10: vẫn mới chi 20.000.000 cho C-A. Chỉ thay tổng quyền được duyệt và giữ chỗ còn lại.
- Khi chốt C-B và C-C: chưa có khoản chi mới sau ảnh chụp ngày 30/10; giữ chỗ của C-A vẫn tồn tại. Hai hồ sơ này chỉ tạo thêm giữ chỗ, không tạo hai lần tiền đã chi.

### 8.4. Yêu cầu người học thực hiện

1. Lập bảng tại các mốc 12/10, 16/10, 17/10, 18/10 và 21/10: trạng thái tiền, phương án đang áp dụng và bảo vệ đã có hay chưa.
2. Tính phần thiếu sau Q2, phần dư sau R3 và bản đồ phân bổ R1–R3 vào từng nghĩa vụ.
3. Viết khoảng mất hiệu lực, lịch MAIN, lịch HEALTH và khoảng chờ bệnh; giải thích vai trò của ngày phát hành 19/10.
4. Kết luận cổng hiệu lực/chờ cho C-GAP, C-WAIT, C-A, C-B và C-C. Không gộp các bệnh/tai nạn khác nhau thành một sự kiện.
5. Tính C-A lần đầu, C-A sau bổ sung, số tăng thêm được duyệt và số còn chưa thanh toán tại ảnh chụp 30/10.
6. Tính quỹ trước C-B, sau C-B và số được duyệt cho C-C. Chứng minh không vượt hạn mức năm.
7. Viết ba thông báo ngắn: khi đã nhận đủ theo Q1, khi chấp thuận cuối và khi xử lý C-GAP.
8. Nêu ít nhất ba quyết định thiết kế và lý do; chỉ ra một tình huống không thể tự kết luận nếu thiếu bằng chứng.

## 9. Ví dụ hoàn chỉnh: tự đối chiếu ca khôi phục

Phần dưới chứa kết quả và lập luận. Nên hoàn tất bảng của mình trước khi mở. Mọi số tiền trong các bảng đáp án dùng **triệu đồng**, trừ chỗ ghi rõ đồng; một kết quả 24,96 nghĩa là 24.960.000 đồng.

<details>
<summary>Mở đáp án ca xuyên suốt và các phép đối chiếu</summary>

### 9.1. Đủ tiền theo báo giá không đồng nghĩa đã khôi phục

| Mốc | Nguồn tiền và trạng thái sử dụng tại mốc | Phương án đang xét | Kết quả về tiền | Kết quả bảo vệ |
|---|---:|---|---|---|
| 12/10 sau R2 | 9,5 | Q1 = 9,5 | Đủ tổng Q1 | Chưa có chấp thuận cuối; cả hai còn mất hiệu lực |
| 16/10 sau Q2 | 9,5 | Q2 = 9,8 | Thiếu 0,3 | Đề xuất thẩm định chưa mở bảo vệ |
| 17/10 sau R3 | 10,1 | Q2 = 9,8 | Đủ và dư 0,3 | Đủ tiền/chấp nhận phương án nhưng chưa có quyết định cuối |
| 18/10, 15:00 | 10,1 trước xử lý sử dụng | DEC-177/Q2 | 9,8 cho nghĩa vụ, 0,3 dư | MAIN bắt đầu; HEALTH chưa tới mốc |
| 21/10, 00:00 | Không phát sinh khoản thu mới | Giữ nguyên Q2 | Không cần thu lại 9,8 | HEALTH bắt đầu; chờ bệnh đang chạy |

Số 10,1 ở hàng 18/10 là nguồn đã nhận cần giải thích, không có nghĩa vẫn còn 10,1 tiền chưa phân bổ sau khi thực hiện nghĩa vụ. Sau phân bổ, nguồn này nằm ở các đích 9,8 nghĩa vụ và 0,3 chờ xử lý; không cộng thêm 9,8 một lần nữa vào tiền nhận.

Báo giá Q1 đã đủ vào 12/10 nhưng không còn là phương án cuối. Khi Q2 được lập, số thiếu là 9,8 − 9,5 = **0,3**. R3 = 0,6 lớn hơn phần thiếu, do đó chỉ 0,3 của R3 cần cho Q2 và 0,3 còn lại là tiền dư.

### 9.2. Bản đồ nguồn và số hoàn

| Nguồn | Thực nhận | MAIN | HEALTH | Chờ hoàn trước đối soát | Đã hoàn sau đối soát |
|---|---:|---:|---:|---:|---:|
| R1 | 8,0 | 8,0 | 0 | 0 | 0 |
| R2 | 1,5 | 0 | 1,5 | 0 | 0 |
| R3 | 0,6 | 0 | 0,3 | 0,3 ở ảnh chụp trước chi | 0,3 ở ảnh chụp sau chi |
| Tổng | **10,1** | **8,0** | **1,8** | **0,3 trước chi** | **0,3 sau chi** |

Hai cột cuối là hai trạng thái kế tiếp của cùng 0,3, không cộng đồng thời. Các kiểm tra là:

```text
Trước hoàn: 10,1 = 8,0 MAIN + 1,8 HEALTH + 0,3 chờ hoàn.
Sau hoàn:   10,1 = 8,0 MAIN + 1,8 HEALTH + 0,3 đã hoàn.
```

Phần dư trả theo yêu cầu hợp lệ của bà An về tài khoản nguồn R3 đã xác minh. Bà Mai không mặc nhiên được nhận vì vai trò thụ hưởng tử vong. Trước ngày 22/10, chỉ được nói đã duyệt/gửi xử lý theo trạng thái thật, chưa được nói đã thanh toán thành công.

Khoản hoàn 0,3 không phải hủy bỏ chấp thuận khôi phục, không làm giảm số tiền bảo hiểm MAIN và không tạo một phần hạn mức HEALTH mới. Nó xử lý nguồn thu vượt nghĩa vụ cuối cùng.

### 9.3. Lịch hiệu lực và chờ

| Phạm vi | Khoảng áp dụng của ca | Cách diễn giải |
|---|---|---|
| MAIN bị gián đoạn | [01/10 00:00, 18/10 15:00) | Không mở bảo vệ chỉ từ R1, R2 hoặc R3 |
| MAIN khôi phục | Từ 18/10 15:00 | Số tiền bảo hiểm 800 triệu; không thay đổi vì hoàn dư |
| HEALTH bị gián đoạn | [01/10 00:00, 21/10 00:00) | Không lấy ngày MAIN bắt đầu thay cho HEALTH |
| HEALTH sau khôi phục | Từ 21/10 00:00 | Còn phải xét chờ, điều kiện và quỹ từng hồ sơ |
| Chờ bệnh HEALTH | [21/10 00:00, 20/11 00:00) | Đúng 30 ngày theo quy ước của đề |
| Bệnh qua cổng chờ | Từ 20/11 00:00 | Chỉ được đi tiếp để xét, không tự động duyệt tiền |
| Phát hành 19/10 | Bằng chứng văn bản cho DEC-177 | Không dời MAIN sang 19/10, không kéo HEALTH về 19/10 |

Sự kiện trước 18/10 15:00 không được MAIN bảo vệ theo ca. Sự kiện tai nạn từ 21/10 00:00 có thể được HEALTH xét theo điều kiện tai nạn; một bệnh cùng ngày vẫn cần kiểm tra chờ bệnh riêng.

### 9.4. Kết luận theo sự kiện, không theo ngày nộp hồ sơ

| Hồ sơ | Kết quả cổng hiệu lực/chờ | Hướng xử lý |
|---|---|---|
| C-GAP, bệnh 14/10 | Trong khoảng mất hiệu lực cả hai | Giải thích không thuộc bảo vệ theo ca; lưu căn cứ, không hồi tố bằng chấp thuận 18/10 |
| C-WAIT, bệnh 25/10 | HEALTH đã khôi phục nhưng bệnh còn trong chờ | Không thuộc phạm vi theo quy tắc chờ giả lập; không dùng chi phí để đáp ứng khấu trừ |
| C-A, tai nạn 25/10 | Sau mốc HEALTH, không áp chờ bệnh | Đi tiếp và tính theo dữ kiện đủ điều kiện còn lại |
| C-B, tai nạn 03/11 | Tương tự tuyến tai nạn | Đi tiếp, kiểm tra quỹ còn dùng tại điểm chốt |
| C-C, bệnh 22/11 | Sau mốc kết thúc chờ bệnh | Đi tiếp, nhưng bị giới hạn bởi quỹ đã dùng/đang giữ |

Việc C-GAP được nộp ngày 15/10, bổ sung ngày khác hoặc xem xét sau 18/10 không đổi ngày bệnh. Ngược lại, việc hồ sơ C-C nhận sau các hồ sơ khác không cho phép dùng một năm hạn mức mới nếu vẫn cùng năm và cùng quỹ.

### 9.5. C-A lần đầu và sau chứng từ bổ sung

Công thức riêng của bài, sau khi đã qua cổng phạm vi:

```text
Khấu trừ năm còn thiếu trước C-A = 2,0 − 1,2 = 0,8.
C-A lần đầu trước trần = (32,0 − 0,8) × 80% = 24,96.
Trần mỗi sự kiện = 40,0; quỹ trước C-A = 100,0 − 30,0 = 70,0.
C-A được duyệt lần đầu = min(24,96; 40,0; 70,0) = 24,96.
```

Sau quyết định đầu, phần khấu trừ năm 0,8 đã được đáp ứng. Tại ảnh chụp có 20 đã thanh toán và 4,96 giữ chỗ cho C-A. Mức sử dụng năm là 30 + 20 + 4,96 = **54,96**; không lấy 30 + 24,96 + 20 + 4,96 vì đó là đếm C-A hai lần.

Ngày 30/10, bộ chứng từ ban đầu 32 gửi lại chỉ là bản sao. Phần chi phí mới hợp lệ là 8 nên tổng chi phí lũy kế của cùng C-A là **40**, không phải 72 và không phải một sự kiện thứ hai được trần riêng.

```text
C-A lũy kế trước trần = (40,0 − 0,8) × 80% = 31,36.
C-A lũy kế được duyệt = min(31,36; 40,0; 70,0) = 31,36.
Tăng thêm quyền được duyệt = 31,36 − 24,96 = 6,40.
Còn phải thanh toán tại ảnh chụp 30/10 = 31,36 − 20,0 = 11,36.
```

**6,40** và **11,36** trả lời hai câu khác nhau. 6,40 là phần quyền lợi tăng thêm do chứng từ mới; 11,36 là toàn bộ nghĩa vụ chưa chi, gồm 4,96 đã được duyệt từ lần đầu và 6,40 mới tăng. Không phát thêm một lệnh 11,36 rồi vẫn giữ lệnh cũ 4,96 như hai khoản độc lập.

| Thành phần tại 30/10 | Giá trị |
|---|---:|
| Đã dùng năm từ trước C-A | 30,00 |
| C-A đã thanh toán | 20,00 |
| C-A giữ chỗ chưa chi | 11,36 |
| Tổng quỹ năm đã cam kết | **61,36** |
| Quỹ còn có thể cam kết cho hồ sơ khác | **38,64** |

Nếu hệ thống lưu tổng phê duyệt sự kiện, có thể tính 30 + 31,36 = 61,36. Nếu hệ thống lưu đã chi và giữ chỗ, tính 30 + 20 + 11,36. Hai quy ước cho cùng kết quả; không trộn các cột từ cả hai.

### 9.6. C-B và C-C cùng dùng một hạn mức năm

C-B không còn khấu trừ năm vì C-A đã đáp ứng hết phần còn thiếu. Số trước hạn mức là 30 × 80% = **24**, dưới trần mỗi sự kiện 40. Tại điểm chốt còn 38,64 nên giữ **24** cho C-B, còn **14,64**.

C-C đã qua chờ bệnh. Số trước hạn mức là 25 × 80% = **20**, dưới trần sự kiện 40. Tuy nhiên, quỹ còn 14,64 nên chỉ duyệt **14,64** theo dữ kiện và thứ tự chốt đã cho.

| Ảnh chụp | Đã thanh toán cũ | C-A đã chi | Giữ C-A | Giữ C-B | Giữ C-C | Tổng dùng/giữ | Còn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sau bổ sung C-A | 30 | 20 | 11,36 | 0 | 0 | 61,36 | 38,64 |
| Sau C-B | 30 | 20 | 11,36 | 24 | 0 | 85,36 | 14,64 |
| Sau C-C | 30 | 20 | 11,36 | 24 | 14,64 | **100** | **0** |

Phần 5,36 chưa được chi của kết quả trước hạn mức C-C là chênh lệch do hạn mức năm, không phải khoản đang chờ thanh toán đã được duyệt. Cần giải thích căn cứ giới hạn trong kết quả quyền lợi, không để khách hiểu doanh nghiệp đang nợ đủ 20.

Nếu sau đó chi hết 11,36 của C-A, 24 của C-B và 14,64 của C-C, các khoản giữ tương ứng giảm về 0, các khoản đã chi tăng bằng đúng số đó. Tổng hạn mức dùng vẫn là 100, không tăng lên 150.

### 9.7. Ba quyết định thiết kế và lý do

1. **Tách trạng thái tiền khỏi trạng thái bảo vệ.** Điều này cho phép nhận R3, tính tiền dư và xử lý hoàn mà không biến một khoản thu thành chấp thuận ngầm. Nó cũng giúp giải thích rõ vì sao C-GAP không được hồi tố.
2. **Lưu lịch theo từng quyền lợi.** MAIN và HEALTH khác mốc; HEALTH lại khác giữa bệnh và tai nạn. Một cột “hợp đồng đã khôi phục” sẽ cho kết quả sai ở các thời điểm 19/10 và 25/10.
3. **Tính lũy kế sự kiện và dùng chung quỹ năm.** C-A bổ sung phải tăng 6,40, không mở thêm trần 40; C-B và C-C không cùng được nhìn thấy quỹ 38,64 rồi chi vượt. Phần đã chi và phần giữ cần chuyển trạng thái chứ không trừ quỹ lặp.

### 9.8. Thông báo minh họa đúng trạng thái

**Sau R2, ngày 12/10:** “Doanh nghiệp đã xác minh nhận tổng 9.500.000 đồng cho yêu cầu RST-177 theo phương án đang xem xét. Hồ sơ khôi phục chưa có chấp thuận cuối cùng; việc nhận tiền này chưa xác nhận MAIN hoặc HEALTH đã được bảo vệ trở lại.”

**Sau DEC-177:** “Yêu cầu RST-177 được chấp thuận: MAIN áp dụng từ 18/10/2026 lúc 15:00, HEALTH từ 21/10/2026 lúc 00:00. HEALTH áp dụng điều kiện chờ bệnh của HL-177.2; 300.000 đồng vượt nghĩa vụ Q2 được xử lý riêng theo chỉ dẫn hợp lệ, không làm thay đổi các mốc này.”

**Đối với C-GAP:** “Sự kiện bệnh được xác minh bắt đầu ngày 14/10/2026, thuộc khoảng gián đoạn trước mốc bảo vệ của ca. Chấp thuận khôi phục ngày 18/10 không áp dụng trở về ngày sự kiện; kết quả hồ sơ nêu rõ khoảng thời gian và căn cứ sử dụng. Nếu có bằng chứng cho thấy ngày sự kiện hoặc căn cứ mất hiệu lực ghi sai, hồ sơ được chuyển xác minh theo thông tin cụ thể đó.”

</details>

## 10. Ba ngoại lệ độc lập để kiểm tra mô hình

Những nhánh dưới đây không bổ sung vào kết quả tiền và quỹ của ca chính. Mỗi nhánh chỉ kiểm tra một ranh giới quyết định.

### 10.1. Đã có ảnh nộp R3 nhưng chưa xác minh nhận tiền

Thay dữ kiện R3 bằng: ngày 17/10 bà An gửi ảnh 600.000, nhưng ngân hàng chưa xác nhận doanh nghiệp đã nhận; các nguồn khác vẫn tổng 9,5 triệu, Q2 là 9,8 triệu.

Kết quả đúng là **chưa chứng minh đủ tiền**, không phải đã dư 300.000. Ảnh chỉ đủ mở tra soát. Nếu giả định quyết định cuối yêu cầu nguồn đã xác minh, phải giữ chốt khôi phục lại để xác minh hoặc xử lý theo thẩm quyền, không tự phát hành như ca chính.

Nếu sau đó có bằng chứng chứng minh tiền thực nhận trước điểm chốt, phải tái dựng theo ngày nhận thật và quyết định có căn cứ. Không tự lấy ngày nhân viên biết tin làm ngày tiền đến; cũng không tự cho rằng biết muộn đồng nghĩa quyết định hiệu lực phải hồi tố.

### 10.2. Phương án cuối chỉ chấp thuận MAIN

Thay DEC-177 bằng: chỉ MAIN được chấp thuận; HEALTH bị từ chối sau thẩm định theo căn cứ đã xác minh. Nghĩa vụ cuối để thực hiện MAIN vẫn là 8 triệu; không có nghĩa vụ HEALTH thay thế khác trong nhánh này.

Tổng tiền nhận vẫn 10,1 triệu. Tiền cho MAIN là 8 và phần chưa được dùng cho HEALTH là **2,1**; không phải chỉ 0,3 như ca chính. Phải kiểm tra chỉ dẫn sử dụng/hoàn nguồn và thẩm quyền trước khi chi; không tự chuyển 2,1 thành phí đóng thêm hoặc quyền lợi HEALTH.

Lịch MAIN theo chấp thuận; HEALTH không có khoảng khôi phục trong nhánh. Một tai nạn sau mốc MAIN không tự được HEALTH chi trả. Người xử lý phải kiểm tra quyền lợi cụ thể, không lấy nhãn hợp đồng tổng.

### 10.3. R3 bị yêu cầu hoàn trong khi đang giữ để chốt Q2

Thay dữ kiện bằng: trước quyết định cuối, bà An đề nghị hoàn toàn bộ R3 = 0,6; đồng thời nhóm thu phí đang dự kiến dùng 0,3 R3 cho Q2 và hoàn 0,3 dư.

Hai phương án cùng yêu cầu sử dụng một phần nguồn. Nếu được chấp thuận hoàn toàn bộ R3, nguồn còn cho Q2 chỉ là 9,5 và thiếu 0,3. Không được vừa xác nhận hoàn 0,6 vừa xác nhận đã đủ 9,8 để khôi phục, vì tổng đích sẽ vượt nguồn thật.

Cần làm rõ khách muốn tiếp tục Q2 với nguồn thay thế hay rút yêu cầu; quyết định sử dụng nguồn phải được chốt trước khi thực hiện các hành động không tương thích. Nếu khách vẫn muốn khôi phục, phần thiếu phải được giải quyết đúng quy tắc, không dùng sự đồng ý cũ để bỏ qua yêu cầu mới.

## 11. Chứng từ đến muộn, yêu cầu trùng và kiểm soát đồng thời

### 11.1. Một khoản tiền thật khác nhiều thông báo cho cùng khoản

Một mã giao dịch ngân hàng có thể được báo qua tệp, thông báo trực tuyến và nhân viên nhập tay. Ba bản tin không tự thành ba khoản thu. Ngược lại, hai khoản chuyển khoản thật có thể cùng số tiền, cùng ngày và cùng nội dung; không được xóa một khoản chỉ vì giống nhau.

Khi nghi trùng, cần ghép bằng chứng đủ mạnh: nguồn, mã giao dịch, thời điểm, số tiền, chủ thể, kết quả đối soát và quan hệ với khoản thu đã có. Bản ghi mới có thể là thông tin bổ sung cho R3, không phải R4. Trạng thái chưa rõ phải dẫn tới tra soát, không phải tự cấp thêm tiền khả dụng.

### 11.2. Cùng sự kiện, nhiều lần nộp hồ sơ

Khách gửi bổ sung C-A qua cổng điện tử và email. Cần xác định một lần bổ sung hợp lệ với phần mới 8 triệu. Bản sao chi phí cũ 32 triệu không được làm tổng thành 72. Việc tạo hai mã hồ sơ tiếp nhận kỹ thuật phải được nối về một sự kiện nghiệp vụ và một kết quả lũy kế.

Nếu một chứng từ đã dùng cho sự kiện khác, cần kiểm tra quan hệ thật trước khi tính, không chỉ chặn theo tên tệp. Một hóa đơn điều chỉnh có thể thay thế hóa đơn cũ; phải theo dõi phiên bản và phần chênh lệch, không cộng cả hai phiên bản toàn phần.

### 11.3. Hai hồ sơ cùng nhìn một quỹ

Giả sử C-B và C-C được nhân viên mở đồng thời khi màn hình đều hiện 38,64 triệu còn dùng. Đây chỉ là ảnh chụp tại thời điểm mở. Nếu cả hai cùng được duyệt đủ 24 và 20, tổng mới là 44, vượt quỹ 5,36.

Yêu cầu nghiệp vụ là kiểm tra lại quỹ khả dụng ngay khi chốt, có cơ chế chỉ một kết quả được cam kết trước theo quy tắc vận hành hợp lệ. Trong ca đã cho C-B chốt trước, nên C-C còn 14,64. Không cần áp đặt một công nghệ khóa cụ thể để mô tả bất biến này.

### 11.4. Bằng chứng thay đổi căn cứ chứ không sửa lịch sử đã xảy ra

Nếu thông tin bổ sung chứng minh mốc sự kiện khác, phải ghi nguồn, độ tin cậy và người phê duyệt thay đổi. Kết quả tính có thể thay đổi, nhưng lịch sử “đã từng nhận hồ sơ với dữ kiện cũ” không biến mất. Các thông báo và lệnh chi đã phát phải được liên kết với lần đánh giá tương ứng.

Nếu có dấu hiệu sai lệch của doanh nghiệp về quyết định mất hiệu lực, phải mở hướng đính chính riêng. Không xử lý mọi phản ánh bằng cách yêu cầu khách nộp thêm tiền khôi phục; làm như vậy có thể làm sai lịch bảo vệ và trách nhiệm đối với sự kiện đã xảy ra.

## 12. Gói bàn giao để các bộ phận không hiểu khác nhau

| Bên nhận | Kết quả cần nhận | Phần cần giữ nguyên hoặc theo dõi |
|---|---|---|
| Thu phí và đối soát | Q2, R1–R3, bản đồ 9,8 nghĩa vụ và 0,3 hoàn | Không nhân đôi nguồn hoặc gọi hoàn xong khi chưa đối soát |
| Quản lý hợp đồng | DEC-177, phạm vi và hai mốc MAIN/HEALTH, CONF-177 | Không dùng ngày in thay ngày áp dụng; giữ khoảng gián đoạn |
| Thẩm định | Phương án đã chấp nhận, giới hạn quyết định, thông tin cần phản hồi | Không cần gửi lại dữ liệu không liên quan cho nhóm thanh toán |
| Quyền lợi | HL-177.2, lịch hiệu lực/chờ, khấu trừ còn lại, quỹ cũ và số giữ | Sự kiện là mốc lựa chọn, hồ sơ bổ sung dùng cùng quỹ |
| Dịch vụ khách hàng | Lời giải thích đúng trạng thái, việc còn chờ, đầu mối và mốc xem lại | Không hứa bảo vệ từ ngày tiền vào hoặc hứa mọi khoản đã thanh toán |
| Người nhận tiền hoàn | Chỉ dẫn đã được xác minh và kết quả liên quan đến khoản hoàn | Không nhận cả bệnh án hoặc kết quả quyền lợi người khác |

Bản bàn giao ca chính nên có một đoạn kết luận ngắn: “Nguồn 10,1 triệu đã được giải thích bằng 9,8 triệu nghĩa vụ Q2 và 0,3 triệu hoàn dư; MAIN từ 18/10 15:00, HEALTH từ 21/10 00:00, chờ bệnh đến 20/11 00:00; năm hạn mức HEALTH 2026 tiếp tục, không khởi tạo lại.”

Thông tin trên chưa đủ thay một hồ sơ quyền lợi chi tiết. Khi bàn giao C-C phải kèm riêng số tính trước hạn mức 20, số có thể duyệt 14,64 và 5,36 không được duyệt do giới hạn; không để 5,36 trở thành khoản treo phải chi.

## 13. Tiêu chí nghiệm thu minh họa

**AC1 — Nhận đủ theo Q1 nhưng chưa được chấp thuận**
- Given: R1 và R2 đã xác minh, tổng 9,5; chưa có DEC-177.
- When: mở trạng thái yêu cầu ngày 12/10.
- Then: thể hiện đủ theo Q1 nhưng còn xem xét; không có lịch bảo vệ khôi phục do tiền tự tạo.

**AC2 — Q2 thay tổng nghĩa vụ**
- Given: nguồn khả dụng 9,5; Q2 hợp lệ thay Q1 và tổng 9,8.
- When: tính số còn cần nộp.
- Then: còn thiếu 0,3, không thu lại 9,8 hoặc tiếp tục coi đã đủ theo tổng cũ.

**AC3 — Tiền nhận vượt phương án cuối**
- Given: R3 được xác minh 0,6 và không có sử dụng khác.
- When: chốt phân bổ cho Q2.
- Then: 0,3 R3 vào HEALTH và 0,3 dư; tổng phân bổ cộng dư không vượt tổng nguồn 10,1.

**AC4 — Người thụ hưởng không tự là người nhận hoàn**
- Given: bà Mai được chỉ định thụ hưởng tử vong, bà An có chỉ dẫn hoàn nguồn hợp lệ.
- When: xử lý tiền dư.
- Then: không chi cho bà Mai chỉ từ vai trò thụ hưởng; dùng đúng người nhận và nguồn đã xác minh.

**AC5 — Chấp thuận và phát hành khác ngày**
- Given: DEC-177 chốt MAIN 18/10 15:00, HEALTH 21/10 00:00; CONF in 19/10.
- When: truy vấn lịch bảo vệ ngày 19/10.
- Then: MAIN có hiệu lực theo mốc đã chấp thuận, HEALTH chưa bắt đầu; không dời cả hai về ngày in.

**AC6 — Hồ sơ của sự kiện trong khoảng gián đoạn**
- Given: C-GAP có mốc bệnh 14/10 đúng bằng chứng.
- When: xử lý sau khi DEC-177 đã phát hành.
- Then: không hồi tố bảo vệ; kết quả nêu đúng khoảng gián đoạn và căn cứ ca.

**AC7 — Bệnh và tai nạn sau cùng một mốc khôi phục**
- Given: HEALTH từ 21/10, bệnh chờ đến 20/11, ca tai nạn không áp chờ bệnh.
- When: xét C-WAIT và C-A ngày 25/10.
- Then: hai sự kiện đi hai tuyến riêng; không từ một tuyến suy kết quả cho tuyến kia.

**AC8 — Khấu trừ năm tiếp tục**
- Given: khấu trừ năm 2,0 đã đáp ứng 1,2 trước mất hiệu lực.
- When: tính C-A đầu tiên sau khôi phục.
- Then: chỉ còn 0,8; không khởi tạo lại 2,0 và không lấy C-GAP/C-WAIT để đáp ứng.

**AC9 — Bổ sung cùng sự kiện**
- Given: C-A đã duyệt 24,96 trên 32; nhận mới 8 và bản sao 32.
- When: tính lũy kế.
- Then: tổng chi phí 40, tổng duyệt 31,36 và tăng thêm 6,40; không mở trần mới.

**AC10 — Phần tăng quyền lợi khác phần chưa thanh toán**
- Given: C-A lũy kế 31,36, đã chi 20.
- When: lập nghĩa vụ chưa chi ở ảnh chụp 30/10.
- Then: còn 11,36 gồm 4,96 cũ và 6,40 mới; không tạo hai nghĩa vụ chồng lấn.

**AC11 — Hai hồ sơ cạnh tranh quỹ**
- Given: còn 38,64 sau C-A; C-B cần 24 và C-C tính trước hạn mức 20.
- When: C-B chốt trước theo thứ tự của đề.
- Then: giữ 24 cho C-B; C-C kiểm tra lại chỉ được 14,64, tổng không vượt 100 của năm.

**AC12 — Chuyển giữ chỗ thành đã chi**
- Given: một khoản 11,36 đã được giữ trong quỹ cho C-A.
- When: đối soát thanh toán thành công đúng khoản đó.
- Then: giảm giữ và tăng đã chi cùng 11,36; không giảm quỹ khả dụng thêm lần nữa.

**AC13 — Bản tin thu hoặc chi trùng**
- Given: nguồn R3 hoặc khoản hoàn 0,3 đã có kết quả xác minh.
- When: nhận lại cùng bằng chứng giao dịch.
- Then: cập nhật truy vết của giao dịch cũ, không nhân đôi thu hoặc gửi thêm khoản hoàn.

**AC14 — Hoàn toàn bộ R3 trước điểm chốt**
- Given: nguồn 9,5 + 0,6 nhưng khách đề nghị hoàn cả 0,6 trước quyết định cuối.
- When: phương án hoàn cả R3 được chấp thuận.
- Then: nguồn còn cho Q2 chỉ 9,5 và thiếu 0,3; không đồng thời báo đủ 9,8 và đã hoàn 0,6.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong ca | Cách sửa có thể kiểm tra |
|---|---|---|
| Coi R1 hoặc R2 là xác nhận khôi phục | C-GAP được mở bảo vệ sai | Giữ trạng thái thu tiền và quyết định cuối độc lập |
| Dùng Q1 sau khi Q2 thay thế | Bỏ thiếu 300.000 hoặc phân bổ sai HEALTH | Mọi lần chốt tham chiếu phiên bản phương án còn áp dụng |
| Bắt nộp toàn Q2 mà quên 9,5 đã nhận | Thu khách hai lần cho cùng nghĩa vụ | Tính số còn thiếu trên nguồn khả dụng đúng chỉ định |
| Tính ảnh chuyển tiền như tiền đã xác minh | Báo đủ tiền khi nguồn chưa tồn tại | Tra soát và gắn mức bằng chứng cho từng nguồn |
| Gộp MAIN và HEALTH một ngày | Xét sai các sự kiện giữa 18/10 và 21/10 | Lịch theo phạm vi quyền lợi, không chỉ trạng thái hợp đồng |
| Lấy ngày in xác nhận làm ngày bảo vệ | Dời lịch đã được chấp thuận | Phân biệt chấp thuận, áp dụng, phát hành và giao nhận |
| Đem thời gian chờ sản phẩm thật ghép vào ca | Kết quả không còn tự chứa | Chỉ dùng RST-177.2/HL-177.2 cho tính toán giả lập |
| Khôi phục làm mới khấu trừ và hạn mức năm | Thu lại khấu trừ hoặc mở thêm 100 triệu | Mang số cũ tiếp tục theo đúng năm/quỹ |
| Bổ sung C-A thành sự kiện mới | Được thêm trần 40 hoặc tính lại khấu trừ | Cùng mã sự kiện, tính tổng hợp lệ lũy kế rồi lấy chênh lệch |
| Cộng 24,96 với 20 và 4,96 | Đếm phần đã duyệt hai lần | Chọn tổng duyệt hoặc đã chi+còn giữ, không trộn cả hai |
| C-B và C-C cùng dùng ảnh quỹ 38,64 | Cam kết vượt 5,36 | Kiểm tra lại quỹ tại điểm chốt theo thứ tự hợp lệ |
| Hoàn 0,3 cho người thụ hưởng tử vong | Chi sai người và lộ thông tin | Xác minh quyền nhận tiền hoàn riêng với thụ hưởng |
| Lệnh hoàn đang xử lý bị gọi là đã trả | Khách và đối soát hiểu sai nghĩa vụ | Chỉ xác nhận đã thanh toán khi có kết quả cuối được đối chiếu |
| Sửa ngày mất hiệu lực để “hỗ trợ” hồ sơ | Làm sai lịch sử và trách nhiệm | Mở đánh giá/đính chính có bằng chứng và thẩm quyền, không sửa ngầm |

## 15. Bài thực hành

Các bài sau độc lập với ca chính và với nhau. Số liệu đều giả lập, không phải nghĩa vụ cần thực hiện ngoài đời.

### Bài 1 — Tiền đủ phương án cũ, thiếu phương án mới

Yêu cầu X có phương án A tổng 12 triệu. Đã xác minh nhận 7 triệu và 5 triệu. Sau thẩm định, phương án B thay A có tổng 12,8 triệu. Khách nhận thông báo B nhưng chưa chấp nhận; đồng thời gửi ảnh chuyển 1 triệu chưa được xác minh. Chưa có chấp thuận cuối.

Hãy xác định số đã chứng minh nhận, số thiếu theo B, có được nói đã dư tiền hay chưa, và hai điều kiện nào còn phải xử lý ngoài phép cộng.

<details>
<summary>Đáp án bài 1</summary>

Đã chứng minh nhận 12 triệu; còn thiếu 0,8 theo B. Chưa được tính ảnh 1 triệu là nguồn khả dụng, do đó chưa được nói dư 0,2. Phải xác minh tiền, có chấp nhận đúng phương án B của chủ thể có quyền và có quyết định cuối theo quy tắc. Việc khách đọc thông báo không tự là chấp nhận. Nếu 1 triệu được xác minh và được phép dùng, đủ 12,8 và dư 0,2, nhưng bảo vệ vẫn không tự bắt đầu bởi phép cộng đó.

</details>

### Bài 2 — Đúng mốc với hai sản phẩm

Quy tắc giả lập Y ghi MAIN áp dụng từ 05/09 lúc 14:00; bổ trợ A từ 08/09 lúc 00:00. Bệnh của A chờ 10 ngày tính từ 08/09 00:00, hết chờ 18/09 00:00; tai nạn không áp chờ bệnh. Xác nhận phát hành 06/09. Mọi điều kiện khác đạt.

Xác định tuyến xem xét cho sự kiện MAIN lúc 05/09 13:59; tai nạn của A ngày 07/09 23:59; tai nạn A ngày 08/09 00:00; bệnh A ngày 17/09 23:59; bệnh A ngày 18/09 00:00.

<details>
<summary>Đáp án bài 2</summary>

Sự kiện MAIN 13:59 trước mốc bảo vệ; tai nạn A 07/09 23:59 trước hiệu lực A. Tai nạn A 08/09 00:00 đi tiếp để xét quyền lợi. Bệnh 17/09 23:59 còn trong chờ; bệnh 18/09 00:00 đã qua cổng chờ và đi tiếp xét. Ngày phát hành 06/09 không dời các mốc. “Đi tiếp” không đồng nghĩa tự động thanh toán; vẫn cần phạm vi, chứng từ và giới hạn.

</details>

### Bài 3 — Bổ sung hồ sơ và nghĩa vụ chưa chi

Một sự kiện sức khỏe đã qua các cổng phạm vi có chi phí ban đầu 20 triệu. Khấu trừ năm còn thiếu 1 triệu trước sự kiện, khách đồng chi trả 20%, trần mỗi sự kiện 30 triệu và quỹ còn 50 triệu trước sự kiện. Đã duyệt kết quả ban đầu và chi 10 triệu. Sau đó nhận thêm 5 triệu chi phí mới hợp lệ và bản sao 20 triệu đã dùng.

Tính kết quả ban đầu, lũy kế mới, phần tăng được duyệt, số chưa chi sau bổ sung và quỹ còn cho sự kiện khác.

<details>
<summary>Đáp án bài 3</summary>

Ban đầu: (20−1)×80%=15,2 triệu, không chạm trần/quỹ. Sau bổ sung, chi phí lũy kế 25, không phải 45; kết quả (25−1)×80%=19,2. Tăng quyền được duyệt 4,0; chưa chi 19,2−10=9,2 gồm 5,2 cũ và 4,0 mới. Quỹ còn 50−19,2=30,8 nếu không có giữ chỗ khác. Không trừ khấu trừ lần nữa trên 5 triệu và không cộng tổng duyệt với đã chi/giữ chồng lên nhau.

</details>

### Bài 4 — Hai yêu cầu dùng một nguồn dư

Yêu cầu Z có nguồn R tổng 6 triệu, nghĩa vụ cuối 4,7 triệu và 1,3 triệu đang chờ chỉ dẫn. Khách lập yêu cầu hoàn 1,3 triệu, đồng thời yêu cầu dùng 1 triệu của chính phần dư đó đóng cho kỳ phí khác. Cả hai nhóm xử lý đều đang nhìn ảnh số dư 1,3; chưa yêu cầu nào được chốt.

Có thể chấp thuận cả hoàn 1,3 và phân bổ 1,0 không? Nêu hai phương án đủ tiền nếu khách xác nhận lựa chọn tương ứng; không tự chọn thay khách.

<details>
<summary>Đáp án bài 4</summary>

Không: hai đích cần 2,3 trong khi phần dư chỉ 1,3. Phương án một: hoàn 1,3 và không phân bổ 1,0 từ nguồn này; kỳ khác cần nguồn riêng. Phương án hai: phân bổ 1,0 cho kỳ khác và hoàn 0,3, nếu đúng thẩm quyền/chỉ dẫn/điều kiện. Tổng giải thích nguồn phương án hai là 4,7+1,0+0,3=6. Phải kiểm tra quyền dùng nguồn khi chốt, không dựa mã yêu cầu khác nhau để bỏ qua cạnh tranh.

</details>

### Bài 5 — Hạn mức dùng chung và thay trạng thái chi

Quỹ năm 80 triệu đã chi từ trước 25 triệu. Hồ sơ A có tổng duyệt 30 triệu, trong đó mới chi 12 và giữ 18. Hồ sơ B tính ra 18 triệu. Hồ sơ C tính ra 15 triệu. Theo thứ tự của ca, B được chốt trước C. Không có khấu trừ, trần khác hoặc giữ chỗ nào ngoài dữ kiện.

Tính quỹ trước B, phần duyệt B và C; sau đó giả sử chi hết 18 của A đang giữ, tổng quỹ dùng có đổi không?

<details>
<summary>Đáp án bài 5</summary>

Trước B, đã dùng/giữ 25+12+18=55, còn 25. Duyệt B 18, còn 7; C chỉ được 7 thay vì 15. Tổng 25+30+18+7=80. Chi 18 của A chỉ chuyển 18 từ giữ sang đã chi: đã chi từ A thành 30 và giữ A về 0; tổng dùng vẫn 80. Không cộng thêm 18 lên 80. Phần 8 của C vượt quỹ không phải khoản được duyệt đang chờ chuyển tiền.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao đủ 9,5 triệu ngày 12/10 không chứng minh MAIN đã được khôi phục?
2. Vì sao số tiền dư sau R3 là 0,3, không phải 0,6?
3. Trong ca, ngày 19/10 ảnh hưởng tới bằng chứng nào mà không quyết định lại hai mốc bảo vệ?
4. C-WAIT và C-A cùng ngày 25/10 nhưng vì sao không được dùng chung kết luận chờ?
5. Bản sao 32 triệu trong lần bổ sung C-A có làm thay đổi tổng chi phí hợp lệ không?
6. Hai số 6,40 và 11,36 của C-A khác nhau về nghĩa gì?
7. Tại sao tiền hoàn dư không mặc nhiên trả cho người thụ hưởng tử vong?
8. Nếu C-B và C-C cùng mở màn hình lúc còn 38,64, cần kiểm tra gì khi chốt?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Đó là nguồn đủ cho Q1, chưa có quyết định cuối và Q1 sau đó còn bị thay. Tiền/thẩm định/quyết định là các cổng riêng.
2. Q2 tăng 0,3 so với nguồn 9,5; trong 0,6 mới nhận phải dùng 0,3 cho nghĩa vụ, chỉ 0,3 còn dư.
3. Ngày phát hành và giao nhận CONF-177; lịch bảo vệ vẫn theo DEC-177 cho từng phạm vi.
4. C-WAIT là bệnh chịu chờ; C-A là tai nạn có quy tắc chờ khác, với sự kiện và chứng từ riêng.
5. Không; chỉ 8 triệu thực sự mới được cộng. Cùng sự kiện thì tổng chi phí lũy kế 40.
6. 6,40 là tăng quyền được duyệt; 11,36 là tổng còn phải thanh toán khi đã chi 20, gồm cả phần cũ 4,96.
7. Quyền nhận hoàn và quyền nhận bảo hiểm tử vong là hai căn cứ khác nhau; phải xác minh người/chỉ dẫn/nguồn của khoản hoàn.
8. Kiểm tra lại quỹ khả dụng tại điểm cam kết theo thứ tự/quy tắc hợp lệ, tính cả giữ chỗ; không cho hai hồ sơ cùng sử dụng một phần quỹ.

</details>

## 17. Checklist nghiệm thu

- [ ] Xác định đây là khôi phục thật, không che một sai lệch cần đính chính về mất hiệu lực.
- [ ] Ghi đúng hợp đồng, người được bảo hiểm, sản phẩm chính và từng bổ trợ trong phạm vi yêu cầu.
- [ ] Phân biệt bên mua, người nộp tiền, người chấp nhận phương án và người nhận tiền.
- [ ] Có phiên bản quy tắc và phương án cuối tại mọi điểm kiểm tra tiền.
- [ ] Mỗi khoản thu có bằng chứng nguồn thật, ngày nhận và quan hệ với yêu cầu.
- [ ] Ảnh chuyển tiền chưa xác minh không được tự tạo số dư khả dụng.
- [ ] Tổng nghĩa vụ, tiền đã dùng, giữ nguồn và tiền dư được giải thích không trùng.
- [ ] Có xử lý khi báo giá mới khác số khách đã nộp theo báo giá cũ.
- [ ] Đề xuất thẩm định được phân biệt với chấp thuận cuối đúng thẩm quyền.
- [ ] Lịch MAIN và HEALTH giữ riêng cả khoảng gián đoạn lẫn mốc khôi phục.
- [ ] Ngày in/giao xác nhận không ghi đè ngày hiệu lực có căn cứ.
- [ ] Quy tắc chờ gắn đúng quyền lợi, nguyên nhân và mốc sự kiện.
- [ ] Sự kiện trước quyết định không được tự hồi tố bởi tiền đã nhận trước đó.
- [ ] Khấu trừ và hạn mức năm tiếp tục đúng quy tắc, không tự mở lại khi khôi phục.
- [ ] Hồ sơ bổ sung dùng cùng mã sự kiện, chỉ cộng phần chứng từ hợp lệ chưa được tính.
- [ ] Kết quả tổng duyệt, phần tăng thêm, đã chi và giữ chỗ không bị đếm chồng.
- [ ] Kiểm tra hạn mức và nguồn tiền được làm lại tại điểm chốt khi có cạnh tranh.
- [ ] Hoàn tiền có người nhận và căn cứ riêng; chỉ xác nhận đã chi khi có đối soát cuối.
- [ ] Có thông báo đúng trạng thái và gói bàn giao cho các nhóm còn việc phải làm.
- [ ] Các nhánh ngoại lệ được thử độc lập, số học đối chiếu được và không trộn quy tắc sản phẩm thật vào ca giả lập.

## 18. Kết luận

Ca khôi phục được giải đúng không phải vì tìm được một ngày chung để điền vào mọi màn hình. Kết quả phải đồng thời giải thích **10,1 triệu nguồn thu**, **9,8 triệu nghĩa vụ**, **0,3 triệu hoàn dư**, hai lịch bảo vệ và các quyết định quyền lợi nối với đúng sự kiện.

Một mô hình chắc giữ được ba ranh giới: nhận tiền khác chấp thuận; chấp thuận khác việc mọi quyền lợi đã qua chờ; tổng được duyệt khác tiền đã thanh toán. Khi thêm chứng từ hoặc có hai hồ sơ cùng dùng một quỹ, các ranh giới đó giúp giữ đúng quyền lợi, số còn phải xử lý và lịch sử có thể kiểm chứng.

## 19. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21). Dùng xác định phạm vi quy định về khôi phục trong đóng phí nhân thọ, không dùng như một quyết định tự động cho ca.
2. [Sun Life — SUN–Sống Chủ Động, Quy tắc và Điều khoản, Điều 10.1–10.2](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/sun-song-chu-dong-quy-tac-dieu-khoan.pdf#page=11). Ví dụ về điều kiện và thời điểm chấp thuận của một sản phẩm cụ thể.
3. [Manulife — Xanh Tương Lai, phiên bản phí ổn định, Điều 22.2 và phần định nghĩa](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-tuong-lai-phi-on-dinh/quy_tac_dieu_kien_dieu_khoan_san_pham.pdf#page=15). Ví dụ phân biệt phạm vi khôi phục và cách ghi ngày trong xác nhận; không gán mức phí hoặc công thức ca giả lập cho sản phẩm.
