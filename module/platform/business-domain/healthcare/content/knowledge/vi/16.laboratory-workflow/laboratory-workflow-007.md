# Ghi nhận yêu cầu lấy lại mẫu và liên kết mẫu thay thế

> **Trọng tâm bài học:** Quản trị một yêu cầu thay thế đã có bằng mã nguồn, phiên bản, chủ việc và liên kết cũ–mới được xác nhận theo quyền. **Nguyên tắc cốt lõi:** Tiếp nhận, cập nhật dữ liệu và quyết định liên kết là các bằng chứng khác nhau; giữ lịch sử và xử lý mâu thuẫn trước khi công bố quan hệ có hiệu lực.

## Mục tiêu học tập

- Phân biệt sự kiện, yêu cầu, bản ghi cũ/mới, phiên bản và liên kết trong một chuỗi thay thế giả lập.
- Thiết kế đề xuất có phạm vi, hai tham chiếu ghim phiên bản, chủ việc và căn cứ trước khi xác nhận.
- Kiểm chứng gửi lặp, nội dung mâu thuẫn, đề xuất cạnh tranh và vòng quan hệ bằng các bất biến đã công bố.
- Mô tả chuyển chủ việc, kiểm quyền tại thời điểm quyết định và sửa sai mà không ghi đè lịch sử.
- Lập bộ nghiệm thu tách tiến độ công việc, hiệu lực liên kết, thông báo và trách nhiệm ngoài phạm vi.

> **Phạm vi bài học:** chỉ quản trị một sự kiện yêu cầu thay thế **đã được cung cấp sẵn**: nhận diện yêu cầu, đối chiếu mã và phiên bản, giao chủ việc, phát hiện mâu thuẫn dữ liệu, xác nhận liên kết theo quyền và truy vết. Toàn bộ ví dụ dùng **bản ghi thẻ giấy phi sinh học** trong hệ thống học tập. Bài không xác định khi nào cần yêu cầu, không đưa ra tiêu chí chuyên môn và không hướng dẫn bất kỳ hoạt động nào trên mẫu thật.

## 1. Bài toán nghiệp vụ và ranh giới trách nhiệm

Trong module `BUSINESS_DOMAIN_HEALTHCARE`, dữ liệu vận hành đi qua lịch, tiếp nhận, lượt, chỉ định, kết quả và viện phí/bảo hiểm. Các đối tượng có liên quan nhưng không đồng nhất. Một sự kiện yêu cầu thay thế không cho phép phần mềm tự sửa tất cả các đối tượng đó thành một chuỗi trạng thái mới.

Giả sử hệ thống học tập nhận thông điệp: “Yêu cầu `YC-TT-007` liên quan đến bản ghi thẻ cũ `THE-A`; bản ghi thẻ thay thế được khai báo là `THE-B`”. Câu hỏi của người thiết kế nghiệp vụ là:

- Sự kiện có mã nguồn xác định không? Đây là lần nhận đầu tiên hay lần gửi lại?
- Tham chiếu đang chỉ đến bản ghi nào, phiên bản nào và phạm vi tổ chức nào?
- Ai chịu trách nhiệm đối chiếu yêu cầu này? Ai được xác nhận liên kết?
- Có dữ liệu mâu thuẫn hoặc một quyết định liên kết khác đang có hiệu lực không?
- Nếu có sửa sai về sau, làm thế nào biết liên kết nào từng được ghi nhận và ai đã thay đổi nó?

Đây là vấn đề quản trị công việc và tính toàn vẹn dữ liệu. Các kỹ thuật BA nền tảng như phân rã quy trình, mô hình trạng thái và đặc tả yêu cầu thuộc `BUSINESS_ANALYSIS`; bài này áp dụng chúng vào đúng điểm giao dữ liệu của chương **Luồng xét nghiệm**, không dạy lại toàn bộ phương pháp BA.

### 1.1. Những điều hệ thống này không được suy ra

- Nhận được yêu cầu không có nghĩa là yêu cầu đã được xác nhận về mặt dữ liệu.
- Xác nhận liên kết không có nghĩa là chứng thực chất lượng hay tính phù hợp chuyên môn của bất cứ đối tượng thực nào.
- Có bản ghi thay thế không có nghĩa là bản ghi cũ bị xóa, mã cũ được cấp lại hoặc lịch sử cũ chuyển sang mã mới.
- Hoàn tất công việc đối chiếu không có nghĩa là hoàn tất chỉ định, phát hành kết quả, kết thúc lượt hay đóng hồ sơ tài chính.
- Một liên kết thay thế không tạo quyền truy cập mới cho người dùng.

Mọi mã, tên vai trò, trạng thái và quy tắc trong tình huống dưới đây là quy ước **giả lập của bài tập**, không phải quy định vận hành bắt buộc của cơ sở y tế.

## 2. Tách đúng các khái niệm

| Khái niệm | Ý nghĩa trong bài | Không được nhầm với |
|---|---|---|
| Sự kiện nguồn | Thông điệp đầu vào đã được cung cấp, có mã và hệ thống phát sinh | Quyết định do phần mềm tự tạo về việc cần thay thế |
| Yêu cầu thay thế | Hồ sơ công việc quản trị việc đối chiếu, gán chủ việc và ghi nhận kết luận về liên kết | Bản ghi thẻ cũ hoặc thẻ mới |
| Bản ghi cũ | Đối tượng được tham chiếu ở phía `old` | Phiên bản cũ của bản ghi mới |
| Bản ghi thay thế | Đối tượng khác, được tham chiếu ở phía `new` | Cùng một đối tượng bị đổi mã |
| Phiên bản bản ghi | Một ảnh chụp dữ liệu có định danh phiên bản của cùng một đối tượng | Số lần thay thế trong chuỗi liên kết |
| Liên kết thay thế | Quan hệ có hướng từ bản ghi cũ đến bản ghi mới, gắn với yêu cầu và quyết định | Quan hệ hợp nhất hồ sơ hoặc quan hệ kế thừa mọi dữ liệu |
| Chủ việc | Người/nhóm chịu trách nhiệm bước quản trị hiện tại | Người tạo sự kiện, người duyệt hoặc người có quyền xem mọi hồ sơ |
| Lịch sử nguồn gốc | Dữ kiện cho biết phiên bản/liên kết hình thành từ đâu | Nhật ký truy cập và từ chối quyền |

Ví dụ phân biệt quan trọng:

```text
THE-A@a3 -> THE-A@a4
  Cùng một đối tượng THE-A, thay đổi phiên bản bản ghi.

THE-X@x3 --[LK-DEMO theo YC-DEMO]--> THE-Y@y1
  Hai đối tượng khác nhau, có liên kết thay thế đã được ghi nhận.
```

Ví dụ `LK-DEMO` minh họa hai đối tượng riêng, không phải kết luận của ca `LK-007` ở mục 7. Ký hiệu `@` là cách viết ngắn của bài học, không phải định dạng tham chiếu chuẩn. `a3`, `a4`, `b1` là nhãn phiên bản minh họa; không suy ra thứ tự chỉ bằng cách so sánh chuỗi ký tự.

