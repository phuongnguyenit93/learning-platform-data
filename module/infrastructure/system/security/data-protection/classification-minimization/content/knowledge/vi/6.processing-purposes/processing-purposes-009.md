# Purpose compatibility: Đánh giá tính tương thích giữa các mục đích xử lý dữ liệu

Dữ liệu được thu thập để hoàn thành một mục đích xác định không đương nhiên có thể được sử dụng cho mọi mục đích khác. Chẳng hạn, địa chỉ email khách hàng cung cấp để nhận xác nhận đơn hàng có thể xuất hiện trong cơ sở dữ liệu vận hành, hàng đợi sự kiện và kho phân tích. Việc dữ liệu đã sẵn có trong các hệ thống đó **không tự tạo ra quyền** dùng email để lập hồ sơ quảng cáo hay chuyển cho bên nhận mới.

**Purpose compatibility** (tính tương thích của mục đích) là một bước đánh giá có cấu trúc: khi muốn **xử lý tiếp** dữ liệu đã thu thập, tổ chức xem mục đích mới có phù hợp với mục đích ban đầu, bối cảnh thu thập và các điều kiện xử lý đang áp dụng hay không. Kết quả giúp quyết định tiếp tục trong phạm vi đã được phép, bổ sung biện pháp bảo vệ, chuyển sang quy trình phê duyệt riêng hoặc dừng xử lý.

Bài học thuộc chương **Mục đích xử lý** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao cùng dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt việc tiếp tục thực hiện **cùng mục đích** với việc **xử lý tiếp cho một mục đích khác**.
- Đánh giá tính tương thích bằng các tiêu chí về liên hệ mục đích, bối cảnh, loại dữ liệu, tác động và biện pháp bảo vệ.
- Lập hồ sơ quyết định có bằng chứng, owner, điều kiện sử dụng, phạm vi dữ liệu và thời hạn rà soát.
- Thiết kế kiểm soát mục đích trong API, ETL, kho dữ liệu, xuất báo cáo và các luồng chia sẻ.
- Nhận diện tình huống phải đánh giá/phê duyệt riêng và tránh mặc định rằng masking hoặc việc dữ liệu đã có sẵn khiến mục đích mới trở nên hợp lệ.

## 1. Purpose compatibility là gì?

**Purpose compatibility** là mức độ phù hợp giữa **mục đích đã xác định khi thu thập hoặc tiếp nhận dữ liệu** (*original purpose*) và **mục đích xử lý tiếp theo được đề xuất** (*further purpose*), xét đến bối cảnh thực tế cùng các điều kiện xử lý liên quan.

Có ba trường hợp cần tách bạch:

| Trường hợp | Ví dụ | Cách tiếp cận |
|---|---|---|
| Tiếp tục đúng mục đích ban đầu | Gửi lại thông báo giao hàng do lần gửi trước thất bại | Kiểm tra thao tác có còn trong phạm vi và điều kiện đã duyệt |
| Có mục đích xử lý tiếp theo | Dùng sự kiện đăng nhập để phân tích nguy cơ chiếm đoạt tài khoản | Đánh giá tính tương thích, điều kiện áp dụng, dữ liệu tối thiểu và kiểm soát |
| Có mục đích mới khác biệt rõ | Dùng email nhận hóa đơn để tạo tệp khách hàng quảng cáo cho bên thứ ba | Không mặc định được phép; phải có đánh giá và cơ chế xử lý/phê duyệt thích hợp trước khi thực hiện |

Việc hai mục đích cùng phục vụ “khách hàng” hoặc “hoạt động kinh doanh” **không đủ** để kết luận là tương thích. Ngược lại, việc một bước xử lý sử dụng công nghệ mới cũng không tự động có nghĩa là mục đích đã thay đổi; cần xem **kết quả sử dụng và tác động thực tế**.

### 1.1. Phân biệt tính tương thích với các điều kiện khác

| Khái niệm | Câu hỏi | Điều không nên suy diễn |
|---|---|---|
| **Specified purpose** | Ban đầu dữ liệu được thu để làm gì? | Một câu mô tả rộng cho phép mọi cách dùng |
| **Purpose compatibility** | Cách dùng tiếp theo liên hệ và phù hợp với mục đích ban đầu đến đâu? | Có liên hệ nghĩa là được phép vô điều kiện |
| **Căn cứ và điều kiện xử lý** | Việc xử lý có được phép theo quy định và hoàn cảnh cụ thể không? | Đánh giá tương thích thay thế hoàn toàn việc xác định căn cứ |
| **Authorization** | Chủ thể/dịch vụ có quyền đọc hoặc chia sẻ dữ liệu lúc này không? | Có quyền SQL thì có quyền dùng cho mọi mục đích |
| **Data minimization** | Có thể dùng ít trường, ít bản ghi hoặc mức chi tiết thấp hơn không? | Một mục đích hợp lệ cho phép giữ toàn bộ dữ liệu nguồn |
| **Retention** | Khi nào nhu cầu dùng dữ liệu chấm dứt, có còn nghĩa vụ giữ không? | Mục đích mới tự động gia hạn thời hạn tất cả bản sao |

