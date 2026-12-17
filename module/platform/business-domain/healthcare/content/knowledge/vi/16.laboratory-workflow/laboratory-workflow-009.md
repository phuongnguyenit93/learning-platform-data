# Theo dõi tiến độ từng xét nghiệm khi cùng dùng một mẫu

> **Trọng tâm bài học:** Theo dõi từng bản ghi công việc bằng nguồn, phiên bản, chủ trách nhiệm và mốc chốt riêng, dù nhiều yêu cầu cùng tham chiếu một thẻ. **Nguyên tắc cốt lõi:** Trạng thái nhóm chỉ là kết quả tổng hợp có mẫu số; nó không được ghi đè trạng thái dòng con, thay bằng chứng phát hành tài liệu hoặc thay sổ tiền.

## Mục tiêu học tập

- Phân biệt mã dùng chung với từng yêu cầu, từng công việc và từng tài liệu đầu ra.
- Thiết kế bảng tiến độ đúng hạt dữ liệu, có nguồn, phiên bản, người chịu trách nhiệm và thời điểm chốt.
- Xử lý sự kiện đến muộn, gửi lặp, bản nguồn đính chính và thay đổi phạm vi mà không mất lịch sử.
- Kiểm chứng riêng bốn kết luận: mọi công việc đã kết luận, nghĩa vụ hiện hành đã hoàn thành, đầu ra đã phát hành đủ và tiền đã tất toán.
- Tính và đối chiếu số yêu cầu, số công việc, số tài liệu/phiên bản và tiền của từng bên mà không nhân đôi theo tham chiếu chung.

## Phạm vi: cùng một tham chiếu không có nghĩa cùng một tiến độ

Trong hệ thống vận hành y tế, nhiều yêu cầu có thể cùng tham chiếu một bản ghi được gọi là “mã mẫu”. Nếu màn hình chỉ giữ một cột trạng thái ở bản ghi chung ấy, việc một dòng đã hoàn thành dễ khiến mọi dòng còn lại cùng chuyển sang màu xanh. Bộ phận tiếp nhận có thể báo đã đủ đầu ra trong khi một công việc vẫn chờ, hoặc viện phí có thể tính thêm chỉ vì bản kết quả được sửa phiên bản.

Bài này thuộc chương **Luồng xét nghiệm** của `BUSINESS_DOMAIN_HEALTHCARE`. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`; ở đây chỉ áp dụng vào ranh giới giữa hồ sơ, lịch hẹn, lượt, chỉ định, công việc, bản kết quả và viện phí/bảo hiểm. Trọng tâm là theo dõi **từng bản ghi công việc** và đối soát bằng chứng của nó, không phải cách thực hiện dịch vụ.

> **Giới hạn bắt buộc:** Mọi hồ sơ, vai trò, mã, thời điểm và số tiền trong bài đều giả lập. Người học chỉ làm việc với **thẻ giấy phi sinh học và bản ghi điện tử mô phỏng**. Liên kết giữa các yêu cầu với thẻ được cung cấp sẵn như dữ kiện đã được nguồn có thẩm quyền xác nhận. Bài không mô tả mẫu thật, tác nhân, vật liệu, tiêu chí hoặc thông số chuyên môn; không hướng dẫn lấy, chia, xử lý, lưu giữ, vận chuyển, thực hiện xét nghiệm, chẩn đoán hay điều trị. Các trạng thái chuyên môn, nếu xuất hiện dưới dạng tên trong dữ liệu nguồn, chỉ được tiếp nhận như bằng chứng có thẩm quyền, không được suy diễn từ nội dung kết quả.

## Một chuỗi dữ liệu có nhiều đối tượng độc lập

### Không chọn mã thẻ làm khóa duy nhất của bảng tiến độ

Trong bài, `THE-M09` chỉ định danh một bản ghi thẻ giấy mô phỏng. Nó không định danh tất cả những việc cần được theo dõi. Nếu bảng dùng khóa duy nhất là `THE-M09`, ba công việc sẽ giành nhau một ô trạng thái, một người phụ trách và một thời điểm hoàn tất. Khi công việc thứ hai cập nhật, bằng chứng của công việc thứ nhất có thể bị ghi đè.

Hạt dữ liệu cần nói rõ: **một dòng tiến độ đại diện cho một công việc xác định, trong một phạm vi yêu cầu xác định**. Các quan hệ với thẻ, phiếu, lượt và tài liệu được lưu dưới dạng tham chiếu, không thay cho mã công việc.

| Đối tượng | Câu hỏi được trả lời | Mã giả lập | Không được suy ra |
|---|---|---|---|
| Hồ sơ đại diện chủ thể | Dữ liệu đang nói về hồ sơ quy ước nào? | `HS-M09` | Cùng tên là cùng người hoặc được phép gộp hồ sơ |
| Lịch hẹn | Khung phục vụ nào đã được bố trí? | `LH-M09` | Đã có hoạt động hoặc đã có kết quả |
| Lượt | Ngữ cảnh tiếp nhận/phục vụ nào chứa các yêu cầu? | `LK-M09` | Mọi công việc và nghĩa vụ tiền cùng kết thúc |
| Phiếu nhóm | Những dòng nào từng được tập hợp trên một phiếu? | `PH-M09` | Một phiếu luôn có một trạng thái hoặc một đầu ra duy nhất |
| Yêu cầu/chỉ định | Phạm vi nào đã được vai trò có thẩm quyền cho phép? | `YC-A`, `YC-B`, `YC-C` | Có yêu cầu là đã bắt đầu làm |
| Bản ghi thẻ chung | Các quan hệ được cung cấp đang tham chiếu mã nào? | `THE-M09` | Thẻ quyết định trạng thái của từng công việc |
| Liên kết có phiên bản | Yêu cầu nào được xác nhận tham chiếu thẻ nào, theo căn cứ nào? | `LKET-A/v1` | Một liên kết tồn tại sẽ có hiệu lực vĩnh viễn |
| Công việc | Ai nhận trách nhiệm ghi nhận tiến độ của một phần yêu cầu? | `CV-A`, `CV-B`, `CV-C` | Nhận việc là đã hoàn thành hoặc đã phát hành đầu ra |
| Tài liệu đầu ra | Bản dữ liệu nào được nguồn phát hành cho yêu cầu nào? | `TL-A/v1`, `TL-B/v1` | Bản sửa tạo thêm một dịch vụ |
| Dòng phí/giao dịch tiền | Nghĩa vụ và tiền đã nhận, đã hoàn tới đâu? | `PG-A`, `THU-NB-09`, `HOAN-09` | Đã thu tiền là đã có tiến độ hợp lệ |

Sơ đồ dưới đây chỉ thể hiện quan hệ dữ liệu của ca học tập; không mô tả luồng vật lý hay thao tác chuyên môn.

```mermaid
flowchart LR
    H[Hồ sơ giả lập] --> E[Lượt giả lập]
    E --> A[Yêu cầu A]
    E --> B[Yêu cầu B]
    E --> C[Yêu cầu C]
    A --> LA[Liên kết A có phiên bản]
    B --> LB[Liên kết B có phiên bản]
    C --> LC[Liên kết C có phiên bản]
    LA --> M[Bản ghi thẻ phi sinh học chung]
    LB --> M
    LC --> M
    A --> TA[Công việc A]
    B --> TB[Công việc B]
    C --> TC[Công việc C]
    TA --> RA[Tài liệu A và phiên bản]
    TB --> RB[Tài liệu B và phiên bản]
    A --> F[Sổ phí và phân bổ riêng]
    B --> F
    C --> F