### 2.1. Giữ nguyên ranh giới hồ sơ, lịch, lượt, chỉ định và kết quả

Giả sử hai bản ghi thẻ cùng tham chiếu đến `HS-GIA-07`, `LUOT-GIA-07`, `CD-GIA-07`. Đây là ba mã riêng biệt của hồ sơ giả lập, lượt giả lập và chỉ định giả lập. Nếu có `LICH-GIA-07` thì đó vẫn là một đối tượng lịch riêng, không được dùng thay cho mã lượt.

Một kết quả giả lập `KQ-GIA-07@k1`, nếu đã tồn tại, giữ nguyên tham chiếu lịch sử của phiên bản đó. Bài học không cho phép âm thầm chuyển kết quả này từ `THE-A` sang `THE-B`. Bất kỳ yêu cầu sửa tham chiếu kết quả nào đều cần một công việc được cấp quyền và có lịch sử riêng; không nằm trong thao tác xác nhận liên kết ở đây.

Tương tự, không tự đổi người chịu phí, sinh khoản thu, tạo hoàn tiền hoặc thay đổi quyền lợi bảo hiểm. Nếu một quy trình khác cần biết có thay đổi liên kết, nó nhận thông tin trong phạm vi được phép và tự đối chiếu theo quy tắc riêng. Một sự kiện dữ liệu không phải là lệnh tài chính.

## 3. Mô hình dữ liệu tối thiểu

Mô hình dưới đây chỉ chứa metadata quản trị bản ghi thẻ, không chứa thông tin chuyên môn hoặc nội dung của mẫu thật.

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Nhận diện | `request_id`, `source_system`, `source_event_id` | Phân biệt yêu cầu nội bộ và lần phát sự kiện từ nguồn |
| Phạm vi | `organization_scope`, `record_subject_ref`, `encounter_ref`, `order_ref` | Đối chiếu các ranh giới được phép; tên/mã đều giả lập |
| Tham chiếu cũ | `old_record_id`, `old_record_version` | Ghim đúng đối tượng và phiên bản đầu vào |
| Tham chiếu mới | `new_record_id`, `new_record_version` | Có thể chưa được cung cấp ở lần nhận đầu, nhưng phải đủ trước khi xác nhận liên kết |
| Công việc | `owner_ref`, `assignment_state`, `request_state` | Theo dõi người chịu trách nhiệm và tiến độ quản trị |
| Đối chiếu | `conflict_codes`, `review_note`, `decision_ref` | Ghi mâu thuẫn cấu trúc, căn cứ kết luận và quyết định được cấp quyền |
| Liên kết | `link_id`, `link_state`, `supersedes_link_ref` | Theo dõi quan hệ có hướng và sửa sai quan hệ |
| Đồng thời | `request_version` | Từ chối cập nhật từ màn hình đã cũ |
| Truy vết | `occurred_at`, `received_at`, `recorded_at`, `actor_ref`, `correlation_id` | Phân biệt thời điểm nguồn, thời điểm nhận và thời điểm ghi nhận |

`decision_ref` chỉ dẫn đến bản ghi kết luận quản trị liên kết do người có quyền cung cấp. Nó không phải chứng cứ về tính phù hợp chuyên môn. Ghi chú tự do không được dùng để nhúng thông tin nhạy cảm ngoài nhu cầu đối chiếu.

### 3.1. Ba nhóm thực thể nên tách riêng

1. **Yêu cầu:** ai đang phụ trách, trạng thái gì, dữ kiện nào đang thiếu.
2. **Liên kết:** cũ → mới, phiên bản đã được đối chiếu, quyết định nào làm căn cứ, còn hiệu lực hay đã bị thay thế bởi quyết định sửa sai.
3. **Sự kiện truy vết:** ai thực hiện hoặc bị từ chối thao tác nào, trên phiên bản nào, kết quả ra sao.

Không dùng một ô ghi chú duy nhất cho cả ba nhóm. Nếu không tách, khó phân biệt “yêu cầu đã đóng do bị hủy” với “liên kết đã có hiệu lực”.

```mermaid
flowchart LR
    E["Sự kiện nguồn được cung cấp"] --> R["Yêu cầu quản trị"]
    R --> O["Chủ việc hiện tại"]
    R --> D["Quyết định đối chiếu dữ liệu"]
    R --> L["Liên kết có hướng"]
    A["Bản ghi thẻ cũ và phiên bản"] --> L
    L --> B["Bản ghi thẻ mới và phiên bản"]
    R -.-> H["Lịch sử và nhật ký quyền"]
    D -.-> H
    L -.-> H
```

Mũi tên trong sơ đồ mô tả quan hệ dữ liệu, không mô tả bất kỳ hoạt động nào trên vật thể thực.

## 4. Các bất biến cần đặc tả rõ

### 4.1. Nhận diện và phiên bản

- `request_id` là định danh ổn định của công việc; không đổi khi giao lại chủ việc.
- Cặp `(source_system, source_event_id)` nhận diện sự kiện nguồn. Nhận lại đúng sự kiện, cùng nội dung, trả về kết quả tiếp nhận đã có thay vì tạo yêu cầu thứ hai.
- Cùng cặp mã sự kiện nhưng nội dung khác phải thành mâu thuẫn đầu vào; không lấy bản đến sau ghi đè bản trước.
- Khi xác nhận liên kết, cả hai đầu phải có mã và phiên bản xác định. Không dùng “bản mới nhất” như một tham chiếu lịch sử cố định.
- `old_record_id` khác `new_record_id`. Sửa phiên bản cùng đối tượng không phải thay thế giữa hai đối tượng.
- Nếu không truy xuất được đúng phiên bản đã khai báo trong phạm vi được phép, chuyển công việc sang chờ làm rõ dữ liệu. Không tự thay bằng phiên bản khác.

### 4.2. Phạm vi và đồ thị quan hệ

Trong bài tập này, xác nhận liên kết chỉ được phép khi phạm vi tổ chức, hồ sơ giả lập, lượt giả lập và chỉ định giả lập ở hai đầu phù hợp với dữ kiện yêu cầu đã được xác nhận. Đây là ràng buộc mô hình của tình huống. Không khẳng định mọi hệ thống thực đều có cùng số lượng hay quan hệ đối tượng.

Hai bản ghi có cùng một mã tham chiếu chưa đủ chứng minh toàn bộ phạm vi trùng khớp. Một liên kết đang được đề xuất nhưng khác `order_ref` phải được giữ ở trạng thái chờ làm rõ, dù tên hiển thị hoặc mã hồ sơ giống nhau.

Quy ước bổ sung của bài tập:

- Mỗi bản ghi cũ có tối đa **một liên kết thay thế đang có hiệu lực** trong phạm vi bài toán. Nhiều đề xuất cùng xuất hiện phải được phân xử trước khi xác nhận.
- Không cho phép tự liên kết hoặc vòng quan hệ. Nếu `THE-A → THE-B` đang có hiệu lực, đề xuất `THE-B → THE-A` tạo vòng và không được xác nhận.
- Nếu sau này có yêu cầu được cung cấp cho quan hệ `THE-B → THE-C`, giữ hai cạnh riêng với hai yêu cầu riêng. Không đổi lịch sử `THE-A → THE-B` thành `THE-A → THE-C`.
- Hệ thống có thể dựng một màn hình tổng hợp chuỗi hiện tại, nhưng phải phân biệt rõ quan hệ trực tiếp và đường dẫn suy ra. Một đường dẫn không phải một quyết định liên kết trực tiếp mới.

