# Data classification so với data inventory

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **data inventory (kiểm kê dữ liệu)** và **data classification (phân loại dữ liệu)** theo câu hỏi nghiệp vụ, đầu ra, phạm vi và cách vận hành.
- Giải thích vì sao một hệ thống cần **cả danh mục dữ liệu lẫn nhãn nhạy cảm** trước khi thiết kế masking, giới hạn thu thập, quyền chia sẻ, retention và xóa dữ liệu.
- Lập một bản kiểm kê tối thiểu, gắn nhãn theo một chính sách minh họa, rồi suy ra biện pháp bảo vệ cho dữ liệu gốc, log, bản sao lưu và dữ liệu kiểm thử.
- Nhận diện các trường hợp một nhãn gắn ở cấp bảng không đủ để bảo vệ trường dữ liệu, bản xuất hoặc tập dữ liệu được kết hợp.

## 1. Hai câu hỏi khác nhau trong cùng một bài toán bảo vệ dữ liệu

Hãy xét một ứng dụng Spring Boot phục vụ bán hàng. Ứng dụng nhận thông tin khách hàng, lưu đơn hàng trong cơ sở dữ liệu, gửi một phần dữ liệu tới nhà vận chuyển, ghi log và sao lưu định kỳ. Nhóm kỹ thuật muốn giới hạn thu thập dữ liệu, kiểm soát chia sẻ và xóa các bản ghi hết thời hạn lưu giữ.

Trước tiên, nhóm cần biết **đang có dữ liệu nào, nằm ở đâu, do ai chịu trách nhiệm và chảy qua hệ thống nào**. Đó là bài toán *data inventory*. Sau đó, nhóm cần biết **dữ liệu nào nhạy cảm đến mức nào và phải áp dụng biện pháp bảo vệ ra sao**. Đó là bài toán *data classification*.

> **Data inventory trả lời: “Chúng ta đang nắm giữ những dữ liệu gì?” Data classification trả lời: “Những dữ liệu ấy cần được bảo vệ ở mức nào, và vì sao?”**

Hai hoạt động có quan hệ chặt chẽ nhưng không thay thế nhau. Một danh mục ghi rõ `customers.phone` nằm trong PostgreSQL vẫn chưa cho biết ai được phép xem số điện thoại. Ngược lại, quy định “số điện thoại khách hàng là dữ liệu hạn chế” cũng chưa giúp phát hiện số điện thoại bị sao chép vào file CSV, log ứng dụng hoặc môi trường kiểm thử.

### Data inventory là gì?

Data inventory là hoạt động **phát hiện, ghi nhận và duy trì thông tin về các tài sản dữ liệu** mà tổ chức xử lý. Một tài sản có thể là cơ sở dữ liệu, bảng, cột, tệp, đối tượng trong object storage, luồng sự kiện, bộ dữ liệu phân tích, bản sao lưu hoặc tập log. Kiểm kê tốt thường ghi nhận:

- **Nhận dạng:** tên tài sản, hệ thống, môi trường, vị trí và định dạng.
- **Nội dung:** nhóm dữ liệu, các trường quan trọng, nguồn dữ liệu và mức độ chi tiết.
- **Trách nhiệm:** data owner, data steward hoặc người phụ trách vận hành.
- **Mục đích:** lý do thu thập, xử lý và sử dụng; quy trình nghiệp vụ liên quan.
- **Luồng dữ liệu:** nơi nhận, nơi xuất, bên thứ ba, hệ thống đồng bộ và bản sao.
- **Vòng đời:** thời điểm tạo, thời hạn lưu giữ, nơi lưu trữ dự phòng và cơ chế xóa.
- **Ngữ cảnh quản trị:** nhãn phân loại, hạn chế truy cập và liên kết tới chính sách nếu đã có.

Data inventory có thể được triển khai bằng bảng tính ở phạm vi nhỏ hoặc data catalog kết hợp discovery tự động ở quy mô lớn. Điều quan trọng là tính **bao phủ và khả năng cập nhật**, không phải tên công cụ.

### Data classification là gì?

Data classification là hoạt động **đánh giá dữ liệu theo tiêu chí và gắn nhãn** để thể hiện mức độ nhạy cảm, tác động khi lộ lọt hoặc sử dụng sai, cùng các yêu cầu kiểm soát tương ứng. Chính sách tổ chức thường nêu rõ các mức nhãn, tiêu chí quyết định, ai được phê duyệt ngoại lệ và biện pháp bảo vệ tối thiểu.