```

### Nhóm theo thẻ là một cách nhìn, không phải chủ sở hữu trạng thái

Người dùng có thể cần mở `THE-M09` để xem các yêu cầu liên quan. Đó là một **góc nhìn tổng hợp**. Nguồn trạng thái của `CV-A` vẫn là bộ phận chịu trách nhiệm cho `CV-A`; nguồn phát hành `TL-A` vẫn là đơn vị được phép phát hành tài liệu đó. Màn hình nhóm không được tự viết ngược “đã hoàn thành” vào các dòng con chỉ để khớp trạng thái đầu nhóm.

Một công việc đổi chủ cũng không làm thay đổi các liên kết thẻ đã được xác nhận. Ngược lại, một liên kết bị đính chính chưa chắc thay đổi tiến độ thực tế đã được nguồn công việc xác nhận. Hai luồng cần phối hợp bằng hồ sơ ngoại lệ và quyết định đúng quyền, không dùng thao tác kéo-thả một dòng để thay mọi quan hệ.

## Tách các chiều trạng thái trước khi thiết kế màu sắc

Một cờ `done = true` không đủ mô tả vận hành. Trong mô hình học tập, mỗi dòng được đọc ít nhất theo năm chiều dưới đây. Tên trạng thái là thiết kế nội bộ của tình huống, không mặc nhiên là mã chuẩn FHIR hay chính sách của mọi cơ sở.

| Chiều | Ví dụ trạng thái nội bộ | Nguồn có quyền xác nhận | Ý nghĩa cần giữ |
|---|---|---|---|
| Hiệu lực yêu cầu | Nháp, có hiệu lực, đang đề nghị thay đổi, đã rút có hiệu lực | Vai trò quản lý yêu cầu theo phân công | Phạm vi nào hiện còn phải theo dõi |
| Công việc | Chờ nhận, đã nhận, đang xử lý bản ghi, tạm chờ, hoàn thành, kết thúc do hủy | Chủ công việc hoặc nguồn được ủy quyền | Việc nào đã có kết luận có căn cứ |
| Liên kết dữ liệu | Chờ đối chiếu, được xác nhận, có bất đồng, được đính chính | Vai trò quản trị liên kết | Quan hệ nào được phép dùng trong ảnh chụp hiện hành |
| Tài liệu đầu ra | Chưa có, bản nháp, đã phát hành, được thay bằng bản mới | Nguồn phát hành tài liệu | Đầu ra nào thực sự được phép sử dụng và phiên bản nào hiện hành |
| Tài chính | Chờ đối soát, nghĩa vụ đã ghi, đã thu một phần, chờ hoàn, còn phải thu | Nguồn viện phí và giao dịch | Tiền không thay thế bằng chứng tiến độ |

Ví dụ: `CV-B` hoàn thành nhưng `TL-B/v1` vẫn là bản nháp. Dòng có thể hiển thị “công việc đã hoàn thành; tài liệu chưa phát hành”, không bị ép quay lại “đang làm” chỉ để đồng nhất hai trục. Việc theo dõi phát hành vẫn cần chủ và hạn rà soát hành chính riêng.

Ví dụ khác: `YC-C` đã rút có hiệu lực và `CV-C` kết thúc do hủy. Dòng này là **đã kết luận**, không phải **đã thực hiện thành công**. Nó vẫn có thể có hồ sơ điều chỉnh viện phí đang mở. Không xóa C khỏi lịch sử để biến bảng ba dòng thành bảng hai dòng không giải thích được nguồn tiền ban đầu.

### Tách đề nghị thay đổi khỏi thay đổi đã có hiệu lực

Người dùng bấm đề nghị hủy C chỉ tạo một yêu cầu cần xử lý. Trạng thái hiện hành của C không tự chuyển sang kết thúc do hủy. Mô hình cần giữ:

- Người đề nghị, lý do quản trị được phép ghi và phiên bản họ đang thấy.
- Người có quyền phê duyệt hoặc từ chối, phạm vi quyết định và căn cứ nguồn.
- Xác nhận của nguồn công việc về tình trạng đã được biết tới mốc quyết định.
- Điểm thay đổi có hiệu lực, trước/sau và các thông báo cần đối soát.

Nếu có hai nguồn mâu thuẫn, hệ thống mở ngoại lệ có người phụ trách. Không tự chọn bản dễ làm đẹp tiến độ hoặc điều chỉnh tiền trước khi có căn cứ. Bài không đưa ra quyết định chuyên môn trong trường hợp tranh chấp.

## Hợp đồng của một dòng tiến độ

Để một báo cáo có thể kiểm tra lại, BA cần đặc tả đủ dữ liệu cho cả trạng thái và mức độ tin cậy của cách phản ánh trạng thái ấy.

| Nhóm dữ liệu | Trường gợi ý trong ca học tập | Kiểm tra cần có |
|---|---|---|
| Khóa dòng | Cơ sở nguồn, mã yêu cầu, mã công việc, phạm vi phần việc | Không dùng riêng mã thẻ hoặc tên dịch vụ để hợp nhất |
| Ngữ cảnh | Mã hồ sơ, lượt, phiếu nhóm | Đúng liên kết đã xác nhận; không tự đổi hồ sơ khi thấy lệch |
| Liên kết chung | Mã thẻ, mã/phiên bản liên kết, căn cứ xác nhận | Dùng đúng phiên bản tại mốc chốt |
| Trạng thái công việc | Giá trị nguồn, giá trị hiển thị đã ánh xạ, phiên bản nguồn | Không dịch mọi trạng thái cuối thành “thực hiện xong” |
| Trách nhiệm | Hàng đợi, chủ đã nhận, đầu mối dự phòng | Nhóm được giao khác cá nhân đã nhận |
| Thời gian | Lúc sự kiện có hiệu lực, lúc nguồn ghi, lúc trung tâm nhận | Không lấy lúc nhận thay cho mọi mốc khác |
| Tài liệu | Mã tài liệu, phiên bản, trạng thái phát hành, quan hệ thay thế | Một tài liệu nhiều phiên bản không thành nhiều dịch vụ |
| Bằng chứng | Mã sự kiện nguồn, quyết định liên quan, mã tương quan | Truy được nguồn; nhận lặp không tạo kết luận mới |
| Chất lượng phản ánh | Đã đối chiếu, chờ đồng bộ, bất đồng, thiếu nguồn | “Chưa biết” khác “chưa làm” |
| Tài chính tóm tắt | Dòng phí liên quan, thời điểm ảnh chụp, khoản còn mở | Chỉ người có quyền mới xem chi tiết cần thiết |
| Xử lý tiếp | Việc còn thiếu, người theo dõi, hạn rà soát giả lập | Không mất chủ khi bị chặn hoặc khi thay ca |

Mã phiên bản phải gắn với **đối tượng nào**. `CV-B/v3`, `LKET-B/v2` và `TL-B/v1` không phải ba cách gọi của cùng một phiên bản. Một cập nhật `TL-B` không được tự tăng tiến độ thực hiện hoặc thay phiên bản liên kết nếu nguồn tương ứng chưa có thay đổi.

Không cần hiển thị mọi trường cho mọi người. Báo cáo điều phối có thể cho xem mã, trạng thái và người phụ trách mà không kèm nội dung tài liệu chuyên môn. Mục đích theo dõi tiến độ không tự tạo quyền xem toàn bộ hồ sơ.

## Tiếp nhận sự kiện mà không viết lại sự thật theo thứ tự đường truyền

### Bốn câu hỏi cho mỗi thông báo

Khi một thông báo đến, hệ thống trong mô hình cần xác định:

1. **Đúng đối tượng không?** Mã nguồn có khớp công việc và phạm vi đã được xác nhận không?
2. **Đúng nguồn và quyền không?** Tài khoản hoặc hệ thống gửi có thẩm quyền nói về thay đổi này tại thời điểm liên quan không?
3. **Đúng phiên bản không?** Thông báo bổ sung, lặp, cũ hơn hay mâu thuẫn với dữ liệu đã biết?
4. **Tác động nào được phép?** Cập nhật công việc, cập nhật tài liệu, mở ngoại lệ hay chỉ ghi thêm dấu vết nhận lặp?

Chỉ sau các kiểm tra phù hợp mới tạo góc nhìn hiện hành. Không sửa sổ phí vì nhận được một sự kiện công việc nếu sự kiện ấy chưa phải căn cứ tài chính theo chính sách giả lập đã được duyệt.

### Gửi lại cùng một sự kiện

Một nguồn gửi `EV-B-START/v1` hai lần vì lần đầu không nhận phản hồi. Nếu mã nguồn, mã sự kiện, phiên bản và nội dung đều khớp, hệ thống liên kết lần nhận sau với sự kiện đã có. Số lần truyền tăng nhưng số lần bắt đầu và số công việc không tăng.

Nếu cùng khóa sự kiện nhưng nội dung khác, không im lặng ghi đè. Tạo bất đồng để nguồn có quyền xác minh. “Cùng mã” không đủ để bỏ qua một thay đổi nội dung; “cùng nội dung gần giống” cũng không đủ để xóa một sự kiện có định danh độc lập.

### Sự kiện cũ đến sau

Trung tâm đã nhận lúc 09:38 xác nhận `CV-B` đang xử lý, có hiệu lực nguồn từ 09:35. Đến 09:40 mới nhận một thông báo hợp lệ có thời điểm 09:02 rằng B đã nhận việc. Thông báo cũ vẫn có giá trị lịch sử nhưng không kéo trạng thái hiện hành trở lại “đã nhận”. Muốn thay kết luận hiện hành cần có một bản đính chính đúng quyền, không chỉ một thông báo được nhận muộn.

Thời điểm nguồn và thứ tự phiên bản phải được sử dụng cùng nhau theo hợp đồng tích hợp đã xác định. Nếu chúng mâu thuẫn và chưa đủ căn cứ, lưu cả thông tin và mở việc đối soát, không chọn theo thời gian của máy chủ cho thuận tiện.

### Đính chính khác nhận muộn

Nguồn có quyền có thể gửi bản đính chính `EV-B-END/v2` thay cho `v1`. Khi đó phải biết:

- Bản nào được sửa, lý do hành chính và ai phê duyệt.
- Sửa dữ kiện nào, từ thời điểm nào và ảnh hưởng tới ảnh chụp nào.
- Có cần mở lại việc theo dõi, cập nhật liên kết tài liệu hoặc đối soát phí không.
- Những kết luận cũ nào vẫn phải giữ vì đã từng được dùng đúng dữ liệu lúc ấy.

Nhận bản mới không có nghĩa xóa bằng chứng của bản cũ. Không sửa giờ hoàn tất trong ảnh chụp đã chốt mà không tạo bản báo cáo kế tiếp và ghi lý do.

## Tổng hợp tiến độ phải có mẫu số, không chỉ có phần trăm

### Ba mẫu số không được thay thế nhau

Trong ca có A, B và C, sau khi C được hủy đúng quyền:

| Chỉ số | Tử số | Mẫu số | Kết luận được phép |
|---|---|---|---|
| Công việc đã kết luận | Hoàn thành hoặc kết thúc do hủy | Tất cả ba công việc lịch sử thuộc phạm vi | Dùng để kiểm tra còn dòng chưa có kết luận không |
| Công việc còn nghĩa vụ đã hoàn thành | Chỉ công việc hoàn thành trong tập còn phải đáp ứng | A và B sau quyết định hủy C | Dùng cho tiến độ đáp ứng, không tính C như đã làm |
| Đầu ra cần phát hành đã phát hành | Các yêu cầu cần đầu ra và có bản phát hành hiện hành hợp lệ | A và B theo dữ kiện ca | Không suy ra từ trạng thái hoàn thành công việc |

Tại một mốc, ba tỷ lệ có thể lần lượt là `2/3`, `1/2`, `1/2`. Không có tỷ lệ nào “đúng hơn” để thay toàn bộ bảng. Chúng trả lời những câu hỏi khác nhau.

Một quy tắc tổng hợp giả lập có thể là: chỉ gắn nhãn **đã đủ đầu ra theo phạm vi hiện hành** khi A/B đều có bản phát hành hợp lệ và C đã có quyết định kết thúc phạm vi. Quy tắc này không khẳng định đã thông báo tới mọi người nhận hoặc đã tất toán viện phí; hai việc đó phải theo dõi riêng.

### Mẫu số thay đổi cũng là sự kiện có lịch sử

Trước khi C được rút có hiệu lực, tập nghĩa vụ có ba dòng. Sau quyết định, nó còn hai dòng nhưng lịch sử vẫn có ba. Báo cáo phải nêu:

- Phiên bản phạm vi trước và sau, ví dụ `PV-09/v1` và `PV-09/v2`.
- Quyết định làm thay đổi tập nghĩa vụ.
- Dòng bị loại khỏi mẫu số hiện hành và trạng thái lịch sử của nó.
- Thời điểm báo cáo bắt đầu áp dụng mẫu số mới.

Không được so tỷ lệ `1/3` hôm trước với `1/2` hôm sau rồi kết luận năng suất tăng nếu việc thay đổi chỉ do mẫu số. Khi cần phân tích vận hành, trình bày cả số tuyệt đối, lý do thay đổi và phân nhóm kết cục.

### Không biến thời hạn hành chính thành tiêu chí chuyên môn

Mỗi việc còn mở có một mốc rà soát do ca học tập quy định. Mốc này dùng để người theo dõi kiểm tra dữ liệu, hỏi đúng nguồn giả lập hoặc cập nhật tình trạng. Quá hạn không tự làm công việc hoàn thành; cũng không cho phép người điều phối suy ra mức khẩn cấp lâm sàng hoặc thay người có thẩm quyền ra quyết định.

Nếu thiếu thời điểm bắt đầu hoặc kết thúc đã xác nhận, hiển thị “chưa đủ dữ liệu để tính” thay vì mặc định bằng 0. Thời gian không có dữ liệu khác với thời gian thực hiện bằng 0 phút.

## Sản phẩm mẫu: ba yêu cầu cùng tham chiếu một thẻ mô phỏng

### Bộ dữ kiện đóng

Toàn bộ ca thuộc ngày giả lập **21/06/2030**, múi giờ **UTC+07:00**. Tất cả giờ dùng cùng múi giờ này. Không có hoạt động thực tế nào cần được tổ chức.

- Hồ sơ `HS-M09`, lịch `LH-M09`, lượt `LK-M09`, phiếu nhóm `PH-M09` có ba yêu cầu `YC-A`, `YC-B`, `YC-C`.
- Cả ba tham chiếu bản ghi thẻ giấy phi sinh học `THE-M09` qua `LKET-A/v1`, `LKET-B/v1`, `LKET-C/v1`. Đây là dữ kiện liên kết được xác nhận sẵn, không phải kết luận về một đối tượng thật.
- Mỗi yêu cầu trong ca có đúng một công việc cần theo dõi: `CV-A`, `CV-B`, `CV-C`. Không có phân rã thêm công việc hoặc lần thực hiện mới trong ca.
- Nguồn A chịu trách nhiệm về `CV-A`; nguồn B chịu trách nhiệm về `CV-B`; nguồn C xác nhận tiến trình `CV-C`. Điều phối `DP-09` theo dõi toàn nhóm, không được tự phát hành tài liệu hoặc sửa trạng thái nguồn.
- `NV-A` và `NV-B` là chủ công việc đã được phân công hợp lệ; `DP-09` giữ việc theo dõi những phản hồi còn thiếu. Các mã chỉ là vai trò mô phỏng.
- Theo giả định phạm vi hiện hành, A và B cần tài liệu đầu ra riêng. C được hủy có hiệu lực qua quyết định `QD-C09/v1`; nguồn có quyền đã xác nhận chưa có sự kiện bắt đầu cần ghi nhận cho C. Không cần tài liệu đầu ra cho C sau quyết định này.
- Tài liệu chỉ có siêu dữ liệu về định danh, phiên bản và trạng thái phát hành; bài không chứa hay diễn giải nội dung chuyên môn.

### Dòng thời gian nguồn và thời điểm trung tâm nhận

| Mốc hiệu lực giả lập | Trung tâm nhận | Bằng chứng | Dữ kiện nguồn hợp lệ | Cách phản ánh đúng |
|---|---|---|---|---|
| 08:50 | 08:50 | `BASE-09/v1` | Ba yêu cầu và liên kết v1 đã có trong phạm vi | Ba dòng riêng, không một ô tiến độ cho thẻ |
| 09:00 | 09:00 | `EV-A-ACK/v1` | NV-A nhận CV-A | Chủ A rõ; chưa nói A hoàn thành |
| 09:02 | 09:40 | `EV-B-ACK/v1` | NV-B đã nhận CV-B | Trước khi biết, trung tâm ghi chờ phản ánh; sau nhận lưu mốc 09:02, không coi 09:40 là giờ nhận việc thực tế |
| 09:05 | 09:06 | `EV-A-START/v1` | CV-A bắt đầu theo xác nhận nguồn | Chỉ đổi trục công việc A |
| 09:10 | 09:10 | `REQ-C-CANCEL/v1` | Có đề nghị hủy C | C còn chờ kết luận; chưa giảm mẫu số |
| 09:15 | 09:16 | `QD-C09/v1`, `EV-C-CANCEL/v1` | C kết thúc do hủy có hiệu lực theo phạm vi ca | Giữ lịch sử C; phạm vi hiện hành chuyển sang A/B |
| 09:20 | 09:22 | `EV-A-END/v1` | CV-A hoàn thành | B vẫn riêng; chưa tự coi tài liệu A đã phát hành |
| 09:30 | 09:31 | `PUB-A/v1` | TL-A/v1 được phát hành | Chỉ A có tài liệu phát hành |
| 09:35 | 09:38 | `EV-B-START/v1` | CV-B bắt đầu | B là đang xử lý; khi ACK cũ đến 09:40 không hồi trạng thái |
| 10:00 | 10:03 | `EV-B-END/v1` | CV-B hoàn thành | Hai công việc cần làm đã hoàn thành, nhưng tài liệu B còn chờ |
| 10:15 | 10:17 | `PUB-A/v2` | TL-A/v2 sửa thông tin hành chính, thay v1; không hoạt động mới | Giữ hai phiên bản A, không thêm công việc hoặc phí |
| 10:30 | 10:31 | `PUB-B/v1` | TL-B/v1 được phát hành | A/B đã đủ tài liệu theo phạm vi, còn quyền xem/tiền theo sổ riêng |

Một người điều phối ở 09:32 không được dùng thông tin `EV-B-ACK` mà trung tâm tới 09:40 mới nhận để tuyên bố mình đã biết B nhận việc. Có thể phân biệt sự thật nguồn sau đối soát với thông tin sẵn có trong ảnh chụp cũ. Bản báo cáo chạy lại có quyền bổ sung kết luận mới nhưng phải giữ dấu vết dữ kiện cũ từng được thấy.

### Ảnh chụp tại 09:32

Mã ảnh chụp `SNAP-09/v1`, mốc nghiệp vụ và trích xuất đều 09:32. Các sự kiện đã nhận đến mốc được giữ nguyên như bảng.

| Dòng | Tiến độ công việc trung tâm đã biết | Tài liệu | Chủ theo dõi | Việc còn mở |
|---|---|---|---|---|
| A | Hoàn thành từ 09:20, nhận xác nhận 09:22 | TL-A/v1 đã phát hành | Nguồn A quản lý tài liệu; DP-09 theo dõi nhóm | Không cần làm lại A |
| B | Chưa có phản hồi nhận việc tại trung tâm; nguồn B chưa được đồng bộ đủ | Chưa có bản phát hành | DP-09 theo dõi phản hồi với nguồn B | Cần đối soát nguồn; không kết luận B chưa làm hay đã hoàn thành |
| C | Kết thúc do hủy có hiệu lực 09:15 | Không yêu cầu sau QD-C09/v1 | DP-09 theo dõi viện phí liên quan | Điều chỉnh tiền chưa tự coi hoàn thành |

Tập nghĩa vụ hiện hành là A/B. Bảng chỉ đủ kết luận đã biết A hoàn thành; B còn thiếu phản ánh. Có thể ghi:

- Số công việc lịch sử: 3; đã có kết luận tại trung tâm: 2, gồm 1 hoàn thành và 1 hủy.
- Công việc còn nghĩa vụ được biết là hoàn thành: 1/2.
- Tài liệu phải có theo phạm vi và đã phát hành: 1/2.
- Chất lượng phản ánh của B: thiếu nguồn; không dùng màu đỏ để khẳng định B chưa bắt đầu trong thực tế.

Nhãn tổng hợp phù hợp là **còn công việc/đầu ra cần theo dõi**, kèm B và chủ xử lý. Không gắn “thẻ đã hoàn tất” rồi truyền nhãn đó xuống cả ba dòng.

### Ảnh chụp tại 10:05 và tài liệu sửa tới sau

Tại 10:05, trung tâm đã nhận sự kiện hoàn thành B. Khi chạy `SNAP-09/v2`:

| Chỉ số | Kết quả tại 10:05 | Điều không được diễn giải thêm |
|---|---|---|
| Công việc có kết luận | 3/3: A/B hoàn thành, C hủy | Không nói có ba công việc được thực hiện thành công |
| Công việc hiện còn phải đáp ứng đã hoàn thành | 2/2 | Không thay cho bằng chứng tài liệu B phát hành |
| Đầu ra đã phát hành theo phạm vi | 1/2 | Không lấy TL-A làm đầu ra cho cả B chỉ vì chung thẻ |
| Tài liệu khác nhau đã biết | 1 tài liệu A, 1 phiên bản | Không lấy tài liệu B nháp làm đã phát hành |
| Việc theo dõi nhóm còn mở | Tài liệu B và các ngoại lệ tài chính chưa đủ bằng chứng | Không giữ A ở trạng thái đang làm để thể hiện việc thiếu tài liệu B |

`TL-A/v2` tới 10:17 chỉ đổi cách nhìn tài liệu A ở ảnh chụp tiếp theo. Mã tài liệu A không đổi, v1 còn trong lịch sử, v2 là bản hiện hành theo nguồn phát hành. Không tăng số dịch vụ, không nhân lại nghĩa vụ phí và không tự đổi `EV-A-END`.

Tại 10:31, A/B có hai tài liệu khác nhau với tổng ba phiên bản lịch sử: A v1, A v2, B v1. Góc nhìn hiện hành có A v2 và B v1. Có thể đóng việc **theo dõi đủ tài liệu theo phạm vi** khi đã đối chiếu đúng liên kết và quyền. Không kết luận mọi người nhận đã đọc tài liệu hoặc công nợ đã hết.

### Ca tiền độc lập với số trạng thái

Giả định viện phí đã xác nhận các mức sau cho mục đích học tập. NB là người bệnh giả lập, BH là bên chi trả giả lập; không phải giá hoặc quyền lợi thực tế. Không có thuế, phí cổng, số dư ngoài phạm vi hoặc khoản phải trả nhà cung cấp trong ca.

| Dòng nguồn | Phí ban đầu | NB chịu | BH chịu | NB đã nộp | BH thực nhận |
|---|---:|---:|---:|---:|---:|
| PG-A cho YC-A | 400.000 | 160.000 | 240.000 | 160.000 | 120.000 |
| PG-B cho YC-B | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| PG-C cho YC-C | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| **Tổng ban đầu** | **1.200.000** | **480.000** | **720.000** | **480.000** | **120.000** |

Tất cả tiền đã nộp trong bảng đã được xác nhận và phân bổ đúng dòng. BH 120.000 chỉ phân bổ cho A. Không suy ra BH trả thêm cho B từ việc B hoàn thành; cũng không suy ra NB có nghĩa vụ mới khi A có v2.

Theo QD-C09/v1 và chính sách giả lập không phí hủy, viện phí ghi `DC-C09 = -500.000` lúc 09:45, gồm giảm NB 200.000 và giảm BH 300.000. Khoản NB đã nộp cho C trở thành phần phải xử lý hoàn cho người có quyền nhận. Quyết định duyệt hoàn lúc 09:50 chưa phải tiền đã chi; `HOAN-09` chỉ được xác nhận thành công lúc 10:12, sau giai đoạn phản hồi chưa rõ kết quả.

| Thành phần đối soát | Sau giảm phí, trước bằng chứng hoàn | Sau hoàn thành công |
|---|---:|---:|
| Phí ròng hiện hành | 700.000 | 700.000 |
| Nghĩa vụ NB hiện hành | 280.000 | 280.000 |
| Nghĩa vụ BH hiện hành | 420.000 | 420.000 |
| NB thực nộp lũy kế | 480.000 | 480.000 |
| NB đã hoàn được xác nhận | 0 | 200.000 |
| NB thu ròng theo sổ | 480.000 | 280.000 |
| BH thực nhận | 120.000 | 120.000 |
| Tổng tiền thuần theo bằng chứng hiện có | 600.000 | 400.000 |
| BH còn phải thu | 300.000 | 300.000 |
| NB còn phải hoàn | 200.000 | 0 |

Hai phép đối chiếu:

```text
Trước bằng chứng hoàn: 700.000 = 600.000 + 300.000 - 200.000
Sau hoàn thành công:  700.000 = 400.000 + 300.000
Phân bổ nghĩa vụ:      700.000 = 280.000 NB + 420.000 BH
BH còn phải thu:       420.000 - 120.000 = 300.000
```

Trong giai đoạn phản hồi hoàn chưa rõ, số theo sổ chưa được ghi giảm nhưng không được khẳng định hệ thống chi chắc chắn chưa chuyển tiền. Tài chính phải tra giao dịch gốc, giữ số đang xử lý và không tạo lệnh mới chỉ để thử lại. Không đưa trạng thái công việc B quay lùi vì hoàn C chưa kết thúc.

Sau cùng, sổ tiến độ có 3 công việc lịch sử, 2 hoàn thành và 1 hủy; sổ tài liệu có 2 tài liệu/3 phiên bản; sổ phí có 3 dòng gốc cùng 1 điều chỉnh; sổ tiền có thu NB/BH và hoàn NB với chứng từ riêng. Đây là bốn cách đếm khác nhau. Không lấy một trong bốn số làm tổng chung của mọi báo cáo.

### Gói đầu ra cuối ca và các quyết định thiết kế

Đầu ra nghiệm thu là **bộ bảng quản trị bản ghi** dưới đây, đi cùng sổ sự kiện, chuỗi tài liệu và sổ tiền đã nêu; không phải nội dung của một dịch vụ chuyên môn. Bản tổng hợp tiếp theo có mã `SNAP-09/v3`, chốt và trích xuất lúc **10:31 ngày 21/06/2030 UTC+07:00**, dùng phạm vi `PV-09/v2` sau quyết định hủy C. Bản này không ghi đè `SNAP-09/v1` hay `SNAP-09/v2`.

| Dòng quản trị | Kết luận công việc và căn cứ | Tài liệu hiện hành | Người/nguồn chịu trách nhiệm | Kết luận giới hạn |
|---|---|---|---|---|
| YC-A / CV-A / LKET-A/v1 | Hoàn thành theo EV-A-END/v1 | TL-A/v2 theo PUB-A/v2; v1 vẫn trong lịch sử | Nguồn A; DP-09 theo dõi nhóm | Một công việc, một tài liệu, hai phiên bản lịch sử |
| YC-B / CV-B / LKET-B/v1 | Hoàn thành theo EV-B-END/v1 | TL-B/v1 theo PUB-B/v1 | Nguồn B; DP-09 theo dõi nhóm | Một công việc, một tài liệu, một phiên bản lịch sử |
| YC-C / CV-C / LKET-C/v1 | Kết thúc do hủy theo QD-C09/v1 và EV-C-CANCEL/v1 | Không cần theo phạm vi sau hủy | Nguồn C xác nhận kết cục; viện phí giữ chứng từ giảm/hoàn | Không tính là hoàn thành thành công và không xóa dòng lịch sử |

Kèm bảng dòng là các tổng kiểm soát có nhãn rõ ràng:

| Trục kiểm soát | Giá trị được phép công bố trong ca | Bằng chứng để kiểm lại |
|---|---|---|
| Kết cục lịch sử | 3/3 đã kết luận = 2 hoàn thành + 1 hủy | Ba công việc và các sự kiện kết luận riêng |
| Nghĩa vụ hiện hành | 2/2 hoàn thành | PV-09/v2, QD-C09/v1 và công việc A/B |
| Đầu ra bắt buộc | 2/2 đã phát hành | PUB-A/v2, PUB-B/v1, liên kết đúng YC-A/YC-B |
| Định danh và phiên bản tài liệu | 2 tài liệu khác nhau / 3 phiên bản lịch sử / 2 phiên bản hiện hành | A v1 → A v2; B v1 |
| Phí và tiền sau hoàn được xác nhận | 700.000 = 400.000 tiền thuần + 300.000 BH còn phải thu; NB còn phải hoàn 0 | Dòng phí, DC-C09, thu gốc và HOAN-09 thành công |
| Phạm vi được đóng | Theo dõi đủ tài liệu theo phạm vi hiện hành | Không đồng nghĩa đã thu hết tiền hoặc mọi người nhận đã đọc tài liệu |

Ba quyết định thiết kế cần giải thích khi bàn giao:

1. **Khóa dòng ở công việc, thẻ chỉ để tham chiếu.** Nhờ vậy cập nhật A không tác động B/C, còn liên kết bị đính chính có thể được đối soát riêng. Tổng nhóm đọc từ dòng con đã xác nhận, không là nguồn ghi trạng thái cho chúng.
2. **Lưu hai mốc thời gian và phiên bản nguồn riêng.** Mốc hiệu lực cho biết nguồn xác nhận điều gì xảy ra khi nào; mốc nhận xác định trung tâm đã biết gì khi chốt báo cáo. Nhờ vậy sự kiện B đến muộn bổ sung lịch sử mà không làm ảnh chụp 09:32 giả vờ biết trước.
3. **Tách sổ tài liệu và sổ tiền khỏi trục công việc.** TL-A/v2 chỉ thay bản hiện hành trong cùng chuỗi; giảm phí C và hoàn C có bằng chứng riêng. Nhờ vậy bản sửa không tạo công việc/phí mới và hoàn tất tiến độ không che công nợ BH.

**Nhánh ngoại lệ đã đi hết trong ca:** tại 09:32, thiếu phản hồi B là ngoại lệ thiếu nguồn có DP-09 theo dõi, không phải kết luận B chưa làm. Khi nhận ACK lúc 09:40, hệ thống lưu mốc nguồn 09:02 nhưng giữ trạng thái đang xử lý đã biết từ START; ảnh chụp cũ còn nguyên. Tương tự, hồ sơ hoàn chỉ được đóng khi HOAN-09 có xác nhận thành công lúc 10:12; trước đó không phát lệnh thứ hai và không công bố đã hoàn. Nếu thiếu căn cứ đúng quyền cho một trong hai nhánh, giữ ngoại lệ mở, chủ và hạn rà soát thay vì tự chọn kết luận.

## Quyền truy cập và trách nhiệm không đi theo tham chiếu chung

### Mẫu phân quyền của tình huống học tập

| Vai trò giả lập | Được làm | Không được suy ra quyền |
|---|---|---|
| DP-09 điều phối nhóm | Xem mã việc, trạng thái đã phản ánh, đầu mối, thời điểm và ngoại lệ trong phạm vi được giao | Không sửa trạng thái nguồn hoặc phát hành tài liệu |
| NV-A/NV-B chủ công việc | Ghi nhận dữ kiện công việc đúng phạm vi được giao, phản hồi đối soát | Không đổi liên kết hồ sơ của dòng khác hoặc điều chỉnh viện phí |
| Nguồn phát hành A/B | Tạo và xác nhận phiên bản tài liệu theo quyền, liên kết đúng yêu cầu | Không tự gộp toàn bộ tài liệu chỉ vì cùng thẻ |
| Quản trị liên kết | Xác minh và đính chính tham chiếu sau quyết định đúng quyền | Không viết lại tiến độ chuyên môn hoặc tự chuyển tiền |
| Viện phí | Xem dữ kiện cần thiết, ghi điều chỉnh và phân bổ theo phê duyệt | Không sửa tài liệu nguồn để tạo căn cứ tính phí |
| Người duyệt hoàn/thu ngân | Duyệt/chi theo phân quyền, tham chiếu thu gốc và người có quyền nhận | Không dùng quyền xem tiến độ để bỏ qua phê duyệt tài chính |
| Kiểm tra nội bộ | Đọc dấu vết và ảnh chụp trong phạm vi được cho phép | Không có quyền sửa vì được xem báo cáo |

Một người thấy `THE-M09` chưa mặc nhiên được mở TL-A/TL-B. Liên kết chung chỉ giúp định vị quan hệ; kiểm tra quyền vẫn cần thực hiện trên đúng tài liệu, hành động, mục đích và thời hạn áp dụng.

Khi người theo dõi bị thu hồi quyền xem một dòng, không gửi bản sao ngoài luồng để giúp họ “theo dõi tiếp”. Hệ thống cần giữ rõ chủ công việc hoặc đầu mối điều phối có quyền, mở ngoại lệ quyền nếu cần và bàn giao bằng xác nhận. Không làm việc vô chủ cũng không vượt quyền để tránh việc vô chủ.

### Thay ca và quá hạn

Thay DP-09 bằng DP-10 chỉ chuyển **việc theo dõi nhóm** khi DP-10 chấp nhận phạm vi, danh sách dòng còn mở và các thời điểm cần rà soát. NV-A/NV-B không tự đổi theo. Quyền tài liệu phải được đánh giá riêng, không kế thừa mọi quyền của người trước.

Thông báo quá hạn nên chứa mã dòng, trạng thái phản ánh, tuổi thông tin, người phụ trách và việc cần xác minh. Không đưa nội dung kết quả vào thông báo nhóm chỉ vì cần nhắc tiến độ. Nếu hết hạn rà soát mà chưa đủ nguồn, ghi quá hạn có chủ, không tự chuyển hoàn thành hoặc tự hủy.

## Lệch trạng thái phải trở thành hồ sơ có thể đóng bằng bằng chứng

Báo cáo lệch không nên chỉ là một danh sách màu đỏ. Mỗi ngoại lệ cần có mã, đối tượng/phiên bản bị ảnh hưởng, dữ kiện đang tranh chấp, nguồn cần xác minh, chủ theo dõi, hành động được phép, hạn rà soát và điều kiện đóng.

| Ngoại lệ | Cách hiểu đúng | Xử lý vận hành giả lập | Điều kiện đóng |
|---|---|---|---|
| B chưa có ACK tại trung tâm | Thiếu phản ánh, chưa đủ để kết luận B chưa nhận | DP-09 theo dõi sự kiện nguồn, giữ ảnh chụp cũ | Nhận/đối chiếu đúng sự kiện; hoặc nguồn có quyền xác nhận không tồn tại sự kiện nhận việc trong phạm vi đối soát, kèm căn cứ |
| A hoàn thành, B còn mở | Hai tiến độ hợp lệ khác nhau | Hiển thị từng dòng và tổng hợp có mẫu số | Không cần “sửa” để hai dòng giống nhau |
| C có đề nghị hủy nhưng thiếu quyết định | Phạm vi chưa đổi | Giữ C trong tập nghĩa vụ; theo dõi phê duyệt | Có quyết định và xác nhận hiệu lực đúng phiên bản |
| Tài liệu B chưa phát hành | Công việc B có thể đã xong nhưng đầu ra còn chờ | Mở/giữ việc theo dõi phát hành đúng nguồn | Có bản phát hành hợp lệ, đúng yêu cầu và quyền |
| Cùng sự kiện được gửi lại | Có thể là cùng một thay đổi với nhiều lần truyền | Tra khóa nguồn và kiểm nội dung, lưu dấu vết lần nhận | Một tác động hợp lệ duy nhất, không thêm phí/công việc |
| Cùng khóa nhưng nội dung khác | Bất đồng dữ liệu | Giữ hai thông tin và giao nguồn có quyền xác minh | Có kết luận/đính chính có nguồn, không mất bản trước |
| TL-A/v2 sửa metadata | Bản tài liệu mới trong cùng chuỗi | Giữ liên kết thay thế, cập nhật bản hiện hành theo quyền | Đối chiếu nơi sử dụng cần thiết, không sinh hoạt động mới |
| Một dòng liên kết sai thẻ | Bất đồng tham chiếu, không là quyền tự sửa tất cả | Tách dòng bị ảnh hưởng, quản trị liên kết xác minh | Quyết định đúng quyền, phiên bản mới và kiểm tra lại báo cáo liên quan |
| Hoàn C chưa rõ kết quả | Chưa đủ chứng từ tiền | Tài chính đối soát giao dịch gốc, không lệnh thứ hai | Xác nhận đáng tin cậy và đối chiếu đúng nguồn/người nhận |

Nếu bản tài liệu đã được nơi sử dụng tiếp nhận rồi có bản thay thế, trách nhiệm theo dõi cập nhật phải gắn với phiên bản mới. Biên nhận đã nhận v1 không được biến thành biên nhận v2. Khi chỉ có xác nhận truyền thành công, không nói người dùng đã đọc, hiểu hoặc sử dụng đúng bản.

## Báo cáo nên cho thấy trạng thái và chất lượng dữ liệu cùng lúc

### Màn hình theo công việc

Một dòng có thể hiển thị:

```text
CV-B | YC-B | THE-M09 (tham chiếu đã xác nhận)
Công việc: hoàn thành theo EV-B-END/v1, hiệu lực 10:00, nhận 10:03
Tài liệu: chưa có bản phát hành tại mốc chốt 10:05
Theo dõi tiếp: nguồn phát hành B; DP-09 kiểm tra phản hồi
Quyền xem: theo vai trò; không đính kèm nội dung tài liệu
Phạm vi ảnh chụp: SNAP-09/v2, chốt và lấy nguồn lúc 10:05 UTC+07:00
```

Cách trình bày này cho biết B đã hoàn thành ở trục nào và còn thiếu gì. Một nhãn “B đang làm” sẽ che mất bằng chứng hoàn thành; một nhãn “B đã đủ” sẽ che mất việc chưa phát hành. Không nhãn đơn lẻ nào thay thế được hai trục.

### Màn hình nhóm

Phần đầu nhóm nên có:

- Mã thẻ quy ước và phạm vi báo cáo, không đưa thông tin nhạy cảm không cần thiết.
- Ba dòng lịch sử; hai dòng còn nghĩa vụ; một dòng hủy có căn cứ.
- Số công việc hoàn thành và số tài liệu phát hành theo đúng mẫu số.
- Dòng đang thiếu phản ánh hoặc có bất đồng, tuổi dữ liệu và chủ theo dõi.
- Phiên bản phạm vi và mốc chốt/trích xuất.
- Liên kết tới sổ tài chính theo quyền, không dùng màu tiến độ thay cho số dư.

Bộ lọc “chỉ hiển thị dòng chưa xong” phải nói rõ lọc theo công việc hay tài liệu. Nếu A/B công việc đều xong nhưng B chưa có tài liệu, bộ lọc tài liệu vẫn phải hiển thị B. Nếu C tài chính còn mở, nó vẫn phải xuất hiện trong hàng đợi tài chính dù đã được loại khỏi mẫu số công việc cần làm.

### Xuất báo cáo và tránh nhân dòng

Một công việc có hai phiên bản tài liệu không được tạo hai dòng tiền khi ghép báo cáo. Thiết kế báo cáo nên:

1. Chọn đúng hạt dữ liệu cho từng bảng: công việc, tài liệu/phiên bản, phí, tiền.
2. Tổng hợp riêng tại hạt cần dùng trước khi nối.
3. Giữ bảng lịch sử phiên bản riêng, chọn bản hiện hành theo mốc nếu chỉ cần ảnh chụp.
4. Đối chiếu số khóa duy nhất và tổng kiểm soát trước/sau ghép.
5. Ghi rõ cột nào là số nguồn, cột nào là giá trị tổng hợp và chính sách ánh xạ nào được áp dụng.

Không sửa báo cáo bằng cách xóa những dòng có cùng số tiền. Hai dòng hợp lệ có thể trùng giá; ngược lại, hai bản ghi số tiền khác nhau vẫn có thể cùng phản ánh một nghĩa vụ bị ghi hai lần. Khóa nguồn và căn cứ mới giúp xác định.

## Nhật ký phải dựng lại được một kết luận tại một thời điểm

Cần phân biệt ba loại bằng chứng:

- **Sổ sự kiện công việc:** nguồn đã xác nhận dữ kiện nào, cho công việc/phiên bản nào, hiệu lực lúc nào, trung tâm biết từ lúc nào.
- **Nguồn gốc phiên bản:** bản dữ liệu hiện tại được tạo hoặc sửa từ đâu, do ai, dựa trên quyết định và phiên bản trước nào.
- **Nhật ký truy cập/thao tác:** ai xem, xuất, gửi, bị từ chối hoặc được phép thay đổi trong phạm vi nào.

Một bản ghi ví dụ về tiếp nhận dữ kiện hành chính có thể gồm:

```text
Mã tiếp nhận: RX-09-010
Nguồn: SYS-B-DEMO
Sự kiện: EV-B-END/v1
Đối tượng: CV-B/v4; yêu cầu YC-B/v1; liên kết LKET-B/v1
Hiệu lực nguồn: 21/06/2030 10:00 UTC+07:00
Trung tâm nhận: 21/06/2030 10:03 UTC+07:00
Kết luận: cập nhật trục công việc; không cập nhật trục phát hành tài liệu
Người/nguồn chịu trách nhiệm: nguồn B theo phân công có hiệu lực
Chuyển tiếp: việc theo dõi TL-B vẫn thuộc nguồn phát hành B; DP-09 theo dõi nhóm
Tác động tiền: không ghi giao dịch tiền từ sự kiện này
```

Đây là bản minh họa yêu cầu nghiệp vụ, không phải schema đầy đủ hoặc bản tin FHIR. Khi triển khai cần có chính sách nguồn tin cậy, quyền ghi, thời hạn lưu và kiểm tra toàn vẹn phù hợp; không lấy ví dụ làm kết luận pháp lý.

Để tra lại `SNAP-09/v1`, người kiểm tra phải thấy được dữ liệu v1 từng biết ở 09:32. Dữ kiện nhận lúc 09:40 có thể làm thay đổi bản chạy lại, nhưng không được xuất hiện như đã được biết trong bản gốc. Nếu phát hiện bản gốc sai do quy tắc tổng hợp, lưu quyết định sửa, phiên bản quy tắc và bản báo cáo mới; không lặng lẽ thay nội dung đã chốt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả quan sát được | Cách sửa cụ thể |
|---|---|---|
| Đặt một trạng thái trên THE-M09 cho mọi yêu cầu | A xong kéo B xong; không biết chủ từng dòng | Trạng thái nguồn theo công việc, nhóm chỉ tổng hợp có quy tắc |
| Dùng “đã kết luận” và “đã hoàn thành” như nhau | C bị tính thành đã thực hiện thành công | Phân loại kết cục và giữ mẫu số riêng |
| Lấy bản tài liệu A làm đủ cho B vì cùng tham chiếu | B biến mất khỏi danh sách đầu ra thiếu | Kiểm liên kết tài liệu–yêu cầu theo phạm vi được xác nhận |
| Lấy giờ nhận thông báo làm giờ sự kiện | Thời gian chờ sai, báo cáo cũ bị viết lại | Lưu cả hiệu lực nguồn, thời điểm ghi và lúc nhận |
| Cập nhật theo thứ tự đường truyền | ACK cũ kéo trạng thái B từ đang xử lý về đã nhận | Kiểm phiên bản và quan hệ sự kiện; mở bất đồng nếu thiếu căn cứ |
| Bản sửa A v2 tạo thêm một dòng thực hiện/phí | Tăng số dịch vụ và thu tiền không có hoạt động mới | Giữ chuỗi tài liệu, tính phí theo sự kiện có căn cứ riêng |
| Bỏ C khỏi mọi bảng sau khi hủy | Không giải thích được khoản đã thu và khoản hoàn | Giữ lịch sử; loại khỏi mẫu số hiện hành bằng quyết định có phiên bản |
| Xem thiếu phản hồi là chưa có hoạt động | Người dùng yêu cầu làm lại hoặc nhập lại không cần thiết | Hiển thị mức độ thiếu nguồn và giao người đối soát |
| Chốt tài chính theo màu xanh tiến độ | Báo thu đủ khi còn phải thu BH 300.000 | Sổ phí/tiền và tiêu chí đóng tài chính riêng |
| Gửi nội dung tài liệu cho nhóm để nhắc tiến độ | Vượt mục đích và quyền dữ liệu | Thông báo tối thiểu mã/việc/chủ/hạn; quyền xem nội dung riêng |
| Tự hoàn lần hai khi phản hồi chưa rõ | Có thể chi trùng cho cùng một khoản | Tra giao dịch gốc, giữ hồ sơ đang xử lý và dấu vết |
| Tính tỷ lệ không ghi phiên bản phạm vi | So sánh 1/3 và 1/2 như tăng năng suất | Ghi mẫu số, thay đổi phạm vi, kết cục và mốc chốt |

## Quy tắc nghiệp vụ và tiêu chí nghiệm thu gợi ý

Những tiêu chí dưới đây dùng cho mô hình giả lập, không phải chỉ dẫn xử lý hoạt động thực tế.

| Mã | Dữ kiện và thao tác | Kết quả quan sát được |
|---|---|---|
| AC-01 | A hoàn thành, B chưa có phản ánh đầy đủ, cùng THE-M09 | Chỉ A được biết là hoàn thành; B có nhãn thiếu nguồn và chủ theo dõi |
| AC-02 | Mới có REQ-C-CANCEL/v1, chưa QD-C09/v1 | C chưa bị loại khỏi mẫu số hiện hành, chưa giảm nghĩa vụ tiền |
| AC-03 | C kết thúc do hủy có căn cứ, A xong, B chưa xong | 2/3 đã kết luận, 1/2 hoàn thành trong phạm vi hiện hành; không ghi 2/3 đã thực hiện |
| AC-04 | Đã nhận EV-B-START/v1 rồi nhận ACK cũ có hiệu lực 09:02 | Lưu ACK như lịch sử, không hồi trạng thái hiện hành |
| AC-05 | Nhận lại cùng EV-B-END/v1 với nội dung không đổi | Chỉ một tác động hoàn thành, thêm dấu vết lần truyền, không thêm việc/phí |
| AC-06 | Cùng khóa sự kiện có nội dung khác | Có ngoại lệ nguồn/phiên bản, không im lặng ghi đè |
| AC-07 | B hoàn thành nhưng TL-B chưa phát hành | Công việc 2/2, đầu ra 1/2; vẫn thấy việc theo dõi TL-B |
| AC-08 | TL-A/v2 chỉ sửa hành chính, không hoạt động mới | Hai phiên bản A còn tra cứu, phí không tăng, công việc A không nhân đôi |
| AC-09 | Chốt ảnh chụp 10:05 trước khi nhận TL-A/v2 lúc 10:17 | Bản gốc 10:05 không giả đã biết v2; bản kế tiếp ghi nguồn mới |
| AC-10 | Đã giảm C, hoàn NB mới được duyệt | Phí ròng 700.000; tiền theo sổ 600.000; phải thu 300.000; phải hoàn 200.000 |
| AC-11 | HOAN-09 có xác nhận thành công rồi nhận lặp | Chỉ một lần hoàn 200.000; tiền thuần 400.000, BH còn 300.000 |
| AC-12 | Điều phối được xem tiến độ nhưng không nội dung TL-B | Xuất báo cáo chỉ có dữ liệu cần thiết; truy cập nội dung vượt quyền bị từ chối |
| AC-13 | DP-09 kết thúc ca, DP-10 chưa xác nhận nhận theo dõi nhóm | Giữ đầu mối theo quy trình, không biến B/TL-B thành việc không chủ |
| AC-14 | Ghép sổ công việc với hai phiên bản TL-A | Tổng công việc/tiền theo khóa không tăng; bảng phiên bản lịch sử vẫn đầy đủ |

Trước khi ký xác nhận một thiết kế, cần chạy cả trường hợp phản hồi đúng thứ tự và phản hồi nhận muộn. Một bản demo chỉ có A/B cùng hoàn thành cùng lúc rất khó bộc lộ lỗi tổng hợp theo thẻ chung.

## Bài thực hành

Các bài sau là các ca riêng, không cộng số lượng hoặc tiền vào PH-M09. Người học chỉ lập bảng và giải thích yêu cầu dữ liệu, không thao tác hệ thống thực tế.

### Bài A. Cùng tham chiếu, khác kết cục

Phiếu `PH-EX-A` có bốn yêu cầu Q1–Q4 cùng tham chiếu thẻ giấy phi sinh học `THE-EX-A`; quan hệ đã được xác nhận sẵn. Tại mốc 11:00:

- Q1 và Q2 có công việc hoàn thành và mỗi dòng có một tài liệu phát hành hợp lệ.
- Q3 có công việc hoàn thành, tài liệu mới là bản nháp.
- Q4 có quyết định kết thúc do hủy có hiệu lực, không cần đầu ra theo chính sách giả lập của ca.
- Không có công việc khác hoặc bất đồng liên kết.

Yêu cầu: lập ba chỉ số có tử số/mẫu số rõ ràng; liệt kê việc còn mở và chủ vai trò cần theo dõi. Giải thích vì sao “4/4 đã kết luận” không cho phép hiển thị “đã đủ mọi tài liệu”.

### Bài B. Bản tin cũ đến muộn và bản đính chính

Công việc `CV-EX-B` có bản nguồn v3 đang xử lý, hiệu lực 10:00, trung tâm nhận 10:01. Lúc 10:05, trung tâm nhận v2 đã nhận việc, hiệu lực 09:50. Lúc 10:10, nguồn gửi v4, tuyên bố đính chính một trường thời gian hành chính của v3 nhưng không thay kết luận đang xử lý; thông báo có quyết định đúng quyền và quan hệ thay thế. Ảnh chụp `SNAP-B/v1` đã chốt và trích xuất lúc 10:03.

Yêu cầu: mô tả cách lưu từng bản tin, trạng thái hiện hành và cách tạo ảnh chụp chạy lại. Chỉ ra dữ kiện nào không được làm xuất hiện như đã biết trong bản 10:03. Nêu dữ liệu phải yêu cầu thêm nếu v4 thiếu quan hệ tham chiếu tới v3.

### Bài C. Tiến độ xong nhưng tài chính còn mở

Ca `PH-EX-C` có hai yêu cầu L và M; cùng tham chiếu một thẻ giấy giả lập, mã/quan hệ đã hợp lệ. L hoàn thành, có tài liệu phát hành; M kết thúc do hủy, không hoạt động mới. Sau hủy, phạm vi giả lập chỉ yêu cầu tài liệu của L. Phí L 450.000, NB chịu 180.000, BH chịu 270.000. Phí M trước hủy 250.000, NB chịu 100.000, BH chịu 150.000; được duyệt giảm toàn bộ, không phí hủy. NB đã nộp 280.000; BH đã trả 70.000 và chỉ phân bổ cho L. Khoản hoàn NB mới được duyệt nhưng chưa có xác nhận giao dịch. Không có tiền hay nghĩa vụ khác.

Yêu cầu: tính phí ròng, nghĩa vụ từng bên, tiền theo sổ, phải thu và phải hoàn trước/sau hoàn thành công; ghi nhãn tiến độ và tài chính tách biệt. Nêu cách xử lý khi cùng thông báo thành công của khoản hoàn tới lần hai.

### Bài D. Mất một dòng sau khi ghép báo cáo

Bảng yêu cầu có Q-A và Q-B, mỗi dòng đúng một công việc. Q-A có tài liệu T-A/v1 rồi T-A/v2 sửa hành chính; Q-B chưa có tài liệu phát hành. Sổ phí hợp lệ có PG-A 200.000 và PG-B 300.000, mỗi dòng đúng một khoản; chưa có điều chỉnh. Báo cáo cũ nối yêu cầu với tất cả phiên bản tài liệu rồi chỉ lấy dòng có tài liệu. Kết quả Q-A xuất hiện hai lần, Q-B biến mất, tổng cột phí là 400.000.

Yêu cầu: xác định hai lỗi khác nhau của báo cáo; thiết kế các bảng ở đúng hạt dữ liệu, tổng kiểm soát và bằng chứng để chạy lại. Không sửa bằng cách đổi giá PG-A, xóa T-A/v1 hoặc tạo một tài liệu giả cho Q-B.

<details>
<summary>Đáp án gợi ý cho Bài thực hành A–D</summary>

**Bài A.** Có **4/4 công việc đã kết luận**, gồm 3 hoàn thành và 1 hủy; **3/3 công việc còn nghĩa vụ đã hoàn thành**; **2/3 đầu ra bắt buộc đã phát hành**. Q4 bị loại khỏi mẫu số nghĩa vụ/đầu ra sau quyết định có hiệu lực nhưng còn trong lịch sử. Q3 vẫn mở việc theo dõi phát hành, chủ là nguồn có quyền phát hành tài liệu Q3, điều phối giữ việc kiểm tra phản hồi. Không sửa Q1/Q2 để làm tỷ lệ nhóm đẹp hơn. Nhãn đúng là “công việc đã kết luận; còn thiếu tài liệu Q3”, vì bản nháp chưa là đầu ra phát hành. Dữ kiện không có sổ tiền nên không được kết luận tài chính đã đóng.

**Bài B.** Lưu v3 đang xử lý với mốc hiệu lực 10:00 / nhận 10:01; v2 đã nhận việc với mốc hiệu lực 09:50 / nhận 10:05 là lịch sử đến muộn, không hồi trạng thái. Nguồn gửi v4 lúc 10:10 nhưng đề chưa cho mốc trung tâm nhận; phải lưu mốc nhận thực tế, không tự lấy 10:10 làm giờ nhận. Trước khi nhận và đối chiếu v4, bản hiện hành vẫn là v3; sau khi v4 hợp lệ được áp dụng, bản hiện hành là v4 với trường hành chính được sửa nhưng kết luận vẫn đang xử lý. Giữ cả v2/v3/v4 cùng quan hệ thay thế và quyền của nguồn.

`SNAP-B/v1` tại 10:03 chỉ sử dụng thông tin v3 đã nhận, không đưa v2 hoặc v4 vào như thể trung tâm đã biết từ lúc ấy. Bản chạy lại phải có mã/phiên bản khác, ghi mốc sự thật cần xem, mốc trích xuất sau khi nhận các bản mới và căn cứ đính chính; vẫn giữ bản gốc. Nếu v4 thiếu quan hệ tới v3, yêu cầu nguồn xác nhận mã đối tượng/phiên bản được thay, trường trước–sau, mốc hiệu lực, căn cứ và quyền phê duyệt. Khi chưa đủ, giữ v4 ở hồ sơ bất đồng có chủ đối soát, chưa áp nó lên bản hiện hành. Cách này phân biệt nhận muộn với sửa dữ kiện mà không viết lại lịch sử đã công bố.

**Bài C.** Phí ban đầu 700.000, giảm toàn bộ M 250.000 nên phí ròng còn **450.000**. Nghĩa vụ hiện hành là NB **180.000** và BH **270.000**. BH đã trả 70.000 cho L nên còn phải thu **200.000**; khoản NB đã nộp cho M **100.000** là phải hoàn, không được bù chéo sang công nợ BH.

| Chỉ tiêu của riêng PH-EX-C | Trước xác nhận hoàn thành công | Sau xác nhận hoàn thành công |
|---|---:|---:|
| Phí ròng | 450.000 | 450.000 |
| Nghĩa vụ NB / BH | 180.000 / 270.000 | 180.000 / 270.000 |
| NB nộp lũy kế | 280.000 | 280.000 |
| NB đã hoàn được xác nhận | 0 | 100.000 |
| NB thu ròng theo sổ | 280.000 | 180.000 |
| BH thực nhận | 70.000 | 70.000 |
| Tổng tiền thuần theo bằng chứng | 350.000 | 250.000 |
| BH còn phải thu | 200.000 | 200.000 |
| NB còn phải hoàn | 100.000 | 0 |

Trước hoàn: `450.000 = 350.000 + 200.000 - 100.000`. Sau hoàn: `450.000 = 250.000 + 200.000`. Quyết định duyệt chưa phải chứng từ đã chi; phản hồi chưa rõ thì giữ hồ sơ theo dõi giao dịch gốc. Thông báo thành công lặp, đúng cùng nguồn/khóa/nội dung, chỉ thêm dấu vết lần nhận, không thêm một lần hoàn.

Tiến độ riêng của ca là **2/2 đã kết luận** gồm 1 hoàn thành/1 hủy, **1/1 nghĩa vụ hiện hành hoàn thành**, **1/1 tài liệu bắt buộc phát hành**. Có thể khép phạm vi theo dõi đầu ra, nhưng tài chính còn phải thu BH 200.000 kể cả sau khi đã hoàn NB. Không cộng các số này với ca PH-M09.

**Bài D.** Có hai lỗi độc lập: nối mọi phiên bản khiến Q-A bị nhân hai dòng phí; lọc bắt buộc có tài liệu khiến Q-B bị mất. Tổng 400.000 vừa thiếu dòng vừa lặp dòng, không phải bằng chứng chỉ thiếu 100.000 ở một nghĩa vụ. Giữ các bảng yêu cầu/công việc, tài liệu, phiên bản, dòng phí ở hạt riêng; tổng hợp phí đúng khóa trước khi nối, và giữ cả yêu cầu chưa có tài liệu khi xây góc nhìn tiến độ.

| Yêu cầu | Số công việc | Tài liệu hiện hành | Phí đúng theo khóa |
|---|---:|---|---:|
| Q-A | 1 | T-A/v2; v1 giữ ở lịch sử | 200.000 |
| Q-B | 1 | Chưa có tài liệu phát hành | 300.000 |
| Tổng kiểm soát | 2 | 1 tài liệu khác nhau; 2 phiên bản lịch sử | 500.000 |

Đối chiếu tập khóa Q-A/Q-B trước–sau ghép, số công việc, mã PG-A/PG-B và tổng 500.000; đồng thời kiểm chuỗi T-A/v1 → v2 còn nguyên. Bằng chứng chạy lại gồm mốc chốt/trích xuất, phiên bản nguồn, quy tắc chọn bản hiện hành và phiên bản báo cáo mới. Giữ bản báo cáo cũ cùng quyết định sửa để giải thích vì sao nó sai; không đổi giá, xóa v1 hoặc tạo tài liệu giả. Một lỗi nhân dòng và một lỗi loại mất dòng có thể che nhau ở tổng, nên phải kiểm cả định danh lẫn tiền.

</details>

## Câu hỏi BA cần chốt với các bên nghiệp vụ

Đây là danh sách quyết định cần thu thập khi đặc tả mô hình hành chính; không phải yêu cầu người học tự quyết quy trình dịch vụ thực tế.

1. Một dòng trên màn hình đại diện cho yêu cầu, công việc hay tài liệu? Có cho phép một yêu cầu nhiều công việc không?
2. Nguồn nào được quyền xác nhận từng trục, phiên bản nào là căn cứ và ai xử lý khi thiếu nguồn?
3. Các mã dùng chung có không gian cấp phát, quan hệ và lịch sử riêng thế nào?
4. Khi một dòng hủy có hiệu lực, mẫu số nào thay đổi và lịch sử nào vẫn phải giữ?
5. Hoàn thành công việc có yêu cầu đầu ra riêng không? Điều kiện phát hành và theo dõi nhận phiên bản nằm ở đâu?
6. Khi một tài liệu sửa hành chính, những báo cáo/người sử dụng nào cần được cập nhật và bằng chứng nào cho phép đóng việc?
7. Người điều phối được thấy những gì; quyền trên liên kết chung có làm lộ siêu dữ liệu của dòng khác không?
8. Mốc chốt, lúc trích xuất, dữ liệu nhận muộn và bản chạy lại được ghi nhận thế nào?
9. Sự kiện nào đủ căn cứ ghi phí, giảm nghĩa vụ, lập phải hoàn và xác nhận thực hoàn? Có được bù chéo giữa các bên không?
10. Những việc còn mở do ai giữ khi thay ca, hết quyền hoặc hết hạn rà soát?

## Câu hỏi tự kiểm tra

1. Nếu khóa dòng tiến độ chỉ là mã thẻ chung, hệ thống có thể mất trách nhiệm của từng công việc như thế nào?
2. Vì sao “đã kết luận” và “đã hoàn thành thành công” cần là hai nhóm kết cục khác nhau, kể cả khi mọi dòng đều có trạng thái cuối?
3. Sự kiện hợp lệ nhận sau mốc chốt khác với sửa lỗi quy tắc tổng hợp ở điểm nào? Có trường hợp nào cho phép âm thầm sửa báo cáo gốc không?
4. Tài liệu v2 đã phát hành có chứng minh người nhận v1 đã đọc v2 không? Cần phân biệt những loại bằng chứng nào?
5. Một người có quyền xem bảng nhóm có tự được xem tài liệu hoặc sửa nguồn không? Nguồn gốc phiên bản và nhật ký truy cập giúp kiểm tra hai câu hỏi khác nhau nào?
6. Nhãn “đã đủ đầu ra theo phạm vi” có đủ để đóng hàng đợi viện phí hay xem mọi bên đã hết nghĩa vụ không? Vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Một ô trạng thái/chủ/mốc trên mã chung sẽ bị lần cập nhật sau ghi đè, khiến trạng thái A bị dùng thay B và không còn xác định ai giữ từng việc. Cần khóa công việc theo nguồn và phạm vi; mã thẻ chỉ là tham chiếu/góc nhìn nhóm.
2. Trạng thái cuối gồm cả hoàn thành và kết thúc do hủy. Cả hai giúp kết luận việc còn mở hay không, nhưng chỉ hoàn thành đáp ứng nghĩa vụ cần thực hiện; do đó báo cáo phải ghi số kết cục cùng mẫu số hiện hành và lịch sử riêng.
3. Nhận muộn bổ sung bằng chứng nguồn mà trung tâm chưa có ở mốc cũ; lỗi tổng hợp là việc dùng sai quy tắc trên dữ kiện đã biết. Cả hai đều cần bản báo cáo mới có căn cứ thay đổi, mốc trích xuất và khả năng tra bản cũ. Không âm thầm sửa bản gốc đã chốt, vì sẽ mất khả năng dựng lại điều người dùng thực sự từng thấy.
4. Không. Bằng chứng phát hành v2, truyền/giao v2, nhận v2 và người dùng đã đọc là các xác nhận khác nhau theo chính sách mô phỏng. Biên nhận v1 không tự chuyển thành v2; việc còn thiếu phải gắn đúng phiên bản và chủ theo dõi.
5. Không; quyền phải được xét trên đúng đối tượng, hành động, mục đích và thời hạn. Nguồn gốc phiên bản trả lời bản dữ liệu được tạo/sửa từ đâu, do ai, dựa trên bản nào; nhật ký truy cập trả lời ai xem/xuất/thao tác, được phép hay bị từ chối. Có log không thay cho kiểm tra quyền trước thao tác.
6. Không. Nhãn đó chỉ xác nhận đầu ra bắt buộc đã phát hành đủ trong phạm vi đã nêu. Tài chính vẫn cần chứng từ phí, phân bổ, thu, giảm và hoàn riêng; trong PH-M09, đầu ra đủ vẫn còn phải thu BH 300.000. Không lấy màu tiến độ làm bằng chứng hết công nợ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi dữ kiện thực hành chỉ là bản ghi/thẻ giấy phi sinh học; không có hướng dẫn hay tiêu chí thao tác với đối tượng thật.
- [ ] Kiểm từng dòng có khóa công việc/nguồn/phạm vi, liên kết riêng tới hồ sơ, lịch, lượt, yêu cầu và thẻ; không lấy mã nhóm làm khóa tiến độ.
- [ ] Tách hiệu lực yêu cầu, công việc, liên kết, tài liệu và tài chính; đề nghị hủy chưa làm đổi phạm vi có hiệu lực.
- [ ] Hiển thị tử số, mẫu số, kết cục và phiên bản phạm vi cho cả lịch sử, nghĩa vụ hiện hành và đầu ra; ca chính giữ 3 công việc = 2 hoàn thành + 1 hủy.
- [ ] Lưu mốc hiệu lực, lúc trung tâm nhận và mốc chốt/trích xuất; bản chạy lại không giả rằng thông tin nhận muộn đã được biết trong ảnh chụp gốc.
- [ ] Kiểm thông báo lặp chỉ tác động một lần; cùng khóa khác nội dung mở bất đồng, bản cũ đến sau không tự hồi trạng thái.
- [ ] Đối chiếu ca chính có 2 tài liệu/3 phiên bản lịch sử; bản A v2 không tạo thêm công việc, phí hoặc biên nhận đã đọc.
- [ ] Kiểm sổ tiền ca chính sau hoàn có 700.000 = 400.000 + 300.000; nghĩa vụ NB 280.000/BH 420.000 và khoản hoàn xác nhận 200.000 được giữ riêng.
- [ ] Giữ hồ sơ hoàn chưa rõ kết quả có chủ và giao dịch gốc; quyết định duyệt không thay chứng từ thành công, không phát lệnh thứ hai để thử lại.
- [ ] Gắn chủ, hạn rà soát và điều kiện đóng cho việc thiếu nguồn, thiếu tài liệu, tranh chấp liên kết và bàn giao; quá hạn không tự tạo kết luận.
- [ ] Kiểm quyền xem/xuất/sửa đúng đối tượng và mục đích, tối thiểu hóa thông báo, giữ nguồn gốc phiên bản và log truy cập có thể đối chiếu.
- [ ] Đối chiếu tập khóa và tổng tiền trước–sau ghép báo cáo; giữ dòng chưa có tài liệu, lịch sử phiên bản, báo cáo gốc, đáp án đủ A–D/1–6 và nguồn chính thức đúng phạm vi.

## Kết luận

Theo dõi nhiều yêu cầu cùng tham chiếu một bản ghi chung là bài toán về **hạt dữ liệu và trách nhiệm**, không phải việc chọn một màu trạng thái cho cả nhóm. Mỗi công việc cần bằng chứng, chủ và phiên bản riêng; nhóm cần mẫu số cùng mốc chốt; tài liệu cần chuỗi thay thế; tài chính cần nguồn nghĩa vụ và chứng từ tiền riêng.

Trong ca giả lập, ba công việc có thể đều đã kết luận nhưng chỉ hai công việc là hoàn thành, hai tài liệu có ba phiên bản, và phí 700.000 vẫn đi cùng 300.000 phải thu BH. Giữ những kết luận ấy riêng biệt giúp người dùng biết đúng phần nào đã khớp và phần nào còn cần theo dõi, mà không tạo hoạt động, kết quả hoặc khoản thu trùng.

## Tài liệu tham khảo

Các trang dưới đây được dùng để kiểm tra ranh giới **bản ghi**, không dùng để rút ra quy trình chuyên môn, tiêu chí dùng chung đối tượng thực tế, giá hay chính sách bảo hiểm. Các trạng thái, tỷ lệ, hạn giờ và phép tính của ca PH-M09 là thiết kế học tập, không phải yêu cầu bắt buộc do các tài liệu này quy định.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), phần Scope and Usage, Boundaries and Relationships: tham khảo việc tách bản ghi yêu cầu khỏi bước công việc theo dõi sự đáp ứng. Bài không coi một mã nhóm là đủ thay mọi yêu cầu riêng.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html), phần Scope and Usage, Background and Context: tham khảo đối tượng theo dõi hoạt động, hàng đợi và trạng thái công việc, với thông tin chi tiết liên quan được tham chiếu riêng. Không dùng một trạng thái công việc làm kết luận về mọi đối tượng khác.
3. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html), phần Scope and Usage, Boundaries and Relationships: chỉ tham khảo ranh giới bản báo cáo và các tham chiếu tới yêu cầu/đầu ra liên quan. Không chứa hoặc diễn giải nội dung kết luận trong bài này.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html), phần Scope and Usage, Boundaries and Relationships: tham khảo nguồn gốc của phiên bản dữ liệu, các bên tạo/sửa và liên kết tới đối tượng đích; phân biệt với nhật ký ghi nhận các sự kiện truy cập.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html), phần Scope and Usage, Background and Context: tham khảo bản ghi sự kiện cho nhật ký an ninh, truy cập và quyết định kiểm soát quyền; không dùng sự hiện diện của log để suy ra một hành động đã được cấp quyền.