### 4.3. Không đổi ngầm lịch sử và quyền

Chỉ sửa bản ghi yêu cầu theo cơ chế có phiên bản. Quyết định đã ghi nhận và nhật ký phải còn truy vết. Sửa sai liên kết được biểu diễn bằng quyết định mới trỏ đến liên kết bị sửa, không xóa dấu vết cũ.

Việc được giao chủ việc không tự cấp quyền xem toàn bộ nội dung các bản ghi ở hai đầu. Nếu chủ việc không có phạm vi cần thiết, người điều phối chuyển nhiệm vụ cho vai trò phù hợp; không bỏ kiểm tra quyền để hoàn tất công việc nhanh hơn.

## 5. Vòng đời quản trị yêu cầu

Các trạng thái sau do bài học tự định nghĩa, không phải bộ mã FHIR và không biểu thị trạng thái chuyên môn.

| Trạng thái yêu cầu | Ý nghĩa thuần quản trị | Điều kiện ra khỏi trạng thái |
|---|---|---|
| `DA_TIEP_NHAN` | Đã ghi sự kiện đầu vào và nhận diện yêu cầu | Có chủ việc phù hợp hoặc ghi nhận chờ phân công |
| `DANG_DOI_CHIEU` | Chủ việc đang đối chiếu metadata và phạm vi được phép | Đủ dữ kiện đề nghị xác nhận hoặc có mâu thuẫn |
| `CHO_LAM_RO_DU_LIEU` | Thiếu/mâu thuẫn metadata, không được xác nhận liên kết | Nhận dữ kiện bổ sung có nguồn và được đối chiếu lại |
| `CHO_XAC_NHAN_LIEN_KET` | Đã có đề xuất cụ thể với hai đầu và phiên bản | Người có quyền quyết định trên dữ liệu còn hiệu lực |
| `DA_GHI_NHAN_LIEN_KET` | Đã tạo liên kết có hiệu lực và lịch sử tương ứng | Trạng thái kết thúc của yêu cầu gốc; sửa sai đi bằng công việc mới |
| `DA_HUY_YEU_CAU` | Yêu cầu được hủy bằng quyết định có quyền trước khi có liên kết hiệu lực | Trạng thái kết thúc, không tạo liên kết |

Trạng thái phân công tách riêng: `CHUA_GIAO`, `CHO_NHAN_VIEC`, `DA_NHAN_VIEC`. Không tạo hàng loạt trạng thái ghép như `DANG_DOI_CHIEU_DOI_NGUOI_DA_NHAN`. Một yêu cầu chưa có chủ việc vẫn cần xuất hiện ở danh sách điều phối thay vì biến mất khỏi hàng đợi.

### 5.1. Luồng chính

1. **Tiếp nhận sự kiện đã có:** ghi mã nguồn, thời điểm và tham chiếu được cung cấp; đối chiếu trùng lặp trước khi tạo công việc mới.
2. **Gán chủ việc:** kiểm tra vai trò và phạm vi; người nhận xác nhận tiếp nhận công việc. Ghi nhận cả người giao lẫn người nhận.
3. **Đối chiếu metadata:** xác minh mã, phiên bản, tham chiếu phạm vi, tình trạng đề xuất cạnh tranh và vòng liên kết.
4. **Lập đề xuất liên kết:** chỉ đề nghị khi dữ kiện đủ; hiển thị rõ hai đầu, phiên bản và căn cứ đối chiếu.
5. **Xác nhận có quyền:** đọc lại dữ liệu cần thiết trong cùng điều kiện nhất quán; kiểm tra lại quyền hiện tại, phiên bản công việc và bất biến quan hệ.
6. **Ghi nhận nhất quán:** liên kết, trạng thái yêu cầu và dấu vết quyết định phải cùng có kết quả nhất quán. Không báo hoàn tất nếu mới đổi trạng thái trên màn hình mà chưa ghi được liên kết.
7. **Hiển thị kết quả:** người có quyền xem được mã yêu cầu, liên kết và trạng thái. Nếu thông báo nội bộ thất bại, hiển thị riêng tình trạng thông báo; không tạo liên kết lần nữa khi gửi lại.

Việc đóng yêu cầu chỉ xác nhận đã hoàn tất chuỗi quản trị này.

### 5.2. Khi dữ liệu thay đổi trong lúc chờ xác nhận

Ví dụ đề xuất ghim `THE-A@a3`, nhưng trước thời điểm quyết định, bản ghi `THE-A` có phiên bản hiện hành `a4`. Hệ thống không tự đổi đề xuất sang `a4`. Trong chính sách bài tập, thay đổi này yêu cầu đối chiếu lại metadata; yêu cầu chuyển về `CHO_LAM_RO_DU_LIEU` kèm căn cứ phiên bản. Giữ được đề xuất từng xem, đồng thời tạo phiên bản yêu cầu mới sau khi được đối chiếu lại.

Đây là chính sách thận trọng của tình huống, không phải quy tắc rằng mọi thay đổi trường dữ liệu đều có cùng ý nghĩa ở mọi hệ thống.

## 6. Ma trận quyền và chuyển chủ việc

| Vai trò giả lập | Tiếp nhận/gán việc | Đối chiếu, đề xuất | Xác nhận liên kết | Xem nhật ký đầy đủ |
|---|---|---|---|---|
| Tài khoản tích hợp `APP-NGUON` | Gửi sự kiện trong phạm vi đã cấp | Không | Không | Chỉ xem kết quả tiếp nhận được phép |
| Điều phối `DP-07` | Có, trong đơn vị được cấp | Xem metadata cần cho phân công | Không | Xem lịch sử phân công cần thiết |
| Chủ việc `CV-07` | Nhận việc hoặc đề nghị chuyển việc | Có, trong phạm vi được cấp | Không | Xem lịch sử công việc được phép |
| Người xác nhận `XN-07` | Không mặc nhiên có quyền điều phối | Đọc đề xuất và dữ kiện cần đối chiếu | Có, nếu quyền còn hiệu lực | Xem lịch sử quyết định được phép |
| Kiểm toán `KT-07` | Không | Không sửa | Không | Có theo nhiệm vụ và phạm vi kiểm toán |

Tình huống áp dụng tách người đề xuất và người xác nhận. Việc có hai mã tài khoản không đủ nếu cùng một danh tính thực được dùng để vượt kiểm soát này; chính sách phân quyền phải gắn với danh tính và nhiệm vụ được cấp.

Chuyển chủ việc tạo sự kiện gồm chủ việc trước, chủ việc sau, người điều phối, căn cứ chuyển và thời điểm. Trong bài tập, chủ việc cũ còn chịu trách nhiệm đến khi người mới nhận việc; màn hình phải thể hiện rõ đang chờ nhận thay vì hiển thị hai chủ việc cùng có quyền cập nhật. Kiểm tra phiên bản yêu cầu để hai người không nhận việc đồng thời.