Ví dụ, tổ chức có thể chọn bốn mức minh họa: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. Đây **không phải bộ nhãn bắt buộc chung**; tổ chức khác có thể dùng tên, số mức và tiêu chí khác. Thông tin định danh cá nhân, bí mật xác thực, dữ liệu tài chính và thông tin công khai là những *loại dữ liệu* hoặc đặc tính cần xét, còn `RESTRICTED` là một *mức nhạy cảm theo chính sách*. Không nên đồng nhất “dữ liệu cá nhân” với một nhãn cố định khi chưa đánh giá ngữ cảnh và chính sách áp dụng.

Nhãn phân loại cần gắn với **quyết định vận hành**: ai có thể truy cập, trường nào phải che, xuất dữ liệu cần phê duyệt ra sao, có được đưa vào log hay dữ liệu kiểm thử không, và cần bảo vệ bản sao thế nào. Nếu chỉ gắn nhãn mà không có quy tắc xử lý, việc phân loại ít giá trị thực tế.

## 2. So sánh trực tiếp

| Tiêu chí | Data inventory | Data classification |
|---|---|---|
| Câu hỏi trọng tâm | Dữ liệu gì, ở đâu, từ đâu đến, đi đâu, ai sở hữu? | Nhạy cảm đến đâu, hậu quả khi lộ/sửa/mất là gì, xử lý thế nào? |
| Mục đích | Tạo bản đồ tài sản và dòng chảy dữ liệu | Ra quyết định bảo vệ và chia sẻ theo rủi ro, mục đích sử dụng |
| Đầu ra chính | Danh mục tài sản, metadata, lineage, owner, retention, các bản sao | Nhãn, căn cứ gắn nhãn, chính sách kiểm soát, ngoại lệ được phê duyệt |
| Đơn vị xem xét | Hệ thống, dataset, bảng, cột, tệp, API, event, log, backup | Dataset hoặc từng trường/bản ghi; cả bản xuất và tập kết hợp khi cần |
| Cách thực hiện | Discovery, phỏng vấn owner, quét schema, ghi nhận luồng và vị trí | Quy tắc nhạy cảm, đánh giá tác động, nhận diện dữ liệu, rà soát bởi owner |
| Dấu hiệu thành công | Có thể tìm dữ liệu và người chịu trách nhiệm, truy vết được nơi chứa bản sao | Nhãn đúng ngữ cảnh và kiểm soát được thực thi nhất quán |
| Rủi ro khi thiếu | Dữ liệu “vô chủ”, bản sao/log bị bỏ sót, không xóa hết | Truy cập hoặc chia sẻ quá rộng, masking không đủ, bảo vệ không tương xứng |
| Quan hệ | Cung cấp đối tượng và ngữ cảnh để phân loại | Bổ sung nhãn và yêu cầu xử lý trở lại danh mục kiểm kê |

**Không phải mọi dòng inventory đều cần một nhãn khác nhau**, nhưng tài sản chứa các loại dữ liệu với mức rủi ro khác nhau thường cần phân loại chi tiết hơn cấp hệ thống. Đồng thời, phân loại một bảng không tự động cho biết bảng ấy đang được đồng bộ tới những nơi nào: thông tin đó thuộc inventory và lineage.

## 3. Ví dụ xuyên suốt: dữ liệu đặt hàng

Giả sử hệ thống có bốn tài sản dữ liệu sau. Thời hạn dưới đây chỉ là **ví dụ chính sách nội bộ**, không được hiểu là thời hạn pháp lý áp dụng cho mọi doanh nghiệp.

### 3.1. Bản kiểm kê trước khi phân loại

| Mã tài sản và vị trí | Dữ liệu tiêu biểu | Mục đích và người phụ trách | Luồng đi/bản sao | Thời hạn giả định |
|---|---|---|---|---|
| `crm.customer_profile` — PostgreSQL production | `customer_id`, họ tên, điện thoại | Quản lý tài khoản; owner: Customer Operations | CRM API, backup, bản xuất có phê duyệt | Theo chính sách vòng đời tài khoản |
| `orders.order_event` — event stream | `order_id`, `customer_id`, trạng thái giao hàng | Cập nhật đơn; owner: Order Platform | Worker xử lý đơn, kho phân tích | 90 ngày ở stream |
| `shipping.export_daily` — object storage | Tên người nhận, địa chỉ giao, điện thoại | Bàn giao đơn; owner: Logistics | Nhà vận chuyển và bản lưu xuất | 30 ngày cho bản xuất |
| `app.access_log` — hệ thống quan sát | Thời điểm, endpoint, request ID, mã khách hàng nếu có | Điều tra lỗi; owner: SRE | Log collector, kho log, backup | 14 ngày log nóng |