**Quan trọng:** Tiêu chí, căn cứ và nghĩa vụ xử lý dữ liệu khác nhau theo khu vực pháp lý, loại dữ liệu và quan hệ với chủ thể dữ liệu. Bài này trình bày **khung quản trị và thiết kế hệ thống**, không khẳng định một bài kiểm tra tương thích tự động tạo quyền xử lý theo mọi luật. Nếu cơ chế áp dụng yêu cầu sự cho phép, thông báo, đánh giá hoặc căn cứ riêng, phải đáp ứng yêu cầu đó trước khi triển khai.

## 2. Vì sao phải đánh giá mục đích xử lý tiếp theo?

Xét một ví dụ: dịch vụ giao hàng nhận địa chỉ người mua để chuyển hàng. Sau khi giao thành công, nhóm phân tích muốn lấy địa chỉ từng người để dự đoán khả năng mua sắm, còn bộ phận vận hành muốn dùng thông tin về sự cố giao hàng để phát hiện lỗi quy trình.

Hai đề xuất cùng xuất phát từ dữ liệu giao hàng nhưng khác về:

- **Kết quả mong đợi:** dự đoán hành vi cá nhân so với phân tích lỗi vận hành.
- **Độ chi tiết:** địa chỉ chính xác từng người so với chỉ số tổng hợp của tuyến giao.
- **Những người tiếp cận:** nhóm phát triển mô hình so với nhân viên xử lý sự cố.
- **Ảnh hưởng tới khách hàng:** hồ sơ hóa cá nhân so với cải thiện xử lý đơn hàng.
- **Thời hạn dữ liệu còn cần:** có thể là các khoảng khác nhau.
- **Nơi lưu và chia sẻ:** training dataset, dashboard, log và hệ thống nhận khác nhau.

Nếu bỏ qua bước đánh giá, dữ liệu có thể bị **mở rộng mục đích dần dần** (*purpose creep*): các công việc mới liên tục tận dụng những bản sao vốn được tạo ra cho một công việc khác. Rủi ro gia tăng dù không ai chủ động thay đổi biểu mẫu thu thập ban đầu.

Đánh giá compatibility tạo một **điểm quyết định có bằng chứng** trước khi luồng dùng dữ liệu thay đổi, giúp bộ phận nghiệp vụ giải thích nhu cầu và bộ phận kỹ thuật thi hành đúng giới hạn.

## 3. Khi nào cần đánh giá lại mục đích?

Không cần lập một hồ sơ mới cho mọi thao tác đọc trong cùng luồng đã được phê duyệt. Cần đánh giá lại khi có **thay đổi đáng kể** so với mục đích và phạm vi ban đầu, ví dụ:

1. **Thay đổi kết quả sử dụng:** từ gửi hóa đơn sang tiếp thị, từ quản lý tài khoản sang chấm điểm hành vi.
2. **Thay đổi loại dữ liệu:** thêm vị trí chính xác, dữ liệu sức khỏe, ghi chú tự do hoặc dữ liệu có độ nhạy cảm cao.
3. **Thay đổi chủ thể hoặc nhóm nhận:** cấp dữ liệu cho nhóm khác, nhà cung cấp mới hoặc đưa ra ngoài tổ chức.
4. **Thay đổi phương pháp phân tích:** join nguồn để suy ra thông tin mới, profiling, mô hình dự đoán hoặc dùng nội dung làm dữ liệu huấn luyện.
5. **Thay đổi phạm vi và thời gian:** dùng dữ liệu của nhiều năm cho mục đích vốn chỉ cần sự kiện gần đây.
6. **Thay đổi môi trường:** lấy bản sao production sang thử nghiệm, analytics hoặc dịch vụ ngoài có lưu payload.
7. **Thay đổi bối cảnh:** điều kiện thu thập, kỳ vọng hợp lý, thông tin đã cung cấp hoặc các nghĩa vụ liên quan thay đổi.

Một tình huống có thể nằm trong mục đích cũ nhưng vẫn cần kiểm soát: gửi email xác nhận đơn hàng cho một dịch vụ thông báo mới có thể cùng mục đích, song việc **chia sẻ cho bên nhận mới** cần được đánh giá, cấu hình bảo vệ và đáp ứng điều kiện liên quan.

## 4. Năm nhóm tiêu chí đánh giá compatibility

Đánh giá nên dựa trên **lập luận và bằng chứng trong bối cảnh cụ thể**. Một số tiêu chí thường dùng gồm mối liên hệ giữa mục đích, bối cảnh thu thập, tính chất dữ liệu, hậu quả có thể xảy ra và các biện pháp bảo vệ.

### 4.1. Mối liên hệ giữa mục đích ban đầu và mục đích mới

Hỏi:

- Hai mục đích cùng phục vụ một quy trình hay tạo ra hai kết quả khác nhau?
- Việc xử lý mới có cần thiết để hoàn thành, kiểm tra hoặc bảo vệ quy trình ban đầu không?
- Có thể giải thích quan hệ đó một cách cụ thể mà không dựa vào cụm từ bao quát như “cải thiện sản phẩm” không?
- Dữ liệu nào thực sự cần cho mục đích mới và có cách đạt kết quả với ít dữ liệu hơn không?

**Ví dụ:** dùng mã đơn và trạng thái giao hàng để điều tra một sự cố giao hàng có mối liên hệ trực tiếp với quá trình xử lý đơn. Dùng lịch sử mua hàng để bán hồ sơ hành vi cho bên quảng cáo có mục tiêu và người nhận khác hẳn.