Quyền cần được kiểm tra tại lúc đọc và lúc xác nhận, không chỉ lúc mở màn hình. Nếu quyền xác nhận bị thu hồi sau khi `XN-07` mở đề xuất, thao tác xác nhận bị từ chối, không có liên kết mới và có nhật ký từ chối. Thông báo lỗi không được tiết lộ mã của bản ghi ở đơn vị mà người dùng không được xem.

## 7. Sản phẩm mẫu: hai bản ghi thẻ giấy phi sinh học

### 7.1. Dữ kiện đầu vào

Phòng học sử dụng các bản ghi đại diện cho thẻ giấy phi sinh học. Không có dữ liệu người thật hay quy trình trên mẫu thật. Hệ thống chỉ nhận các dữ kiện giả lập sau:

| Đối tượng | Dữ kiện |
|---|---|
| Sự kiện | `APP-NGUON / EVT-007-A`, đã được cung cấp sẵn |
| Yêu cầu | `YC-TT-007`, phiên bản đầu `q1` |
| Phạm vi | `DONVI-GIA-01`, `HS-GIA-07`, `LUOT-GIA-07`, `CD-GIA-07` |
| Bản ghi cũ | `THE-A@a3`, thuộc đúng phạm vi trên |
| Bản ghi mới được khai báo lúc đầu | `THE-B@b1`, nhưng `order_ref = CD-GIA-99` |
| Phân công | Điều phối `DP-07`, chủ việc `CV-07`, người xác nhận `XN-07` |
| Quyết định nguồn bổ sung | `QD-DL-007`, sau đó cung cấp tham chiếu `THE-B@b2` với `order_ref = CD-GIA-07`; `b1` vẫn truy vết được |
| Liên kết | Chưa có liên kết hiệu lực nào từ `THE-A` và chưa có đường dẫn quay về `THE-A` |

Mã `QD-DL-007` là căn cứ chỉnh đúng metadata trong bài tập, không phải quyết định chuyên môn. Người học không phải suy đoán nội dung hay nguyên nhân của yêu cầu thay thế.

### 7.2. Diễn biến quản trị hợp lệ

**Bước A — nhận yêu cầu:** sự kiện `EVT-007-A` tạo đúng một `YC-TT-007`. Trạng thái `DA_TIEP_NHAN`, phân công ban đầu `CHUA_GIAO`. Một lần gửi lại cùng sự kiện/cùng nội dung trả về mã yêu cầu đã có, không làm tăng số yêu cầu.

**Bước B — nhận việc và phát hiện mâu thuẫn:** `CV-07` nhận việc được giao. Phép đối chiếu cho thấy `THE-B@b1` có `CD-GIA-99`, khác `CD-GIA-07` của yêu cầu. Hệ thống ghi mã mâu thuẫn `ORDER_REFERENCE_MISMATCH`; yêu cầu ở `CHO_LAM_RO_DU_LIEU`. Chưa tạo liên kết hiệu lực và chưa cho phép xác nhận.

**Bước C — ghi nhận dữ kiện bổ sung:** nguồn cung cấp `QD-DL-007` và tham chiếu phiên bản `THE-B@b2`. Việc ghi nhận phiên bản này là dữ kiện được cho trước, không phải hướng dẫn người học tự sửa bản ghi gốc. Chủ việc đối chiếu lại toàn bộ phạm vi, giữ bằng chứng rằng đề xuất trước dùng `b1`, rồi lập đề xuất mới dùng `b2`.

**Bước D — xác nhận có quyền:** `XN-07` xem đề xuất mới, kiểm tra không phải người đề xuất và còn đủ quyền. Hệ thống kiểm tra lại phiên bản yêu cầu, trạng thái hai đầu và các cạnh có hiệu lực. Nếu không có xung đột mới, ghi nhận `LK-007` từ `THE-A@a3` đến `THE-B@b2`, gắn `YC-TT-007` và quyết định `QD-LK-007` do bước xác nhận tạo ra.

**Bước E — kết thúc công việc:** yêu cầu chuyển `DA_GHI_NHAN_LIEN_KET`. Màn hình chỉ rõ: `THE-A` được liên kết thay thế bởi `THE-B` theo `LK-007`; bản ghi, phiên bản và lịch sử trước đó vẫn truy vết được. Không có kết quả, lịch, lượt hay khoản thu nào bị đổi bởi thao tác này.

### 7.3. Ảnh chụp liên kết sau xác nhận

Đây là mô hình JSON nội bộ minh họa, **không phải FHIR payload** và không phải chỉ dẫn kết nối hệ thống thật.

```json
{
  "link_id": "LK-007",
  "request_id": "YC-TT-007",
  "organization_scope": "DONVI-GIA-01",
  "old_record_ref": {"id": "THE-A", "version": "a3"},
  "new_record_ref": {"id": "THE-B", "version": "b2"},
  "relation_type": "ADMIN_REPLACEMENT_LINK",
  "link_state": "CO_HIEU_LUC",
  "proposal_actor": "CV-07",
  "decision_actor": "XN-07",
  "metadata_decision_ref": "QD-DL-007",
  "link_decision_ref": "QD-LK-007"
}
```

Kết quả mong đợi có **một yêu cầu và một liên kết hiệu lực**, không phải hai yêu cầu sau lần gửi lại. Lịch sử đề xuất `b1` vẫn còn; `b2` không xóa `b1` và cũng không biến `THE-B` thành phiên bản mới của `THE-A`.

### 7.4. Điều kiện chấp nhận của tình huống

- Khi `THE-B@b1` còn khác mã chỉ định giả lập, người có quyền cũng không thể bỏ qua mâu thuẫn để tạo liên kết.
- Khi nguồn bổ sung `b2`, hệ thống lưu được tham chiếu căn cứ và biết đề xuất nào đã được thay thế.
- Khi xác nhận hợp lệ, người xem được phép truy vết từ `LK-007` đến yêu cầu, hai phiên bản và người quyết định.
- Gửi lại lệnh xác nhận đã thành công không tạo thêm cạnh hiệu lực; phản hồi chỉ về quyết định đã ghi nhận nếu nội dung khớp.
- Nếu một bước ghi nhận thất bại, không xuất hiện trạng thái “đã ghi nhận” mà thiếu liên kết/quyết định tương ứng.
- Mọi đối tượng ngoài phạm vi liên kết giữ nguyên; đặc biệt không chuyển kết quả cũ sang bản ghi mới và không đổi tài chính.

### 7.5. Bộ đầu ra bàn giao và lý do thiết kế

Đầu ra không chỉ là đoạn JSON. Người nghiệm thu được cấp quyền phải đối chiếu được bộ hồ sơ sau; mỗi dòng xác định một phạm vi kết luận.