Đây là **bản đồ tồn tại và di chuyển dữ liệu**. Nó giúp trả lời “nếu khách hàng yêu cầu xóa dữ liệu được phép xóa, cần kiểm tra những nơi nào?” Tuy nhiên, bảng trên chưa khẳng định trường nào phải masking hoặc đối tác nào được xem đầy đủ thông tin.

### 3.2. Gắn nhãn nhạy cảm lên cùng tài sản

Một chính sách mẫu có thể phân loại như sau:

| Phạm vi | Loại dữ liệu / lý do | Nhãn minh họa | Hành động cần thiết |
|---|---|---|---|
| `crm.customer_profile.customer_id` | Mã giả danh dùng để liên kết hồ sơ; vẫn có thể truy về cá nhân | `CONFIDENTIAL` | Giới hạn quyền đọc; không công bố cùng bảng đối chiếu danh tính |
| `crm.customer_profile.phone` | Thông tin liên hệ trực tiếp một người | `RESTRICTED` | Chỉ vai trò cần thiết được đọc; che khi hiển thị hoặc ghi log |
| `orders.order_event.status` | Trạng thái đơn riêng lẻ; có thể liên kết `customer_id` | `CONFIDENTIAL` khi gắn với khách hàng | Chỉ chia sẻ theo mục đích xử lý đơn |
| `shipping.export_daily` | Kết hợp tên, địa chỉ và điện thoại phục vụ giao hàng | `RESTRICTED` | Phê duyệt nơi nhận, giới hạn trường, mã hóa khi truyền, xóa bản xuất đúng hạn |
| `app.access_log` | Metadata truy cập có khả năng liên kết tới người dùng | `CONFIDENTIAL`, hoặc cao hơn nếu có dữ liệu trực tiếp | Hạn chế log payload; quyền truy cập và retention riêng |

Một trường như `status` đứng riêng có thể ít nhạy cảm, nhưng khi xuất cùng `customer_id` hoặc địa chỉ thì ngữ cảnh thay đổi. Vì thế, quyết định phân loại phải xét **khả năng liên kết, tổng hợp và suy ra thông tin**. Một bản xuất chứa nhiều trường nên áp dụng mức bảo vệ phù hợp với thành phần nhạy cảm nhất, trừ khi có cơ sở và biện pháp tách biệt rõ ràng.

### 3.3. Metadata minh họa trong catalog

Bản ghi dưới đây cho thấy thông tin kiểm kê và phân loại có thể cùng tồn tại trong một catalog, dù chúng thuộc hai hoạt động quản trị khác nhau:

```yaml
asset_id: crm.customer_profile
location: postgresql://crm-prod/customer_profile
owner: customer-operations
purpose: Quan ly tai khoan khach hang
environments: [production]
downstream_copies:
  - crm-backup
  - approved-customer-export
retention_rule: account-lifecycle-policy
fields:
  - name: customer_id
    data_category: pseudonymous_identifier
    classification: CONFIDENTIAL
  - name: phone
    data_category: direct_contact_identifier
    classification: RESTRICTED
classification_policy_version: data-protection-v1
review_owner: data-governance
```

`location`, `owner`, `purpose`, `downstream_copies` và `retention_rule` là thông tin kiểm kê/vòng đời. `classification`, `data_category` và phiên bản chính sách dùng để giải thích quyết định phân loại. Những chuỗi trên chỉ là metadata giả định; chúng không tự động cấu hình PostgreSQL, ACL hay cơ chế xóa.

## 4. Từ inventory đến classification và ngược lại

Một quy trình thực tế nên đi theo vòng lặp sau:

```mermaid
flowchart TD
    A[Phát hiện hệ thống và dữ liệu] --> B[Kiểm kê vị trí, owner, mục đích, luồng và bản sao]
    B --> C[Nhận diện loại dữ liệu và đánh giá tác động]
    C --> D[Gắn nhãn theo chính sách và xác nhận với owner]
    D --> E[Áp dụng quyền truy cập, masking, chia sẻ và vòng đời]
    E --> F[Giám sát, kiểm tra và rà soát thay đổi]
    F --> B
```