Mối liên hệ chặt chẽ là một yếu tố thuận lợi, nhưng **không đủ để quyết định đơn độc**.

### 4.2. Bối cảnh thu thập và kỳ vọng hợp lý

Xem xét cách dữ liệu đến với tổ chức:

- Người dùng chủ động nhập dữ liệu cho chức năng nào, hay hệ thống thu thập tự động?
- Thông tin nào đã được cung cấp về cách sử dụng và người nhận?
- Có quan hệ trực tiếp hay thông qua một bên thứ ba?
- Người cung cấp dữ liệu có thể hợp lý dự đoán cách sử dụng tiếp theo không?
- Có bất cân xứng về quyền lực hoặc những đối tượng cần bảo vệ đặc biệt không?

Ví dụ, người mua hàng thường kỳ vọng địa chỉ giao hàng được sử dụng để giao và xử lý vấn đề liên quan tới đơn hàng. Họ không nhất thiết kỳ vọng địa chỉ đó được đưa vào hệ thống phân tích di chuyển cá nhân kéo dài nhiều năm.

Kỳ vọng của người dùng không phải tiêu chí duy nhất; cần đối chiếu với điều kiện và nghĩa vụ xử lý thực tế.

### 4.3. Bản chất và mức độ nhạy cảm của dữ liệu

Đánh giá:

- Dữ liệu là định danh trực tiếp, thông tin liên hệ, tài chính, vị trí, nội dung tự do hay dữ liệu đặc biệt nhạy cảm?
- Dữ liệu có thể được liên kết với thông tin khác để tái nhận diện không?
- Dữ liệu đã được pseudonymization, aggregation hoặc anonymization như thế nào và có được kiểm chứng không?
- Việc kết hợp nhiều nguồn có tạo ra suy luận nhạy cảm mới không?

Một tập `customer_email` dùng cho mục đích khác cần đánh giá khác với tổng số đơn theo tuần. Tuy nhiên, tổng hợp theo nhóm quá nhỏ vẫn có nguy cơ suy ra thông tin một cá nhân. **Bỏ tên hoặc băm email chưa đủ để kết luận dữ liệu vô danh.**

### 4.4. Hậu quả dự kiến và tác động tới người liên quan

Không chỉ xét lợi ích cho tổ chức; cần xem điều gì có thể xảy ra với chủ thể dữ liệu:

- Có tăng việc theo dõi, lập hồ sơ hành vi hay đưa ra quyết định ảnh hưởng đến cá nhân không?
- Việc chia sẻ có mở rộng khả năng bị truy cập, lộ hoặc bị sử dụng ngoài mục đích không?
- Dữ liệu có thể dẫn đến phân biệt đối xử, tiết lộ thông tin nhạy cảm hoặc làm mất quyền kiểm soát không?
- Người dùng có thể nhận biết, phản đối hoặc thực hiện quyền liên quan theo cơ chế áp dụng không?
- Có thêm rủi ro từ việc dùng dữ liệu cũ, không chính xác hoặc thiếu bối cảnh không?

Một báo cáo tổng hợp về số lần giao hàng trễ theo khu vực có tác động khác với bảng xếp hạng mức độ đáng tin của từng người mua dựa trên lịch sử đặt hàng.

### 4.5. Biện pháp bảo vệ hiện có và biện pháp bổ sung

Biện pháp bảo vệ có thể giảm rủi ro:

- Chỉ dùng **trường, bản ghi và khoảng thời gian** thực sự cần.
- Tổng hợp trước khi chia sẻ, masking/pseudonymization khi phù hợp.
- Hạn chế truy cập theo vai trò, nhiệm vụ và **mục đích đã được xác minh**.
- Tách môi trường, mã hóa, giới hạn export, ghi audit không chứa payload nhạy cảm.
- Hạn chế người nhận, quy định thời hạn giữ, xử lý các bản sao và xóa sau khi kết thúc mục đích.
- Đánh giá nguy cơ tái nhận diện, kiểm chứng việc loại bỏ dữ liệu chi tiết nếu cần.

Biện pháp bảo vệ là **một phần của đánh giá**, không phải “vé thông hành” cho bất kỳ mục đích mới nào. Có trường hợp dù áp dụng masking, mục đích vẫn cần một cơ chế cho phép khác hoặc phải bị từ chối.

## 5. Không quyết định bằng một điểm số duy nhất

Có thể sử dụng bảng hỏi hoặc mức đánh giá để hỗ trợ rà soát, nhưng không nên dùng một công thức như “tổng điểm từ 70 là tương thích” mà bỏ qua các yêu cầu có tính quyết định.

Ví dụ:

| Tiêu chí | Tình huống A: phân tích lỗi giao hàng | Tình huống B: xây hồ sơ quảng cáo cá nhân |
|---|---|---|
| Liên hệ với mục đích giao hàng | Trực tiếp và rõ | Yếu hoặc khác mục đích |
| Bối cảnh và kỳ vọng | Có thể phù hợp việc xử lý sự cố | Cần đánh giá riêng kỳ vọng và điều kiện xử lý |
| Dữ liệu cần thiết | Có thể dùng đơn, mã lỗi và khu vực | Có thể yêu cầu nhiều thuộc tính định danh/hành vi |
| Tác động tới cá nhân | Chủ yếu liên quan khắc phục lỗi | Có khả năng hồ sơ hóa, chia sẻ và tác động mới |
| Biện pháp giảm rủi ro | Tổng hợp, giới hạn nhân viên, retention ngắn | Dù có masking vẫn cần xét quyền và mục đích mới |
| Kết quả sơ bộ | Có thể xem xét cho phép với điều kiện | Chưa đủ căn cứ; chuyển đánh giá và phê duyệt riêng |