| Thành phần | Kết quả ca thành công | Bằng chứng phải còn truy được |
|---|---|---|
| Sổ tiếp nhận | Một `YC-TT-007` cho `APP-NGUON/EVT-007-A`; nhận lại đúng nội dung không tăng yêu cầu | Mã nguồn, bản nội dung đầu, các lần nhận và mã tương quan |
| Sổ công việc | `CV-07` đã nhận, đối chiếu, đề xuất; yêu cầu kết thúc sau xác nhận hợp lệ | Các phiên bản, lịch sử giao/nhận; người đề xuất khác người xác nhận |
| Hồ sơ mâu thuẫn | Đề xuất dùng `b1` không đạt; đề xuất mới `b2` được đối chiếu lại | `ORDER_REFERENCE_MISMATCH`, `QD-DL-007`, cả b1/b2 và lý do thay đề xuất |
| Sổ liên kết | Một `LK-007` từ `THE-A@a3` tới `THE-B@b2`, theo `QD-LK-007` | Hai đầu, phạm vi, phiên bản yêu cầu và quyền tại quyết định của `XN-07` |
| Nhật ký/thông báo | Nguồn gốc và dấu vết quyền đầy đủ; thông báo có tiến độ riêng | Người nhận được phép, mã tương quan, trạng thái gửi/nhận và chủ việc khi lỗi |
| Ranh giới kết luận | Không xóa bản ghi cũ, chuyển kết quả, thay lịch/lượt, cấp quyền hoặc sinh thu/hoàn | Đối chiếu trước/sau ở các đối tượng ngoài phạm vi; công việc riêng nếu có yêu cầu khác |

Bốn lựa chọn thiết kế cần giải thích:

1. **Một yêu cầu, nhiều lần nhận:** tách mã nguồn với mã việc để gửi lại không tăng công việc hoặc cạnh; sổ lần nhận vẫn chứng minh được lịch sử truyền.
2. **Hai ID và phiên bản độc lập:** `b2` là metadata của `THE-B`, không biến B thành phiên bản của A. Ghim `a3/b2` giúp tái dựng đúng dữ kiện đã duyệt.
3. **Cạnh–quyết định–trạng thái nhất quán:** chỉ kết thúc khi đọc lại khớp cả ba. Ghi một phần thất bại phải được đối soát theo quyết định gốc, không tạo cạnh thứ hai để làm khớp màn hình.
4. **Quyền và nghĩa vụ tách biệt:** giao việc không cấp quyền đọc mọi dữ liệu; sửa quan hệ không sửa kết quả hoặc sổ tiền. Có thể kết luận đã khớp quan hệ nhưng việc thông báo còn mở.

### 7.6. Bộ nghiệm thu và nhánh biên

| Mã | Given — dữ kiện đã có | When — thao tác quản trị | Then — đầu ra quan sát được |
|---|---|---|---|
| AC-01 | `b1` khác chỉ định của yêu cầu | Đề nghị xác nhận | Không tạo cạnh; giữ mâu thuẫn/chủ việc, chưa báo đã ghi nhận |
| AC-02 | Có `QD-DL-007`, đề xuất `a3/b2`; quyền và phiên bản hiện hành, không xung đột | `XN-07` xác nhận | Một `LK-007` cùng quyết định; lịch sử `b1` còn; trạng thái yêu cầu khớp cạnh |
| AC-03 | Cạnh/quyết định đã ghi thành công | Nhận lại cùng mã xác nhận và nội dung | Đối chiếu quyết định cũ, không tăng cạnh; giữ lần nhận lại |
| AC-04 | Đề xuất ghim `a3` nhưng nguồn hiện hành đã là `a4` trước quyết định | Gửi xác nhận trên đề xuất cũ | Theo chính sách ca, chờ đối chiếu lại; không tự đổi ghim sang a4 hay tạo cạnh trên đề xuất cũ |
| AC-05 | Cạnh/quyết định đã ghi, thông báo chưa gửi được | Đối soát | Báo liên kết đã ghi nhưng thông báo còn mở, có chủ/mã tương quan; gửi lại thông báo không xác nhận lần nữa |

**Nhánh biên độc lập:** nếu `XN-07` bị thu hồi quyền sau khi mở đề xuất nhưng trước xác nhận, từ chối thao tác và không tạo quyết định thành công/cạnh mới. Giữ chủ việc và nhật ký từ chối vừa đủ, không lộ mã ngoài quyền. Nếu phản hồi thành công bị mất nhưng quyết định đã lưu, tra quyết định theo mã tương quan trước khi xử lý tiếp; mất phản hồi không chứng minh chưa ghi.

## 8. Các nhánh ngoại lệ về dữ liệu và công việc

| Tình huống | Cách ứng xử trong mô hình | Dấu vết cần có |
|---|---|---|
| Thiếu tham chiếu bản ghi mới | Tiếp nhận yêu cầu nếu đủ nhận diện; chờ bổ sung metadata, chưa xác nhận liên kết | Trường còn thiếu, chủ việc, nguồn bổ sung |
| Cùng mã sự kiện nhưng khác nội dung | Giữ nguyên bản đã nhận, đánh dấu mâu thuẫn nguồn | Hai phiên bản nội dung đầu vào và kết luận sau đối chiếu theo quyền |
| Hai mã sự kiện khác nhau nhưng cùng đề xuất cũ → mới | Không kết luận trùng chỉ bằng mã nguồn; đối chiếu nghiệp vụ để tránh hai yêu cầu cùng tạo cạnh | Quan hệ giữa các yêu cầu và quyết định phân xử |
| Hai người cùng cập nhật yêu cầu | Chỉ chấp nhận cập nhật trên phiên bản còn hiệu lực; người còn lại tải lại dữ liệu | Phiên bản kỳ vọng, phiên bản hiện tại, kết quả từ chối |
| Hai đề xuất cạnh tranh cho cùng bản ghi cũ | Chặn xác nhận đồng thời bằng ràng buộc nhất quán; đưa công việc xung đột về chờ làm rõ | Mã yêu cầu cạnh tranh chỉ hiển thị cho người đủ quyền |
| Người dùng không còn quyền | Từ chối thao tác, không tạo liên kết | Danh tính, quyền kiểm tra, kết quả và thời điểm |
| Sự kiện đến muộn | Ghi riêng thời điểm nguồn và thời điểm nhận; không để nó tự đảo quyết định mới hơn | Thứ tự tiếp nhận và căn cứ đối chiếu |
| Yêu cầu hủy trước khi có liên kết | Người có quyền ghi quyết định hủy; yêu cầu kết thúc, không có cạnh mới | Ai hủy, căn cứ, trạng thái trước/sau |
| Phát hiện liên kết đã xác nhận ghi sai | Mở công việc sửa sai được cấp quyền; quyết định mới dẫn chiếu liên kết cũ, giữ lịch sử | Liên kết bị sửa, quyết định cũ/mới, người quyết định |
| Thông báo nội bộ chưa gửi được | Ghi riêng lỗi thông báo và gửi lại theo mã tương quan, không xác nhận liên kết lần nữa | Trạng thái gửi và số lần gửi lại, không nhân đôi quyết định |

### 8.1. Sửa sai sau khi đã xác nhận không phải hủy im lặng

Giả sử sau `LK-007`, nguồn cung cấp một yêu cầu sửa sai metadata liên kết. Không sửa trực tiếp `new_record_ref` trong lịch sử `LK-007` rồi coi như chưa có chuyện gì. Công việc sửa sai phải chỉ rõ:

1. Liên kết và quyết định nào bị xem xét lại.
2. Ai được quyền kết luận về dữ liệu liên kết.
3. Quyết định mới vô hiệu hóa quan hệ cũ hay thay bằng quan hệ khác.
4. Trạng thái hiện tại được dựng từ các quyết định nào.
5. Bên nào đã được cung cấp thông tin liên kết cũ và cần nhận thông báo trong phạm vi đã được cho phép.

Thông báo chỉ truyền metadata cần thiết cho người nhận có quyền. Nó không cho phép tự sửa kết quả, tự chuyển khoản thu hay tự gửi thông tin ra ngoài phạm vi đã được phê duyệt.

## 9. Truy vết: lịch sử quyết định khác nhật ký an ninh

Một hệ thống cần trả lời được hai nhóm câu hỏi:

- **Nguồn gốc:** liên kết này được hình thành từ yêu cầu và phiên bản nào; đề xuất nào đã được xem; quyết định nào đang có hiệu lực?
- **Sử dụng và quyền:** ai đã xem, đề xuất, xác nhận hoặc bị từ chối; thao tác xảy ra ở phạm vi nào và kết quả ra sao?

FHIR R4 `Provenance` mô tả bối cảnh hình thành/thay đổi phiên bản dữ liệu; `AuditEvent` phục vụ việc ghi sự kiện phục vụ kiểm toán an ninh. Hai nhóm thông tin có thể liên hệ nhưng không thay thế nhau. Đây là cơ sở tham khảo khi phân tách lịch sử nguồn gốc với nhật ký quyền trong mô hình của bài. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 9.1. Nội dung tối thiểu của một sự kiện truy vết

```text
audit_event_id
correlation_id
request_id và request_version
link_id nếu đã có
actor_ref, role_at_action, organization_scope
action_code và outcome
occurred_at, recorded_at
old_record_ref và new_record_ref gồm phiên bản khi phù hợp
decision_ref hoặc mã lý do từ chối
```

Đây là danh sách thiết kế nội bộ, không phải ánh xạ trực tiếp từng trường FHIR. Nhật ký không nên sao chép toàn bộ nội dung bản ghi chỉ để chứng minh đã truy cập. Dùng mã định danh và metadata tối thiểu; nội dung nhạy cảm cần quy định truy cập riêng.

Lịch sử phân công, lịch sử thay đổi yêu cầu và nhật ký từ chối quyền phục vụ các mục tiêu khác nhau. Người điều phối có thể cần biết ai đang giữ việc nhưng không vì thế được đọc mọi chi tiết an ninh. Kiểm toán viên có quyền đọc nhật ký trong nhiệm vụ của mình nhưng không được sửa liên kết.

### 9.2. Nhất quán và khả năng đối soát

Trong bài tập, một quyết định xác nhận phải gắn được với liên kết và phiên bản yêu cầu tương ứng. Nếu hệ thống không thể bảo đảm dấu vết quyết định bền vững, không được báo rằng liên kết đã xác nhận thành công. Có thể thực hiện ghi nhận cùng giao dịch hoặc cơ chế đảm bảo tính nhất quán tương đương đã được thiết kế và kiểm chứng; không chỉ dựa vào việc màn hình đã hiện thông báo xanh.

Một bản tin thông báo nghiệp vụ có thể được phát sau thời điểm ghi nhận liên kết. Khi đó cần phân biệt “liên kết đã ghi nhận” với “thông báo đang chờ gửi”, có mã tương quan để đối soát và không làm mất dấu vết khi gửi lại.

## 10. Thiết kế màn hình và báo cáo không gây hiểu nhầm

Màn hình công việc nên hiển thị:

- Mã yêu cầu, nguồn sự kiện và trạng thái quản trị.
- Chủ việc hiện tại, tình trạng nhận việc và lịch sử chuyển chủ việc cần thiết.
- Hai cột cũ/mới có mã đối tượng, phiên bản được ghim và tham chiếu phạm vi được phép.
- Nhãn riêng cho “đề xuất” và “liên kết đã xác nhận”. Không dùng chung một đường nối có màu khó phân biệt.
- Mâu thuẫn dữ liệu đang mở và căn cứ bổ sung đã nhận.
- Tác động giới hạn: xác nhận quan hệ dữ liệu; không đổi kết quả, lịch/lượt hay tài chính.
- Căn cứ từ chối thao tác vừa đủ để người có quyền biết cách tiếp tục, không lộ dữ liệu ngoài quyền.

Báo cáo quản trị đếm **yêu cầu theo trạng thái**, **liên kết đang có hiệu lực** và **sự kiện nguồn nhận được** ở ba chỉ tiêu khác nhau. Một yêu cầu có thể nhận nhiều lần gửi lại; nhiều sự kiện không có nghĩa là nhiều công việc hoàn tất. Các chỉ tiêu như số công việc chờ chủ việc hay chờ làm rõ metadata chỉ phản ánh hàng đợi quản trị dữ liệu, không phản ánh kết quả chuyên môn.

Khi báo cáo chuỗi thay thế, phải nêu đang hiển thị trạng thái hiện tại hay trạng thái tại một thời điểm đã chọn. Không dùng trạng thái hôm nay để viết lại báo cáo lịch sử mà không công bố quy tắc tính.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả về nghiệp vụ dữ liệu | Cách sửa |
|---|---|---|
| Đổi mã cũ thành mã mới | Mất phân biệt hai đối tượng và đứt lịch sử | Giữ mã riêng, tạo quan hệ có hướng |
| Chỉ giữ mã đối tượng, không giữ phiên bản đã xem | Không tái dựng được căn cứ quyết định | Ghim phiên bản tại đề xuất và tại quyết định |
| Đóng yêu cầu ngay khi nhận thông điệp | Công việc chưa có người chịu trách nhiệm nhưng báo cáo đã hoàn tất | Tách tiếp nhận, phân công, đối chiếu và xác nhận |
| Dùng trạng thái công việc làm trạng thái kết quả | Báo cáo ngầm khẳng định điều chưa được quyết định | Giữ vòng đời và quyền của từng đối tượng độc lập |
| Coi hai sự kiện khác mã chắc chắn là hai việc khác nhau | Tạo đề xuất cạnh tranh và có thể nhân đôi cạnh | Kết hợp nhận diện sự kiện với đối chiếu trùng nghiệp vụ |
| Chỉ kiểm tra xung đột lúc mở màn hình | Hai xác nhận đồng thời có thể cùng vượt kiểm tra | Kiểm tra lại và thực thi bất biến ngay lúc ghi nhận |
| Sửa thẳng liên kết đã có hiệu lực | Người đọc lịch sử không biết quyết định từng tồn tại | Tạo quyết định sửa sai, giữ đường dẫn đến quyết định cũ |
| Sao chép quyền của bản ghi cũ sang bản ghi mới | Mở rộng phạm vi truy cập ngoài phê duyệt | Đánh giá quyền riêng trên từng đối tượng và hành động |
| Tự phát sinh thu/hoàn tiền vì có thay thế | Trộn trách nhiệm dữ liệu với trách nhiệm tài chính | Chỉ cung cấp thông tin cho quy trình tài chính được cấp quyền nếu có yêu cầu riêng |