**Bước 1 — Khám phá:** Lấy schema cơ sở dữ liệu, danh sách bucket, API payload, event, kho log, backup, thư mục xuất thủ công và môi trường kiểm thử. Kết hợp quét tự động với xác nhận của người phụ trách; công cụ discovery khó nhìn thấy mọi bản CSV tạm hoặc dữ liệu sao chép ngoài luồng.

**Bước 2 — Hoàn thiện inventory:** Ghi asset ID, môi trường, owner, mục đích sử dụng, nguồn, các nơi nhận, thời hạn lưu giữ và chính sách xóa. Nếu chưa rõ chủ sở hữu hay nơi nhận, đánh dấu *chưa xác minh* để xử lý, không tự điền giả định.

**Bước 3 — Xác định loại và ngữ cảnh:** Xem từng nhóm trường có phải thông tin định danh, dữ liệu tài chính, bí mật xác thực, bí mật kinh doanh hay dữ liệu đã được công bố hợp lệ hay không. Đánh giá ai có thể liên kết dữ liệu với cá nhân và tác động nếu dữ liệu bị lộ, thay đổi hoặc mất khả dụng.

**Bước 4 — Phân loại:** Áp dụng quy tắc chính sách, xác nhận với data owner, ghi lý do và thời điểm xem xét. Khi công cụ tự gợi ý nhãn, vẫn cần quy trình xử lý false positive/false negative và ngoại lệ.

**Bước 5 — Gắn kiểm soát:** Liên kết nhãn với quyền theo vai trò và mục đích, masking giao diện và bản xuất, mã hóa, kiểm soát chia sẻ, quan sát truy cập, retention và xóa. Nhãn phải theo được dữ liệu khi đồng bộ, xuất hoặc tạo dữ liệu kiểm thử.

**Bước 6 — Duy trì:** Cập nhật khi có cột mới, mục đích sử dụng mới, tích hợp đối tác mới, thay đổi nơi lưu hoặc khi tập dữ liệu được kết hợp. Định kỳ đối chiếu thực trạng với inventory để phát hiện bản sao mới chưa được phân loại.

Không nên xem inventory là công việc làm một lần lúc triển khai hệ thống. Nếu một ứng dụng bổ sung trường `date_of_birth` hoặc bắt đầu gửi payload tới công cụ quan sát mới, cả danh mục, nhãn và biện pháp bảo vệ liên quan đều cần được rà soát.

## 5. Nhãn phân loại dẫn đến kiểm soát gì?

Bảng dưới đây minh họa *nguyên tắc mặc định* của một tổ chức. Kiểm soát thực tế phải tuân theo chính sách của tổ chức, mục đích xử lý và quy định pháp luật áp dụng.

| Nhãn ví dụ | Đặc điểm | Kiểm soát gợi ý |
|---|---|---|
| `PUBLIC` | Đã được duyệt để công khai | Quy trình phê duyệt công bố, kiểm tra tính toàn vẹn; công khai không đồng nghĩa được sử dụng ngoài mọi giấy phép hoặc mục đích |
| `INTERNAL` | Chỉ phục vụ vận hành nội bộ, tác động khi lộ thấp | Xác thực người dùng nội bộ, chia sẻ trong phạm vi công việc, hạn chế đưa lên không gian công khai |
| `CONFIDENTIAL` | Lộ hoặc sửa sai có thể ảnh hưởng đáng kể đến khách hàng hay doanh nghiệp | Quyền theo nhu cầu công việc, mã hóa, ghi nhận truy cập, che dữ liệu khi hiển thị không cần đầy đủ |
| `RESTRICTED` | Dữ liệu có tác động cao hoặc yêu cầu kiểm soát nghiêm ngặt | Nhóm người nhận rất hẹp, phê duyệt xuất/chia sẻ, giảm tối đa dữ liệu lộ trong log và test, kiểm tra bản sao và thời hạn xóa |

Một nhãn không quyết định thay toàn bộ quyền truy cập: người dùng phải **có lý do công việc hợp lệ, quyền phù hợp và mục đích sử dụng được cho phép**. Chẳng hạn, nhân viên giao hàng có thể cần xem địa chỉ của đơn đang xử lý, nhưng không vì vậy mà được tải toàn bộ bảng khách hàng. Mã hóa khi lưu và khi truyền thường là nền tảng cho nhiều loại dữ liệu, còn hạn chế quyền, masking và kiểm soát xuất dữ liệu phải gắn với ngữ cảnh.

## 6. Kết nối với data minimization trong toàn bộ vòng đời