Bảng này minh họa cách **viết lập luận**; kết quả chính thức phải dựa trên bằng chứng, nghĩa vụ áp dụng và quyết định của người có thẩm quyền. Một tiêu chí nguy cơ cao hoặc điều kiện xử lý không được đáp ứng có thể khiến đề xuất phải dừng dù những tiêu chí khác thuận lợi.

## 6. Quy trình đánh giá từ yêu cầu đến quyết định

```mermaid
flowchart TD
    A["Đề xuất dùng lại dữ liệu"] --> B["Xác định purpose gốc và purpose mới"]
    B --> C["Kiểm kê asset, trường, nguồn, lineage, bên nhận"]
    C --> D{"Vẫn đúng mục đích và phạm vi đã duyệt?"}
    D -- "Có" --> E["Kiểm tra điều kiện hiện hành và quyền truy cập"]
    D -- "Không" --> F["Đánh giá 5 nhóm tiêu chí compatibility"]
    F --> G["Xác minh căn cứ, thông tin và nghĩa vụ áp dụng"]
    G --> H{"Đủ điều kiện được xử lý?"}
    H -- "Không hoặc chưa rõ" --> I["Từ chối / tạm dừng / chuyển phê duyệt riêng"]
    H -- "Có, với điều kiện" --> J["Giảm dữ liệu, giới hạn bên nhận, retention, bảo vệ"]
    E --> K["Thực thi chính sách"]
    J --> L["Owner phê duyệt và lưu hồ sơ"]
    L --> K
    K --> M["Giám sát và đánh giá lại khi thay đổi"]
```

### Bước 1. Mô tả yêu cầu xử lý mới bằng ngôn ngữ cụ thể

Ghi **mục tiêu cần đạt**, người dùng kết quả, thao tác, đối tượng bị ảnh hưởng, dữ liệu dự kiến, thời hạn và nơi nhận. “Phân tích để tối ưu” là không đủ. Ví dụ cụ thể hơn: “Tính tỷ lệ giao hàng trễ theo tháng và vùng giao hàng; chỉ giữ tổng số lượng theo nhóm”.

### Bước 2. Truy mục đích và điều kiện ban đầu

Tra cứu purpose registry, thông tin thu thập, điều kiện xử lý, data inventory và lịch sử chia sẻ. Nếu không xác định được mục đích gốc hoặc dữ liệu xuất xứ từ đâu, **chưa có đủ thông tin để kết luận tương thích**; cần làm rõ provenance trước.

### Bước 3. Xác định phạm vi thực sự

Lập danh sách **field + record scope + nguồn + bên nhận + luồng + thời gian giữ**. Một đề nghị “dùng dữ liệu đơn hàng” có thể chỉ cần số đơn và thời gian, không cần họ tên, email, địa chỉ hay ghi chú.

### Bước 4. Đánh giá các tiêu chí và điều kiện áp dụng

Viết nhận định cho từng nhóm tiêu chí, bằng chứng đi kèm và mức không chắc chắn. Xác định liệu việc xử lý tiếp có cần cơ chế cho phép riêng, cập nhật thông báo hoặc một yêu cầu bổ sung tùy phạm vi và quy định có hiệu lực.

### Bước 5. Đưa ra quyết định rõ ràng

Một hệ thống quản trị có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| `WITHIN_APPROVED_PURPOSE` | Hoạt động nằm trong phạm vi hiện có; vẫn phải kiểm tra quyền và điều kiện |
| `COMPATIBLE_WITH_CONTROLS` | Xử lý tiếp được phê duyệt theo đánh giá và bộ điều kiện cụ thể |
| `SEPARATE_AUTHORIZATION_REQUIRED` | Chưa được chạy; phải qua cơ chế/căn cứ/phê duyệt khác phù hợp |
| `NOT_PERMITTED` | Không được xử lý cho đề xuất đang xét |
| `PENDING_REVIEW` | Thiếu thông tin hoặc chưa có quyết định; hệ thống phải chặn luồng mới |

Các mã trên là **quy ước nội bộ minh họa**. Không áp dụng mặc định cho mọi hệ thống pháp lý; cần ràng buộc chúng với quy trình đánh giá thực tế.

### Bước 6. Cập nhật và thực thi

Nếu được phép, cập nhật purpose registry, data map, mapping trường, danh sách bên nhận, retention và quyền truy cập. Ghi người phê duyệt, thời điểm, phiên bản, phạm vi và điều kiện đi kèm. Kiểm thử luồng dữ liệu trước khi cấp quyền.

### Bước 7. Rà soát khi điều kiện thay đổi

Đánh giá lại khi thêm trường nhạy cảm, kết hợp nguồn mới, thay đổi nhà cung cấp, tăng thời gian lưu hoặc chuyển từ báo cáo tổng hợp sang phân tích từng cá nhân. Một quyết định compatibility trước đây chỉ có ý nghĩa **trong phạm vi được phê duyệt**.

## 7. Hồ sơ đánh giá mẫu