## Bài thực hành

Bốn bài sau độc lập với nhau và với ca mục 7; chỉ làm trên bản ghi thẻ giấy phi sinh học giả lập. Mọi quyền, sự kiện và chính sách được cho là dữ kiện học tập.

### Bài 1. Hai đối tượng hay hai phiên bản?

**Đầu vào:** trong phạm vi `DV-EX1/HS-EX1/L-EX1/CD-EX1`, `A@a2` được cập nhật metadata thành `A@a3`. Yêu cầu `R-EX1` đã được cung cấp, đề xuất `A@a3` → `B@b1`; B có ID riêng. Chưa có quyết định hoặc cạnh hiệu lực.

**Đầu ra:** phân biệt hai biến đổi; đếm số đối tượng, phiên bản được nêu và cạnh hiệu lực. Liệt kê ít nhất sáu trường cần trong đề xuất; giải thích vì sao không ghim lịch sử bằng từ “mới nhất”.

### Bài 2. Bốn lần nhận và hai mã sự kiện

**Đầu vào:** `SRC-EX2` gửi lần lượt (1) `EVT-20/N1` đề xuất X@x1 → Y@y1; (2) nhận lại `EVT-20/N1`; (3) `EVT-20/N2` đổi phía mới thành Z@z1; (4) `EVT-21/N1`. Chính sách ca tạo một yêu cầu tiếp nhận cho mỗi cặp nguồn/mã sự kiện mới, giữ nội dung đầu khi cùng khóa nhưng khác nội dung và đưa vào làm rõ. Hai khóa khác có cùng đề xuất phải được đối chiếu nghiệp vụ trước xác nhận. Chưa ai xác nhận liên kết.

**Đầu ra:** bảng bốn lần nhận: có tạo yêu cầu mới không, ngoại lệ/chủ việc và cạnh mới. Tính tổng lần nhận, sự kiện phân biệt, yêu cầu, cạnh hiệu lực. Nêu những điểm cần phân xử giữa hai yêu cầu.

### Bài 3. Đồ thị và quyền hiện hành

**Đầu vào:** phạm vi `DV-EX3` có hai cạnh hiệu lực A@a1 → B@b1 và B@b1 → C@c1. Quy tắc không vòng và tối đa một cạnh đi ra hiệu lực từ mỗi bản ghi. Ba đề xuất độc lập đang chờ: R1 là C@c1 → A@a1; R2 là A@a1 → D@d1; R3 là X@x1 → Y@y1. Tham chiếu đủ/cùng phạm vi; R1/R2 có người xác nhận còn quyền. Riêng người xác nhận R3 bị thu hồi quyền sau khi mở màn hình. Mỗi đề xuất có chủ việc riêng, chưa có quyết định.

**Đầu ra:** ma trận kết luận, lý do, số cạnh thêm, dấu vết/chủ việc cho từng đề xuất. Viết ba tiêu chí Given–When–Then phủ vòng, cạnh cạnh tranh và quyền bị thu hồi; không tìm cách bỏ qua bất biến.

### Bài 4. Sửa sai và phạm vi kết luận

**Đầu vào:** `LK-EX4` đã ghi A@a2 → B@b3 theo `QD-OLD`, việc gốc đã kết thúc. Đầu vào quản trị có quyền `QD-REVIEW` kết luận quan hệ sai và yêu cầu vô hiệu hóa có lưu vết. Đề xuất mới A@a2 → C@c1 phải được đối chiếu/xác nhận riêng, hiện chưa được xác nhận. `CONSUMER-4` được phép nhận metadata tối thiểu về liên kết cũ; thông báo lỗi, chưa có biên nhận. `KQ-4@k1` và sổ `FIN-4` có vòng đời riêng; người sửa liên kết không có quyền sửa chúng. Ban đầu chỉ có một cạnh hiệu lực là LK-EX4.

**Đầu ra:** thiết kế bộ hồ sơ sau khi ghi quyết định vô hiệu hóa: chuỗi quyết định, số cạnh hiệu lực, trạng thái đề xuất mới, chủ việc thông báo và bằng chứng còn thiếu. Viết thông báo mẫu hai câu không chứa nội dung kết quả; liệt kê dữ liệu giữ nguyên và điều kiện sang bước tiếp mà không báo quá phạm vi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A@a2 → A@a3 là cập nhật phiên bản của một đối tượng; A@a3 → B@b1 là đề xuất quan hệ hai đối tượng. Có **2 đối tượng, 3 phiên bản được nêu, 0 cạnh hiệu lực** vì chưa quyết định. Các trường cần: ID/phiên bản yêu cầu, nguồn/mã sự kiện, phạm vi tổ chức–hồ sơ–lượt–chỉ định, ID/phiên bản hai đầu, chủ việc/người đề xuất và căn cứ đối chiếu; khi duyệt thêm người/quyền/thời điểm/quyết định. “Mới nhất” thay đổi theo lần đọc nên không tái dựng dữ kiện đã duyệt; phải ghim phiên bản và xử lý thay đổi theo chính sách.

**Bài 2.**

| Lần | Yêu cầu | Ngoại lệ/trách nhiệm | Cạnh thêm |
|---|---|---|---:|
| 1 | Tạo Q20 | Điều phối bảo đảm có chủ đối chiếu | 0 |
| 2 | Trả Q20, thêm lần nhận | Không tạo việc thứ hai từ cùng sự kiện/nội dung | 0 |
| 3 | Giữ Q20 và nội dung đầu; ghi mâu thuẫn N1/N2 | Chủ Q20 xác minh với nguồn, chưa đổi phía mới thành Z | 0 |
| 4 | Tạo Q21 theo chính sách khóa mới | Chủ Q21 đối chiếu nghi trùng đề xuất với Q20, chưa coi khóa mới là quyền tạo cạnh | 0 |

Tổng **4 lần nhận, 2 sự kiện phân biệt, 2 yêu cầu, 0 cạnh hiệu lực**. Q20 cần phân xử nội dung; Q20/Q21 cần quyết định về trùng nghiệp vụ trước xác nhận. Đếm hai yêu cầu không chứng minh hai quan hệ hợp lệ.

**Bài 3.**

| Đề xuất | Kết luận | Cạnh thêm | Dấu vết/chủ việc |
|---|---|---:|---|
| R1 | Không xác nhận: tạo vòng A→B→C→A | 0 | Giữ cạnh nguồn/mã xung đột; chủ R1 theo dõi, không sửa hai cạnh cũ |
| R2 | Không xác nhận: A đã có cạnh hiệu lực tới B | 0 | Ghi cạnh cạnh tranh/phiên bản và căn cứ từ chối, giao rà soát đúng quyền |
| R3 | Từ chối người đã mất quyền, dù hai đầu không xung đột | 0 | Ghi danh tính/giờ kiểm quyền/kết quả; chủ R3 còn theo dõi |