**Data minimization (tối thiểu hóa dữ liệu)** yêu cầu chỉ thu thập, xử lý, chia sẻ và giữ dữ liệu cần thiết cho mục đích xác định. Inventory giúp thấy *những gì đang có*; classification cho biết *mức độ cần bảo vệ*; minimization giúp quyết định *những gì thực sự nên tồn tại và tồn tại bao lâu*.

Áp dụng cho ví dụ giao hàng:

1. **Thu thập:** Nếu chỉ cần số điện thoại giao hàng, tránh thu thêm ngày sinh hoặc bản chụp giấy tờ. Ghi mục đích của từng trường trong inventory.
2. **Xử lý và hiển thị:** Chỉ truy vấn những trường cần dùng. Với màn hình hỗ trợ, hiển thị số điện thoại đã che khi nghiệp vụ không yêu cầu số đầy đủ.
3. **Chia sẻ:** Đối tác vận chuyển nhận tên, địa chỉ và thông tin liên hệ phục vụ đơn được giao; không nhận toàn bộ lịch sử mua hàng. Cập nhật nơi nhận và phạm vi dữ liệu vào inventory.
4. **Ghi log:** Log mã yêu cầu, mã lỗi và thông tin kỹ thuật đủ để điều tra; không ghi số điện thoại, token truy cập, địa chỉ đầy đủ hoặc nguyên payload nếu không có nhu cầu đã kiểm soát.
5. **Kiểm thử:** Dùng dữ liệu tổng hợp hoặc dữ liệu đã khử định danh phù hợp với mục tiêu kiểm thử. Sao chép production sang test làm tăng phạm vi kiểm kê và có thể vi phạm chính sách dù môi trường test “chỉ dùng nội bộ”.
6. **Sao lưu và xuất file:** Ghi rõ nơi chứa, quyền truy cập, nhãn và cơ chế hết hạn; việc xóa dữ liệu ở production chưa chứng minh dữ liệu đã được xử lý ở backup, cache, kho log hay bản xuất.
7. **Retention và xóa:** Gắn thời hạn với mục đích, nghĩa vụ lưu giữ và hệ thống thực tế. Khi hết hạn, cần quy trình xóa hoặc xử lý theo chính sách phù hợp cho bản chính và bản sao; ghi rõ ngoại lệ hợp lệ với backup bất biến hoặc yêu cầu lưu giữ bắt buộc.

**Masking không đồng nghĩa với xóa hoặc ẩn danh hóa.** Thay `0901234567` bằng `090****567` ở giao diện giúp giảm lộ tình cờ nhưng số gốc vẫn còn trong kho dữ liệu, bản sao hoặc hệ thống phía sau. Hash một định danh cũng không tự đảm bảo dữ liệu không thể liên kết lại với một người. Vì vậy phải kết hợp giảm thu thập, hạn chế truy cập, vòng đời và kiểm soát bản sao.

## 7. Các lỗi dễ mắc khi triển khai

| Cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ liệt kê bảng production và gọi đó là kiểm kê đầy đủ | Bỏ sót event, báo cáo, log, export và backup | Mở rộng inventory tới từng nơi dữ liệu được sao chép hoặc gửi đi |
| Chỉ gắn nhãn ở cấp database | Trường cực nhạy cảm nằm trong bảng có nhiều dữ liệu bình thường | Gắn nhãn ở cấp cột hoặc đối tượng đủ chi tiết; áp dụng quy tắc cho toàn bộ bản xuất |
| Phân loại đơn thuần theo tên cột | `id`, `note`, `payload` có thể chứa dữ liệu nhạy cảm nhưng bị bỏ sót | Kết hợp metadata, xem mẫu an toàn, ngữ cảnh nghiệp vụ và xác nhận của owner |
| Gọi dữ liệu `PUBLIC` vì đã được mã hóa hoặc vì không có họ tên | Dữ liệu vẫn có thể liên kết/re-identify hoặc chưa được phép công bố | Đánh giá khả năng liên kết, mục đích và phê duyệt công bố riêng |
| Gắn nhãn xong nhưng không gắn chính sách xử lý | Người dùng vẫn có thể xuất dữ liệu rộng rãi | Ánh xạ nhãn sang quyền, masking, theo dõi truy cập và kiểm soát chia sẻ |
| Đặt retention chung cho mọi bản sao | File xuất và kho log tiếp tục giữ dữ liệu lâu hơn mục đích cần thiết | Gắn từng tài sản với thời hạn, chủ sở hữu và cơ chế xử lý khi hết hạn |
| Không cập nhật khi thay đổi hệ thống | Inventory lạc hậu, nhãn không phản ánh luồng dữ liệu mới | Đưa rà soát inventory/classification vào thay đổi schema, tích hợp, release và kiểm tra định kỳ |