Giả sử một hệ thống thương mại điện tử đã thu thập trạng thái giao hàng để theo dõi đơn. Nhóm vận hành đề xuất tính tỷ lệ giao hàng trễ theo tuyến mỗi tháng bằng dữ liệu đơn hàng, sau đó chỉ công bố số liệu tổng hợp.

Mẫu hồ sơ YAML:

```yaml
assessment_id: COMP-DELIVERY-AGG-2026-01
original_purpose_id: order_fulfillment
proposed_purpose_id: delivery_delay_quality_report
status: COMPATIBLE_WITH_CONTROLS
scope:
  source_assets:
    - commerce/delivery-events
  fields:
    - delivery_month
    - route_region
    - delivery_delay_flag
  excluded_fields:
    - contact_email
    - full_address
    - free_text_note
  recipients:
    - logistics-operations
  output_asset: analytics/delivery-delay-monthly
  output_granularity: month_and_region

assessment:
  link_between_purposes: direct_service_quality_followup
  collection_context: order_delivery_process
  data_nature: aggregated_operational_events
  potential_impact: low_only_if_groups_are_sufficiently_large
  safeguards:
    - remove_direct_identifiers_before_analytics
    - suppress_small_groups
    - restrict_exports
    - restrict_access_by_role_and_purpose
  applicable_conditions_checked: true
  evidence_ref: internal-assessment-record

retention:
  source_policy_ref: ORDER_DELIVERY_EVENTS_V1
  output_policy_ref: MONTHLY_LOGISTICS_METRICS_V1
approval:
  owner: logistics-data-owner
  approver: data-governance-reviewer
  approved_on: "2026-11-30"
  recheck_on_scope_change: true
version: 1
```

Những mã, nhận định và thời hạn đều là **ví dụ minh họa**; chúng không chứng minh một tình huống ngoài đời đã được phê duyệt. Điều kiện `applicable_conditions_checked` phải trỏ được tới một hồ sơ thực tế để kiểm tra, không được tin một cờ boolean do bên yêu cầu tự nhập.

Nếu không thể bảo đảm rằng thống kê nhóm nhỏ không tiết lộ cá nhân, hồ sơ phải được sửa (ví dụ gộp vùng, ẩn nhóm ít bản ghi) hoặc dừng. **Không suy ra dữ liệu là vô danh chỉ vì đã loại bỏ cột email.**

## 8. Từ hồ sơ compatibility đến kiểm soát kỹ thuật

Kiểm soát phải xuất hiện ở các điểm có thể đọc, biến đổi, chia sẻ hoặc xuất dữ liệu: API, database view, ETL, event pipeline, data warehouse và cổng export. Tên mục đích lưu trong metadata chỉ có tác dụng khi các điểm này **đọc và áp dụng chính sách**.

Pseudocode minh họa một dịch vụ xét yêu cầu dùng dữ liệu:

```text
processForFurtherPurpose(actor, request, destination):
    source = catalog.getVerifiedAsset(request.sourceAssetId)
    originalPurpose = purposeRegistry.getApproved(source.originalPurposeId)
    furtherPurpose = purposeRegistry.getApproved(request.furtherPurposeId)

    if source is missing or originalPurpose is missing:
        deny("Source provenance or original purpose is unknown")

    if furtherPurpose is missing:
        deny("Requested purpose is not approved")

    assessment = governance.getValidAssessment(
        source.id,
        originalPurpose.id,
        furtherPurpose.id,
        request.fields,
        destination,
        currentPolicyVersion()
    )

    if assessment is missing or assessment.status not in [
        "WITHIN_APPROVED_PURPOSE",
        "COMPATIBLE_WITH_CONTROLS"
    ]:
        deny("No valid authorization for this use")

    if not processingConditionsSatisfied(source, actor, furtherPurpose):
        deny("Processing conditions are not satisfied")

    if not accessPolicyAllows(actor, source, furtherPurpose, destination):
        deny("Actor or destination is not authorized")

    if not requestWithinApprovedScope(request, assessment):
        deny("Requested fields, records or period exceed approval")

    output = readMinimumApprovedData(source, request, assessment)
    output = applyRequiredProtection(output, assessment.safeguards)

    if not receiverCanEnforceControls(destination, assessment):
        deny("Recipient cannot meet required controls")

    registerDerivedAssetAndRetention(
        output, source.id, furtherPurpose.id,
        assessment.retentionPolicy
    )
    deliverWithApprovedControls(destination, output)
    auditMetadataOnly(source.id, furtherPurpose.id, assessment.id, "allow")
```

Đây là **mã giả phục vụ học tập**, không phải thuật toán pháp lý hay thành phần có thể triển khai ngay. Trong hệ thống sản xuất cần xử lý xác thực, điều kiện theo từng bản ghi, giao dịch, quyền thu hồi, thất bại phân tán và kiểm soát an toàn ở phía nhận.

Điểm cốt lõi:

- Không dùng giá trị `purpose_id` do client tùy ý gửi làm bằng chứng cho phép. Nó phải được ràng buộc với tác vụ, vai trò, chính sách và hồ sơ được phê duyệt.
- Kết quả đánh giá phải đúng **asset, field, người nhận, phép xử lý, khoảng thời gian và phiên bản**. Quyết định cho bảng tổng hợp không cho phép truy vấn tất cả bản ghi định danh nguồn.
- Thiếu hồ sơ, hồ sơ hết hiệu lực hoặc dữ liệu chưa rõ provenance thì **chặn hoặc chuyển rà soát**, không tự gán “compatible”.
- Tác vụ tạo dataset dẫn xuất phải lưu liên kết tới nguồn, mục đích và retention để sau này thực hiện truy vết và xóa.
- Audit nên ghi định danh asset, mục đích, bản đánh giá, quyết định và thời điểm; tránh ghi toàn bộ payload nhạy cảm.

## 9. Compatibility trong lineage, sao chép và chia sẻ

Một tình huống hay gây sai sót là data lake hoặc data warehouse giữ dữ liệu của nhiều mục đích. Một nhóm phân tích thấy bảng đã sẵn có và truy vấn trực tiếp để tránh phải xin dữ liệu từ dịch vụ nguồn. **Vị trí lưu vật lý không làm thay đổi mục đích được phép.**

Xét luồng:

```mermaid
flowchart LR
    A["Form đặt hàng"] --> B["Checkout API"]
    B --> C["Orders DB"]
    C --> D["ETL / Data warehouse"]
    C --> E["Notification service"]
    D --> F["Báo cáo vận hành tổng hợp"]
    D -. "Đề xuất mục đích mới" .-> G["Tệp marketing"]
    G --> H{"Assessment + điều kiện xử lý"}
    H -- "Chưa được phép" --> I["Chặn xuất"]
    H -- "Được phép đúng phạm vi" --> J["Bảo vệ, giới hạn và kiểm toán"]
```

Bản đồ dữ liệu phải thể hiện:

1. **Nguồn và purpose ban đầu:** dữ liệu đến từ đâu, được thông báo và thu thập để làm gì.
2. **Chuỗi sao chép/biến đổi:** những asset nào chứa bản gốc, bản đã lọc, tổng hợp hoặc dẫn xuất.
3. **Purpose của từng consumer:** mỗi bên đọc để tạo ra kết quả nào.
4. **Trường và điều kiện được phép:** không đồng nhất một quyền rộng với nhu cầu thực.
5. **Nơi phải áp dụng kiểm soát:** dữ liệu trước khi export, trong quá trình xử lý và tại bên nhận.
6. **Vòng đời:** mục đích kết thúc khi nào; có bản sao, cache, log, backup, DLQ hoặc dữ liệu test liên quan không.

Nếu một bản sao được tạo mà không giữ metadata nguồn, đánh giá compatibility có thể mất căn cứ. Vì vậy cần cơ chế lineage đủ tin cậy, gắn nhãn độ nhạy cảm hoặc tái lập metadata ở mỗi chặng.

## 10. Giới hạn thu thập, masking và retention theo mục đích

**Tối thiểu hóa trước khi dùng lại.** Nếu mục đích mới chỉ cần số liệu tổng hợp, nên tạo kết quả tổng hợp tại nơi đã được kiểm soát, rồi chỉ chuyển kết quả cần thiết. Tránh cấp toàn bộ bảng dữ liệu gốc rồi yêu cầu bên nhận “chỉ sử dụng đúng phần cần”.

**Masking và pseudonymization.** Hai kỹ thuật này có thể giảm rủi ro khi hiển thị hoặc chia sẻ; chúng không tự tạo tính tương thích. Nếu có thể khôi phục token, nối dữ liệu hoặc suy luận danh tính, dữ liệu có thể vẫn phải chịu các ràng buộc bảo vệ.

**Retention theo từng mục đích.** Một bản ghi có thể được giữ để xử lý tranh chấp giao dịch, trong khi bản sao dành cho thống kê cá nhân đã hết mục đích và cần xóa. Việc phê duyệt một use case mới không tự động kéo dài hạn của mọi bản sao. Cần xác định mốc kết thúc, điều kiện xóa và bất kỳ nghĩa vụ giữ nào có căn cứ.

**Log và dữ liệu kiểm thử.** Dùng lại dữ liệu thật để thử nghiệm thuật toán, debug hoặc phân tích log là một hình thức xử lý cần mục đích và kiểm soát. Nên ưu tiên dữ liệu giả lập, dữ liệu tổng hợp hoặc dữ liệu đã được biến đổi phù hợp. Không để endpoint mới ghi lại body của request chứa dữ liệu nhạy cảm.

**Backup và xóa.** Nếu xử lý tiếp tạo thêm asset, danh mục bản sao và kế hoạch xóa cần cập nhật. Dữ liệu đã bị xóa khỏi hệ thống chính có thể còn trong backup đang được bảo vệ theo lịch luân chuyển; phải có cơ chế xử lý khi phục hồi và tránh tuyên bố xóa hoàn toàn trước khi có căn cứ.

## 11. Tình huống thực tế: từ hóa đơn đến phân tích gian lận và tiếp thị

**Bối cảnh:** một cửa hàng trực tuyến thu email, địa chỉ giao hàng, thông tin đơn và sự kiện thanh toán để hoàn tất giao dịch. Dữ liệu được đồng bộ sang warehouse.

Nhóm vận hành và marketing có ba đề xuất:

| Đề xuất | Phân tích ban đầu | Hướng quyết định |
|---|---|---|
| **A. Phân tích đơn giao trễ theo tuyến** | Liên hệ với việc giao hàng, có thể dùng dữ liệu tổng hợp và giảm định danh | Đánh giá compatibility và điều kiện; chỉ cấp trường tối thiểu, kiểm chứng báo cáo |
| **B. Dùng các sự kiện giao dịch để phát hiện dấu hiệu gian lận** | Có mối liên hệ với an toàn giao dịch, nhưng có thể xử lý dữ liệu nhạy cảm và đưa ra đánh giá đối với cá nhân | Đánh giá riêng rủi ro, điều kiện xử lý, phạm vi trường, tác động và retention trước khi triển khai |
| **C. Bán danh sách email khách mua hàng cho bên quảng cáo** | Mục đích, bên nhận và tác động khác rõ với việc hoàn tất giao dịch | Không xem là tương thích mặc định; chặn luồng cho đến khi có đánh giá và cơ chế cho phép phù hợp, hoặc từ chối |

Với đề xuất **A**, một thiết kế có thể tạo bảng `delivery_delay_monthly` chỉ chứa tháng, tuyến và số đơn trễ, dùng ngưỡng nhóm đủ lớn. Nếu không cần tên, email hoặc địa chỉ chi tiết thì không đưa chúng vào luồng.

Với đề xuất **B**, không được suy ra “chống gian lận là có ích” nên được xử lý bất cứ dữ liệu nào. Cần xác định sự kiện cần thiết, cách sử dụng kết quả, hạn chế quyết định tự động nếu có điều kiện liên quan, vai trò được xem và cách sửa sai dữ liệu.

Với đề xuất **C**, một người quản trị có quyền xuất toàn bộ email vẫn không được tự biến mục đích xử lý giao dịch thành chia sẻ cho quảng cáo. Quy trình phải kiểm tra điều kiện sử dụng mới theo bối cảnh pháp lý và chính sách đã áp dụng, rồi chỉ thực hiện nếu được phép và có phạm vi rõ. Nếu không đáp ứng, phải từ chối.

### Bài học từ tình huống

Kết quả “tương thích” luôn có **phạm vi và điều kiện**: một mục đích có thể được phép khi dùng dữ liệu tổng hợp nhưng không được phép khi dùng hồ sơ nhận diện từng cá nhân hoặc chia sẻ với bên ngoài. Do đó, đánh giá phải bám sát **cách xử lý thực tế**, không chỉ tên use case.

## 12. Kiểm thử quy trình compatibility

Sau khi thiết kế chính sách, cần kiểm tra việc thực thi dưới những tình huống thường gặp:

| Thử nghiệm | Thao tác | Kết quả mong đợi |
|---|---|---|
| Mục đích chưa được phê duyệt | Gửi yêu cầu đọc email với `purpose=marketing` chưa có assessment hợp lệ | Từ chối trước khi trả dữ liệu |
| Tự khai purpose | Client tự đổi `purpose_id` trong request | Không có thêm quyền; server xác minh ngữ cảnh và policy |
| Vượt trường đã duyệt | Assessment chỉ cho phép tháng và vùng nhưng request thêm email | Từ chối hoặc dùng phương án an toàn được định nghĩa; không lộ email |
| Vượt phạm vi bản ghi | Phê duyệt cho một nhóm/khoảng thời gian, request lấy toàn bộ lịch sử | Bị chặn vì ngoài phạm vi |
| Bên nhận mới | Xuất dữ liệu sang vendor không có trong hồ sơ | Cần đánh giá lại và phê duyệt trước khi chia sẻ |
| Tăng rủi ro | Dataset tổng hợp chuyển sang phân tích từng khách hàng | Đánh giá mới trước khi triển khai |
| Thiếu provenance | Asset không truy được mục đích gốc | Chặn hoặc cách ly để làm rõ |
| Thay phiên bản | Trường mới xuất hiện sau khi đánh giá V1 được duyệt | Không tự kế thừa quyền cho trường mới |
| Hết hạn/thu hồi | Assessment bị thu hồi hoặc hết hiệu lực | Yêu cầu mới bị từ chối; xử lý quyền và bản sao theo policy |
| Log và monitoring | Gây lỗi khi request có payload nhạy cảm | Audit có quyết định và mã assessment; không có dữ liệu nhạy cảm |
| Retention và xóa | Mục đích mới hoàn thành và tới hạn xóa | Dataset dẫn xuất, cache và bản sao thuộc phạm vi được xử lý, có chứng cứ |

Một số chỉ số quản trị hữu ích:

- Tỷ lệ use case xử lý tiếp có hồ sơ compatibility hoặc cơ chế phê duyệt riêng hợp lệ.
- Số luồng chia sẻ bị chặn vì purpose không được xác định hoặc đã hết hiệu lực.
- Tỷ lệ asset downstream có mapping tới mục đích nguồn và nơi nhận.
- Thời gian từ khi đề xuất thay đổi đến khi quyết định và triển khai kiểm soát.
- Số assessment chưa có owner, thiếu căn cứ hoặc quá hạn rà soát.
- Tỷ lệ tác vụ xử lý dữ liệu chỉ sử dụng các trường và bản ghi thuộc phạm vi đã duyệt.
- Số lần thay đổi schema/consumer phát sinh yêu cầu rà soát lại.

Các số liệu từ registry cần được đối chiếu với hành vi thực: API, ETL, export, SDK và log có thực sự đi theo quy tắc không? **Có hồ sơ đánh giá không đồng nghĩa mọi luồng đã tuân thủ.**