**GWT1:** Given A→B/B→C hiệu lực, When xác nhận C→A, Then không thêm cạnh, lưu xung đột vòng. **GWT2:** Given A→B hiệu lực, When xác nhận A→D, Then không có hai cạnh đi ra, giữ đề xuất chờ phân xử. **GWT3:** Given quyền R3 đã thu hồi sau mở màn hình, When bấm xác nhận, Then từ chối/log, không cạnh hoặc quyết định thành công. Hai cạnh cũ vẫn hiệu lực; quyền thao tác không cho phép bỏ bất biến.

**Bài 4.** Giữ LK-EX4/QD-OLD như lịch sử; ghi QD-REVIEW tham chiếu chúng, quan hệ hiện hành bị vô hiệu hóa. Sau bước này có **0 cạnh hiệu lực**, một cạnh lịch sử và đề xuất A→C còn chờ đối chiếu/xác nhận riêng. Có thể đóng phần ghi quyết định sau đọc lại khớp, nhưng thông báo còn mở với chủ và mã tương quan; chưa có biên nhận không được báo bên sử dụng đã cập nhật.

Mẫu hai câu: “LK-EX4 đã được vô hiệu hóa theo QD-REVIEW; đề nghị đối chiếu metadata trong phạm vi được cấp. Đề xuất mới chưa được xác nhận; vui lòng phản hồi theo CORR-EX4 để chủ việc đối soát.” Chỉ là nội dung mô phỏng, không gửi thật. Giữ KQ-4@k1, FIN-4, mã/phiên bản gốc và quyền hiện có. Muốn sửa nguồn khác cần việc riêng có căn cứ/quyền; không tự thu/hoàn. Chỉ sau xác nhận mới đếm cạnh A→C; chỉ sau biên nhận phù hợp mới kết luận thông báo đã được đối chiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã hồ sơ vẫn chưa đủ để xác nhận liên kết?
2. Thay thế giữa hai ID khác gì cập nhật phiên bản của cùng ID?
3. “Đã ghi nhận liên kết” cho biết gì và không chứng minh những nghĩa vụ nào?
4. Vì sao kiểm quyền/phiên bản tại quyết định dù đã xem đề xuất trước đó?
5. Mất phản hồi xác nhận có chứng minh liên kết chưa tồn tại không?
6. Lịch sử nguồn gốc và nhật ký quyền phục vụ câu hỏi nào; vì sao cần cả hai?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Hồ sơ chỉ là một chiều; còn tổ chức, lượt, chỉ định, ID/phiên bản hai đầu, căn cứ và cạnh hiệu lực. Khớp một mã không giải quyết mâu thuẫn khác hoặc thay thế quyết định có quyền.
2. Cập nhật giữ nguyên ID đối tượng; thay thế tạo quan hệ có hướng giữa hai đối tượng riêng. Mỗi quan hệ có căn cứ/quyết định, không xóa ID hoặc chuyển lịch sử sang ID kia.
3. Nó chứng minh chuỗi quản trị đã đủ điều kiện và có cạnh/quyết định khớp. Không chứng minh đã phát hành kết quả, hoàn tất chỉ định/lượt, thu/hoàn tiền hoặc nhận mọi thông báo.
4. Quyền có thể thu hồi và dữ kiện đổi sau khi mở. Kiểm lại tại điểm ghi tránh duyệt bằng quyền hết hiệu lực hoặc đề xuất cũ; dữ kiện cũ vẫn còn như lịch sử.
5. Không; quyết định có thể đã ghi nhưng phản hồi chưa tới. Đối soát yêu cầu/mã tương quan/quyết định gốc trước xử lý tiếp, không tạo cạnh khác chỉ vì chưa thấy thông báo.
6. Nguồn gốc giải thích phiên bản/căn cứ/hoạt động tạo quan hệ; nhật ký quyền cho biết ai đọc, sửa hay bị từ chối trong phạm vi nào. Có nguồn đúng chưa chứng minh mọi truy cập hợp lệ; log truy cập không thay căn cứ quyết định.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ bản ghi thẻ phi sinh học, không tiêu chí chuyên môn hoặc thao tác trên đối tượng thật.
- [ ] Tách sự kiện, yêu cầu, chủ việc, ID cũ/mới, phiên bản và cạnh bằng định danh riêng.
- [ ] Có khóa nguồn/mã sự kiện và nhánh cùng khóa khác nội dung, không ghi đè bản đầu.
- [ ] Đề xuất ghim đủ hai phiên bản và phạm vi tổ chức–hồ sơ–lượt–chỉ định được phép.
- [ ] Giao việc, nhận việc và xác nhận tách riêng; có chủ trong khoảng chờ.
- [ ] Tách người đề xuất/xác nhận; kiểm lại quyền hiện hành tại quyết định.
- [ ] Kiểm không tự liên kết, không vòng, tối đa một cạnh đi ra hiệu lực theo chính sách ca.
- [ ] Cạnh/quyết định/trạng thái đọc lại khớp; mất phản hồi được đối soát trước xử lý tiếp.
- [ ] Sửa sai giữ cạnh/quyết định cũ và tạo căn cứ mới, không viết lại lịch sử.
- [ ] Thông báo có người nhận được phép, trạng thái/chủ riêng; chưa biên nhận không báo đã đối chiếu.
- [ ] Kết quả, lịch/lượt, quyền và tài chính ngoài phạm vi không đổi vì thao tác liên kết.
- [ ] Báo cáo tách lần nhận/yêu cầu/cạnh và thời điểm quan sát; đáp án khớp đủ bài/câu hỏi.

## Ghi nhớ

Một sự kiện có sẵn thành công việc có trách nhiệm; chỉ đối chiếu/xác nhận đúng quyền mới tạo quan hệ dữ liệu. Hai ID, phiên bản, quyết định và lịch sử luôn phân biệt được, mọi nghĩa vụ ngoài quan hệ vẫn theo quy trình riêng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu để tham khảo khái niệm quản trị dữ liệu; bài không tuyên bố là một đặc tả tích hợp FHIR hoàn chỉnh.

- [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tham khảo việc theo dõi công việc, trạng thái và người chịu trách nhiệm. Các trạng thái tiếng Việt của bài là mô hình nội bộ, không được tự coi là mã `Task.status`.
- [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): phân biệt đọc hiện hành, đọc một phiên bản cụ thể và lịch sử; phiên bản và cập nhật có kiểm tra phiên bản phụ thuộc khả năng của máy chủ. Không giả định mọi hệ thống đều hỗ trợ giống nhau.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo liên hệ giữa nguồn gốc dữ liệu, tác nhân, hoạt động và phiên bản đích.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký an ninh, sự kiện truy cập và quyết định kiểm soát quyền.

Không ánh xạ quan hệ thay thế thành quan hệ khác chỉ vì tên trường có vẻ gần nghĩa. Nếu triển khai trao đổi theo chuẩn, cần xác định phiên bản chuẩn, cấu hình triển khai, loại tài nguyên và ý nghĩa quan hệ được thỏa thuận riêng. Quy tắc “một cạnh hiệu lực”, cách phân công và cách sửa sai ở trên là lựa chọn được công bố cho tình huống học tập, không phải yêu cầu mặc định của HL7.