Có thể dùng regex hoặc công cụ DLP để phát hiện mẫu số điện thoại, thẻ thanh toán hay khóa bí mật, nhưng kết quả quét là **tín hiệu** chứ chưa phải toàn bộ quyết định phân loại. Ví dụ, một chuỗi nhiều chữ số có thể là mã đơn, và một trường `free_text` không có cấu trúc vẫn có thể chứa dữ liệu cá nhân. Cần cơ chế kiểm chứng và xử lý trường hợp không chắc chắn.

## 8. Bài thực hành: kiểm kê và phân loại một tính năng mới

**Tình huống:** Nhóm phát triển tính năng gửi biên nhận qua email. API mới nhận `order_id` và `email`, tạo PDF biên nhận, gửi tệp qua dịch vụ email, ghi trạng thái gửi vào log, lưu tệp 7 ngày để hỗ trợ gửi lại. Dịch vụ bên ngoài là bên nhận dữ liệu theo hợp đồng của tổ chức.

**Yêu cầu:**

1. Xác định ít nhất năm tài sản/nơi xử lý cần có trong inventory: API request, cơ sở dữ liệu đơn hàng, tệp PDF, dịch vụ gửi email, log gửi và các bản sao liên quan nếu có.
2. Với mỗi tài sản, ghi rõ owner, mục đích, trường dữ liệu, nơi nhận, thời hạn và cách xóa; ghi “chưa xác minh” khi thông tin chưa được xác nhận.
3. Gắn nhãn minh họa cho `email`, `order_id`, nội dung PDF và trạng thái gửi; giải thích vì sao PDF kết hợp tên, địa chỉ, giá trị đơn hàng có thể nhạy cảm hơn từng trường riêng lẻ.
4. Đề xuất cách giảm dữ liệu trong log và payload gửi đối tác; chỉ rõ ai được tải PDF, cách xử lý bản sao và việc cần làm khi hết 7 ngày.

**Một phương án tham khảo:**

| Tài sản | Inventory cần ghi | Phân loại và kiểm soát đề xuất |
|---|---|---|
| Email trong request và hàng đợi gửi | Nguồn, API, queue, người nhận, TTL | Thông tin liên hệ: xem xét `RESTRICTED`; không log raw request, giới hạn người đọc queue |
| PDF biên nhận ở object storage | Bucket, object key, owner, đối tượng được cấp link, 7 ngày, backup/cache | Xét `RESTRICTED` vì dữ liệu kết hợp; URL truy cập giới hạn thời gian, quyền xem theo đơn, xóa khi hết hạn |
| Hệ thống email bên ngoài | Tên nhà cung cấp, trường gửi đi, mục đích, hợp đồng/quy định chia sẻ | Chỉ chuyển nội dung cần gửi, kiểm soát truy cập và thời gian giữ tại phía nhận theo thỏa thuận |
| Log trạng thái gửi | Log collector, request ID, mã trạng thái, retention, bản sao | Chỉ ghi `order_id` dạng định danh nội bộ khi cần; tránh email và nội dung PDF; bảo vệ liên kết truy vết |

Nhãn trong bảng là giả định để luyện tập; nhãn chính thức phải theo chính sách và kết quả đánh giá của tổ chức. Nếu service email có cơ chế lưu bản sao tệp đính kèm, inventory phải ghi nhận được luồng này và xác định trách nhiệm xử lý tiếp theo.

### Tiêu chí tự kiểm tra

Một thiết kế đạt yêu cầu cơ bản khi người rà soát có thể trả lời được: dữ liệu xuất hiện ở **mọi vị trí nào**; mỗi vị trí có **người phụ trách và mục đích** nào; mỗi trường hoặc tập dữ liệu có **mức nhạy cảm và lý do** gì; những **quyền truy cập, masking, chia sẻ, retention và xóa** nào đã được áp dụng; và khi có thay đổi schema hoặc tích hợp, **ai cập nhật inventory cùng nhãn**.

Data inventory tạo khả năng nhìn thấy và truy vết dữ liệu. Data classification chuyển hiểu biết đó thành quyết định bảo vệ có căn cứ. Kết hợp hai hoạt động với data minimization giúp hệ thống chỉ giữ thông tin cần thiết, chỉ chia sẻ đúng mục đích và quản lý được dữ liệu xuyên suốt từ lúc thu thập đến khi xóa.