## 13. Sai lầm phổ biến

1. **Xem “có liên quan đến kinh doanh” là tương thích.** Quan hệ mục đích phải cụ thể và xét thêm bối cảnh, dữ liệu, tác động cùng biện pháp bảo vệ.
2. **Đánh giá theo tên use case.** Một dự án “phân tích vận hành” có thể dùng email gốc, dữ liệu vị trí chi tiết và tạo hồ sơ cá nhân.
3. **Dùng điểm số để tự động duyệt.** Một điều kiện xử lý bắt buộc chưa đáp ứng không được bù bằng nhiều điểm tích cực khác.
4. **Nhầm quyền kỹ thuật với quyền sử dụng theo mục đích.** Có thể `SELECT` bảng không có nghĩa được chia sẻ hoặc dùng lại mọi trường.
5. **Cho rằng masking tự hợp lệ hóa mục đích mới.** Dữ liệu sau biến đổi vẫn có thể nhận diện hoặc gây ảnh hưởng.
6. **Quên nguồn và các bản sao.** Không biết provenance, không thể kiểm chứng mục đích gốc và không tìm được toàn bộ nơi cần áp dụng chính sách.
7. **Phê duyệt vĩnh viễn.** Thay đổi schema, người nhận, mô hình phân tích hoặc dữ liệu nhạy cảm phải kích hoạt rà soát.
8. **Một assessment cho cả kho dữ liệu.** Các cột, nhóm bản ghi và mục đích khác nhau cần phạm vi quyết định riêng.
9. **Không xét retention.** Mục đích mới bị dùng làm lý do giữ toàn bộ dữ liệu cũ vô thời hạn.
10. **Xem đánh giá compatibility là thay thế mọi nghĩa vụ khác.** Phân quyền, điều kiện xử lý, thông tin cho người liên quan, bảo vệ và quyền yêu cầu xóa vẫn phải được thực hiện theo bối cảnh.

## 14. Bài tập áp dụng

**Bối cảnh:** Một ứng dụng đặt lịch thu họ tên, email, số điện thoại, thời điểm hẹn và ghi chú tự do để xác nhận, thay đổi và hỗ trợ lịch hẹn. Ứng dụng cũng ghi log truy cập và tạo dữ liệu thống kê. Nhóm sản phẩm muốn triển khai ba tính năng:

- **Tính năng A:** báo cáo số cuộc hẹn bị hủy mỗi tuần theo nhóm dịch vụ.
- **Tính năng B:** huấn luyện mô hình dự đoán người dùng nào sẽ không đến hẹn, dùng nội dung ghi chú tự do và lịch sử cá nhân.
- **Tính năng C:** gửi danh sách khách đã đặt lịch sang đối tác quảng cáo để tạo nhóm đối tượng tiếp thị.

Hãy thực hiện:

1. Mô tả mục đích gốc và từng mục đích mới một cách cụ thể.
2. Xác định data asset, nguồn thu thập, field, nhóm người dùng và bên nhận của từng đề xuất.
3. Đánh giá lần lượt năm nhóm tiêu chí compatibility: **liên hệ**, **bối cảnh**, **tính chất dữ liệu**, **tác động** và **biện pháp bảo vệ**.
4. Đề xuất một trong các trạng thái `PENDING_REVIEW`, `COMPATIBLE_WITH_CONTROLS`, `SEPARATE_AUTHORIZATION_REQUIRED` hoặc `NOT_PERMITTED` cho từng đề xuất; giải thích các điều kiện còn phải kiểm tra, không khẳng định kết quả pháp lý chung.
5. Với tính năng A, thiết kế dataset tối thiểu và quy tắc chống suy luận khi nhóm có ít bản ghi.
6. Với tính năng B và C, xác định những yếu tố phải được đánh giá/phê duyệt thêm trước khi cấp quyền; xem xét có thể đạt mục tiêu bằng dữ liệu ít nhạy cảm hơn không.
7. Đề xuất bốn kiểm thử kỹ thuật: chặn request sai mục đích, chặn trường ngoài phạm vi, kiểm tra nơi nhận mới và kiểm tra xóa dataset dẫn xuất.

**Gợi ý:** A có thể được thiết kế dưới dạng thống kê tổng hợp, với điều kiện nhóm đủ lớn và phù hợp quy trình đánh giá. B có nguy cơ cao hơn vì sử dụng ghi chú có thể chứa dữ liệu nhạy cảm và dự đoán cho từng người, do đó phải đánh giá riêng dữ liệu, tác động, điều kiện xử lý và retention. C khác biệt rõ về mục đích và bên nhận; chưa có đủ căn cứ thì không cho phép xuất dữ liệu. Với cả ba, phải xác định yêu cầu áp dụng trong bối cảnh cụ thể trước khi thực thi.

**Ghi nhớ:** *Purpose compatibility* là cách đánh giá **việc xử lý tiếp có phù hợp với mục đích ban đầu và điều kiện thực tế hay không**. Quyết định tốt phải có căn cứ, phạm vi, người phê duyệt, biện pháp bảo vệ và thời hạn rà soát. Liên kết quyết định đó với data inventory, classification, API/ETL, masking, retention và xóa giúp tổ chức hạn chế dùng lại dữ liệu ngoài mục đích trong toàn bộ vòng đời.
