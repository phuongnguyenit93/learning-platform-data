# Gom hồ sơ theo kỳ gửi và quản lý phiên bản lô đề nghị

> **Trọng tâm bài học:** Quản lý lô nội bộ bằng danh sách thành viên và tham chiếu nguồn đã chốt, thay vì truy vấn “bản mới nhất” mỗi lần mở. **Nguyên tắc cốt lõi:** Mọi thay đổi sau chốt phải có bản thay thế và giải trình chênh lệch; một mục đối chiếu chỉ có một vị trí hiệu lực, còn lịch sử vẫn được giữ nguyên và kiểm tra quyền khi đọc.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kỳ nguồn, kỳ gom, mốc đánh giá và mốc chốt trong một bộ dữ liệu lớp học.
2. Lập danh sách thành viên với đúng bản nguồn, khóa nhóm và lý do giữ ngoại lệ.
3. Tính ba tổng điểm và chênh lệch giữa hai ảnh chụp từ dữ kiện cho sẵn.
4. Thiết kế điều kiện nghiệm thu cho thay bản, bấm lặp và hai người cùng chốt.
5. Lần dấu gộp hồ sơ, trùng lịch, hủy dịch vụ sau thu giả lập và sửa kết quả mà không ghi đè lịch sử.
6. Kiểm chứng phân quyền xem, lập và duyệt lô; tách bàn giao nội bộ khỏi quyết định quyền lợi và giao dịch tiền thật.

## 1. Phạm vi và vấn đề vận hành

Trong vận hành cơ sở y tế, nhiều hồ sơ đề nghị thanh toán được tập hợp để bộ phận phụ trách kiểm tra, đối chiếu và bàn giao nội bộ. Nếu danh sách đó chỉ là một truy vấn lấy dữ liệu hiện tại, người lập và người duyệt có thể nhìn thấy hai tập hồ sơ khác nhau dưới cùng một tên lô. Một dòng dịch vụ đã hủy có thể còn trong tổng điểm, một kết quả đã được điều chỉnh có thể không còn khớp với tài liệu đính kèm, hoặc cùng một mục đối chiếu có thể xuất hiện trong hai lô đang hoạt động.

Bài học tập trung vào cách xác định **kỳ gom nội bộ**, chọn đúng phiên bản hồ sơ, chốt ảnh chụp của lô và giải thích mọi thay đổi giữa các phiên bản. Kiến thức BA nền tảng không được nhắc lại; trọng tâm là các đối tượng, điểm bàn giao và kiểm soát đặc thù trong vận hành y tế.

> **Ranh giới lớp học:** Toàn bộ mã và kỳ là hư cấu; “kỳ gửi”, “lô gửi” và “chuyển nhóm” chỉ tổ chức bài tập nội bộ, không gửi tới bên chi trả. Mọi giá trị số là **điểm đối chiếu lớp học không quy đổi**, không phải tiền, giá dịch vụ, mức hưởng hay nghĩa vụ phải trả. Hai cột **NB** và **BCT** chỉ là nhãn phân bổ do giáo viên cho sẵn để mô phỏng việc tách phần viện phí trong phân tích nghiệp vụ; người học không xác định phần một người hoặc tổ chức thật phải chịu. Các mã lịch sử là token mờ, không mang mã hóa y khoa, không phải URL hay mã của chuẩn nộp hồ sơ. Không có biểu mẫu, cấu trúc mã hóa, kết nối, thao tác nộp thực tế, né kiểm soát, quyết định quyền lợi/trách nhiệm hoặc tư vấn pháp lý, tài chính, chẩn đoán và điều trị.

## 2. Phân biệt các đối tượng trước khi gom

| Đối tượng | Vai trò trong bài | Sai lầm cần tránh |
|---|---|---|
| Hồ sơ người bệnh | Định danh hành chính và lịch sử liên kết định danh | Dùng số hồ sơ người bệnh làm mã của một yêu cầu thanh toán |
| Lịch hẹn | Kế hoạch tiếp nhận một người bệnh | Coi mỗi lịch hẹn là một dịch vụ đã hoàn thành |
| Lượt khám | Ngữ cảnh tiếp nhận, thực hiện và bàn giao nghiệp vụ | Gộp mọi lượt của cùng người bệnh thành một đề nghị duy nhất mà không có quy tắc |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong một ngữ cảnh lượt | Lấy mọi chỉ định, kể cả chỉ định bị hủy, đưa vào lô |
| Kết quả | Đầu ra nghiệp vụ có phiên bản và người chịu trách nhiệm xác nhận | Gắn đường dẫn “bản mới nhất” rồi cho rằng lô đã chốt không thay đổi |
| Hồ sơ đề nghị | Đối tượng tổng hợp các dòng mục đối chiếu và bằng chứng được phép dùng | Nhầm trạng thái đủ điều kiện kiểm tra nội bộ với đã có quyết định của bên chi trả ngoài đời |
| Kỳ gom nội bộ | Nhãn phạm vi để phân công và đối chiếu | Suy ra đó là thời hạn nộp thực tế hay kỳ kế toán bắt buộc |
| Lô và phiên bản lô | Một nhóm hồ sơ với danh sách, số tổng, bằng chứng và quyết định duyệt cụ thể | Chỉ lưu tên lô rồi ghi đè thành viên mỗi lần mở lại |

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt và nhiều hồ sơ đề nghị. Hai lịch hẹn trùng không tự tạo ra hai mục đối chiếu cho cùng một dòng dịch vụ trong bài tập. Tương tự, gộp hồ sơ người bệnh trùng là một quy trình định danh có phê duyệt và lưu vết riêng, không phải lý do xóa hoặc đổi mã hồ sơ đề nghị đã nằm trong ảnh chụp cũ.

## 3. “Kỳ gửi” trong mô hình nội bộ

### 3.1. Công bố rõ căn cứ chọn kỳ

Ví dụ, cơ sở hư cấu dùng kỳ `SIM-KA` và `SIM-KB` chỉ làm hai nhãn học tập. Căn cứ chọn `SIM-KA` là **mốc hoàn tất kiểm tra hồ sơ nội bộ**, không phải ngày hẹn, ngày phát sinh dịch vụ hay ngày thu tiền. Mỗi lần đánh giá có một mốc chụp dữ liệu `SIM-T1`, `SIM-T2`; đây là thứ tự sự kiện giả lập, không đại diện cho giờ chốt hoặc thời hạn thực tế.

Cần tách bốn thông tin:

1. **Kỳ nguồn:** nhãn dùng để phân tích hoạt động dịch vụ.
2. **Kỳ gom:** nhãn dùng để quản lý hàng đợi của bộ phận lập lô.
3. **Mốc đánh giá:** thời điểm logic xác định phiên bản nguồn nào được đọc.
4. **Mốc chốt:** thời điểm logic người duyệt chấp nhận một ảnh chụp cụ thể.

Một hồ sơ có kỳ nguồn cũ vẫn có thể được gom trong kỳ nội bộ mới khi việc kiểm tra hoàn tất muộn. Cần lưu lý do chuyển kỳ, không sửa lại ngày nguồn cho vừa kỳ. Quy tắc chọn kỳ của bài là quyết định thiết kế giả lập, không được trình bày thành nghĩa vụ áp dụng ngoài đời.

### 3.2. Khóa phân nhóm

Trong tình huống này, khóa nhóm gồm:

- Cơ sở lập hồ sơ: `SIM-CS-A`.
- Nhóm mô phỏng BCT: `SIM-BCT-A` hoặc `SIM-BCT-B`.
- Kỳ gom: `SIM-KA`.
- Đơn vị đo: điểm đối chiếu lớp học không quy đổi, tính bằng số nguyên; dữ kiện đã cho không cần làm tròn.
- Nhóm xử lý: đề nghị ban đầu hoặc hồ sơ điều chỉnh nội bộ.
- Phiên bản bộ quy tắc: `SIM-RULE@hxA7`.

Không trộn hai nhóm mô phỏng BCT vào cùng lô chỉ vì họ có hồ sơ cùng kỳ. Nếu đơn vị thiết kế muốn tách thêm theo cơ sở, loại mục đối chiếu hay người phụ trách, cần công bố tác động tới chống trùng và đối chiếu. Không thêm khóa tùy ý để lách một cảnh báo trùng.

### 3.3. Cổng kiểm tra trước khi đưa vào lô

Một hồ sơ chỉ được chọn khi thỏa toàn bộ điều kiện mô phỏng:

- Có định danh người bệnh được xác minh theo quyền hạn và liên kết đúng lượt, chỉ định, dòng dịch vụ.
- Có phiên bản nguồn được xác nhận và các bằng chứng vận hành bắt buộc trong kịch bản.
- Không còn dòng dịch vụ đã hủy nhưng chưa có bản điều chỉnh điểm do giáo viên cung cấp và vai trò phụ trách xác nhận.
- Có hai cột NB/BCT được giáo viên cho sẵn và phép đối chiếu tổng; không tính mức hưởng hoặc xác định ai phải trả ngoài đời.
- Không bị khóa do đang rà soát gộp hồ sơ, sửa kết quả hoặc sai liên kết.
- Không có cùng mục đối chiếu trong một vị trí chiếm dụng đang hiệu lực của hàng đợi lập lô.
- Thuộc phạm vi dữ liệu và quyền xử lý của người lập lô.

Các trường hợp bị loại phải có mã lý do, người phụ trách xử lý và lần đánh giá lại dự kiến trong quy trình học tập. “Không được chọn” không đồng nghĩa với từ chối quyền lợi.

## 4. Danh tính, phiên bản và sổ thành viên

### 4.1. Các loại mã không được dùng thay nhau

| Khái niệm | Ví dụ hư cấu | Điều gì làm thay đổi? |
|---|---|---|
| Mã hồ sơ đề nghị | `SIM-HS-B` | Giữ ổn định khi cùng hồ sơ được chỉnh sửa |
| Phiên bản hồ sơ | `SIM-HS-B@hxA7`, `SIM-HS-B@hxK4` | Nguồn hoặc nội dung hồ sơ được sửa và xác nhận lại |
| Mã lô | `SIM-LO-A` | Danh tính ổn định của nhóm công việc |
| Phiên bản lô | `SIM-LO-A@bxP3`, `SIM-LO-A@bxQ8` | Thành viên, bản nguồn, số tổng, quy tắc hoặc bằng chứng được chốt thay đổi |
| Mã thao tác nội bộ | `SIM-OP-01` | Ghi nhận mỗi yêu cầu thao tác, kể cả thao tác lặp |

Hai lần bấm chuyển nhóm cùng một phiên bản không tạo thành hai phiên bản lô. Ngược lại, chỉ thay một tài liệu bằng chứng mà không đổi tổng điểm vẫn có thể làm thay đổi nội dung được duyệt, vì vậy phải đánh giá lại phiên bản lô.

### 4.2. Dữ liệu cần có trong ảnh chụp

Đây là mô hình thông tin phục vụ phân tích, không phải cấu trúc tệp nộp hoặc giao thức tích hợp:

| Nhóm | Thông tin tối thiểu trong bài |
|---|---|
| Định danh lô | Mã lô, phiên bản, khóa nhóm, kỳ gom, mốc đánh giá, bộ quy tắc |
| Quan hệ phiên bản | Phiên bản trước, lý do thay đổi, người tạo, người duyệt, quyết định thay thế |
| Thành viên | Mã hồ sơ, bản hồ sơ, khóa mục đối chiếu, các dòng nguồn, lý do chọn |
| Bằng chứng | Tham chiếu đúng bản lượt, chỉ định, kết quả và điều chỉnh liên quan |
| Tổng kiểm soát | Số hồ sơ, số dòng, tổng điểm, điểm cột NB, điểm cột BCT |
| Đối chiếu thay đổi | Hồ sơ thêm, bỏ, đổi bản; chênh lệch từng cột điểm |
| Vận hành | Trạng thái, người sở hữu hàng đợi, dấu bàn giao nội bộ |
| Kiểm toán | Người thực hiện, vai trò, sự kiện, kết quả, lý do, liên kết ảnh chụp bị tác động |

**Khóa mục đối chiếu** là token mờ ổn định do giáo viên gán cho một phần dòng nguồn cần kiểm tra trùng trong lớp học. Nó không xác định trách nhiệm thanh toán và không được suy ra từ tên người bệnh hoặc số điểm. Sổ thành viên cho biết token này đã được đặt vào hồ sơ và lô nào để phát hiện trùng.

Nếu một bài tập có nhiều cột mô phỏng, giáo viên phải cho sẵn các phần và token tách biệt. Cổng chống trùng xét đúng token, không cấm mọi hồ sơ chỉ vì cùng một dịch vụ và cũng không cho phép cộng vượt dữ kiện đã cho. Tình huống chính bên dưới chỉ có một nhóm BCT trên mỗi hồ sơ; không có bước xác định phần trách nhiệm thực tế.

### 4.3. Tập lịch sử và tập đang hiệu lực

`SIM-LO-A@bxP3` và `SIM-LO-A@bxQ8` có thể cùng tồn tại để truy vết. Điều đó không có nghĩa cùng một mục đối chiếu được xử lý hai lần.

- Lịch sử giữ nguyên mọi thành viên của từng bản đã chốt.
- Chỉ có một phiên bản đang hiệu lực của `SIM-LO-A` trong hàng đợi mô phỏng.
- Vị trí chiếm dụng của mục đối chiếu chuyển từ bản cũ sang bản mới khi quyết định thay thế thành công.
- Nếu bản mới chưa được duyệt, bản cũ vẫn là bản hiệu lực nhưng phải bị chặn bàn giao khi có thay đổi nguồn chưa giải quyết.
- Nếu chuyển thay thế thất bại, không để cả hai bản cùng hiệu lực, cũng không làm mất dấu chiếm dụng của bản cũ.

Nguyên tắc này phải được kiểm tra cả khi hai người lập lô đồng thời, không chỉ qua thông báo trên màn hình.

## 5. Luồng lập và chốt phiên bản lô

```mermaid
flowchart TD
    A["Chọn khóa nhóm và mốc đánh giá mô phỏng"] --> B["Lấy hồ sơ ứng viên và bản nguồn"]
    B --> C{Đủ cổng kiểm tra nội bộ?}
    C -->|Không| D[Giữ hàng đợi ngoại lệ và lý do]
    C -->|Có| E[Kiểm tra mục đối chiếu đang bị chiếm dụng]
    E --> F{Không trùng và đúng phạm vi?}
    F -->|Không| D
    F -->|Có| G[Lập bản nháp và tổng kiểm soát]
    G --> H["Người khác rà soát nội dung và nguồn"]
    H --> I{Nguồn còn khớp tại lúc chốt?}
    I -->|Không| J[Chặn chốt và đánh giá lại]
    J --> B
    I -->|Có| K[Chốt ảnh chụp phiên bản bất biến]
    K --> L["Đánh dấu chuyển nhóm nội bộ"]
    K --> M{Nguồn thay đổi sau chốt?}
    M -->|Có| N[Chặn bàn giao và lập đề xuất phiên bản mới]
    N --> G
```

Token hxA7/hxK4 và bxP3/bxQ8 chỉ phân biệt các ảnh chụp; quan hệ thay thế và sổ sự kiện mới xác định bản trước/sau. Không giải mã token thành ngày, số thứ tự ngoài hệ thống hoặc trạng thái bên chi trả.

Các trạng thái học tập có thể là `NHAP`, `CHO_DUYET`, `DA_CHOT`, `DA_CHUYEN_NOI_BO`, `DA_THAY_THE`, `DA_HUY_NOI_BO`. Không ánh xạ chúng sang trạng thái của một bên chi trả hoặc một tiêu chuẩn bên ngoài.

`CAN_RA_SOAT_NGUON` là cờ chặn vận hành gắn với lô, không phải hành động sửa nội dung ảnh chụp. Khi cờ được bật, người xem vẫn thấy chính xác bản đã chốt, kèm cảnh báo rằng chưa được tiếp tục bàn giao. Sự kiện phát hiện thay đổi và quyết định giải quyết được lưu riêng.

Điểm kiểm soát quan trọng nằm ngay trước chốt: đối chiếu lại bản nguồn, quyền truy cập, vị trí chiếm dụng và số tổng. Nếu nguồn đã đổi từ `hxA7` sang `hxK4` sau lúc người lập mở màn hình, không được chốt dựa trên xác nhận cũ. Chốt phải thành công trọn vẹn cho danh sách và vị trí chiếm dụng, hoặc không thay đổi trạng thái hiệu lực.

## 6. Sản phẩm mẫu: một kỳ gom, hai nhóm mô phỏng

### 6.1. Dữ kiện đầu vào

Bộ dữ liệu này chỉ dùng trong lớp học. Đơn vị ở mọi ô số là **điểm không quy đổi**; tổng điểm và hai cột NB/BCT được giáo viên cung cấp nguyên vẹn. Người học chỉ kiểm tra phép cộng, phiên bản, thành viên và dấu vết, không suy ra tỷ lệ hay số tiền ngoài đời.

| Hồ sơ ứng viên | Nhóm mô phỏng | Tổng điểm | Điểm cột NB | Điểm cột BCT | Tình trạng ở SIM-T1 |
|---|---|---:|---:|---:|---|
| SIM-HS-A@hxA7 | SIM-BCT-A | 1.200 | 300 | 900 | Đủ kiểm tra nội bộ |
| SIM-HS-B@hxA7 | SIM-BCT-A | 800 | 200 | 600 | Đủ kiểm tra nội bộ tại mốc này |
| SIM-HS-C@hxA7 | SIM-BCT-A | 500 | 100 | 400 | Chưa xác nhận tham chiếu bản kết quả |
| SIM-HS-D@hxA7 | SIM-BCT-B | 500 | 150 | 350 | Đủ kiểm tra, khác khóa nhóm |
| SIM-HS-E@hxA7 | SIM-BCT-A | 400 | 120 | 280 | Cùng mục đối chiếu đang ở lô hiệu lực khác SIM-LO-CU@bxP3 |

Trong mỗi dòng, tổng điểm = điểm cột NB + điểm cột BCT. Hai nhãn này không xác nhận ai được hưởng hoặc phải trả. Nếu một bộ bài tập khác có điểm chưa phân bổ, phải biểu diễn riêng và quy định cổng kiểm tra, không tự đẩy chênh lệch vào cột NB.

### 6.2. Chốt bản đầu

Tại SIM-T1, người lập chọn SIM-CS-A / SIM-BCT-A / SIM-KA / SIM-RULE@hxA7:

- SIM-HS-A@hxA7 và SIM-HS-B@hxA7 được đưa vào SIM-LO-A@bxP3.
- SIM-HS-C@hxA7 ở hàng đợi thiếu bằng chứng; không đưa điểm của hồ sơ này vào tổng.
- SIM-HS-D@hxA7 thuộc nhóm SIM-BCT-B nên không vào SIM-LO-A.
- SIM-HS-E@hxA7 bị chặn vì mục đối chiếu đang có vị trí hiệu lực khác. Người phụ trách phải xác minh lô cũ; đổi mã hay chuyển kỳ không giải quyết xung đột.

**Đầu ra bản đầu:** SIM-LO-A@bxP3 có đúng hai thành viên A và B ở bản hxA7; tổng điểm **2.000**, NB **500**, BCT **1.500**. Quyết định duyệt xác định đúng ảnh chụp, người duyệt khác người lập, và vị trí chiếm dụng của hai mục đối chiếu. Dấu chuyển nhóm chỉ xác nhận bàn giao bài tập nội bộ.

### 6.3. Thay đổi sau chốt và đầu ra bản thay thế

Tại mốc hư cấu SIM-T2 có hai sự kiện được giáo viên cung cấp:

1. Dịch vụ của SIM-HS-B bị hủy sau một **sự kiện thu giả lập** đã tồn tại trong sổ tình huống. Bộ phận phụ trách đã xác nhận hủy và cấp bản điều chỉnh lớp học: tổng điểm giảm 200, NB giảm 50, BCT giảm 150. SIM-HS-B@hxK4 có tổng **600**, NB **150**, BCT **450**. Sự kiện thu chỉ là bối cảnh lịch sử, không có tiền hay tài khoản thật. Lô không tạo hoặc xác nhận hoàn tiền.
2. Bộ phận sở hữu bằng chứng xác nhận đã liên kết đủ bằng chứng cho SIM-HS-C@hxA7; nội dung hồ sơ không đổi. Sự kiện xác minh có mã riêng. Nếu nội dung hồ sơ thay đổi thì phải cấp token bản nguồn khác, không giữ mã cũ để tiện thao tác.

Không sửa SIM-LO-A@bxP3. Bật cờ rà soát nguồn, chặn bàn giao tiếp và lập SIM-LO-A@bxQ8. hxA7, hxK4, bxP3 và bxQ8 là token lịch sử mờ; thứ tự trước/sau do sổ sự kiện và quan hệ thay thế xác định, không suy ra từ tên token.

| Thành viên | Trong bản bxP3 | Đề xuất bxQ8 | Lý do |
|---|---|---|---|
| SIM-HS-A | hxA7 | hxA7 | Không đổi |
| SIM-HS-B | hxA7 | hxK4 | Điều chỉnh hủy dịch vụ đã được xác nhận |
| SIM-HS-C | Không có | hxA7 | Bằng chứng đã được xác minh ở SIM-T2 |

| Chênh lệch và đầu ra | Tổng điểm | Điểm cột NB | Điểm cột BCT |
|---|---:|---:|---:|
| Thay SIM-HS-B@hxA7 bằng hxK4 | -200 | -50 | -150 |
| Thêm SIM-HS-C@hxA7 | +500 | +100 | +400 |
| Chênh lệch ròng | **+300** | **+50** | **+250** |
| SIM-LO-A@bxQ8 sau kiểm tra | **2.300** | **550** | **1.750** |

Kiểm chứng: 2.000 + 300 = 2.300; 500 + 50 = 550; 1.500 + 250 = 1.750; 550 + 1.750 = 2.300.

**Sản phẩm bàn giao hoàn chỉnh** gồm ảnh chụp bxQ8 với ba thành viên trên, khóa nhóm không đổi, ba tổng điểm, bảng chênh lệch, quan hệ “bxQ8 thay thế bxP3”, quyết định của người duyệt và các liên kết bằng chứng. Khi chấp nhận, việc chuyển vị trí chiếm dụng sang bxQ8 và đánh dấu bxP3 đã thay thế phải thành một kết quả nhất quán. bxP3 vẫn đọc được đúng hai thành viên và tổng 2.000 theo quyền. Báo cáo hiệu lực lấy bxQ8; báo cáo lịch sử có thể hiển thị cả hai nhưng không cộng thành 4.300.

### 6.4. Điều kiện nghiệm thu và lý do thiết kế

| Mã nội bộ | Given: điều kiện | When: thao tác | Then: đầu ra kiểm chứng |
|---|---|---|---|
| AC-01 | bxP3 đã chốt, nguồn B có bản hxK4 | Người lập mở lô cũ | bxP3 vẫn trỏ hxA7; có cờ rà soát và chặn bàn giao tiếp |
| AC-02 | Đề xuất bxQ8 có đúng ba dòng và nguồn được xác minh lại | Người khác duyệt đúng bản đề xuất | Ghi ba tổng 2.300 / 550 / 1.750 và quan hệ thay thế; chỉ bxQ8 hiệu lực |
| AC-03 | D khác nhóm, E còn xung đột | Người lập yêu cầu chốt | D và E không được lẫn vào tổng; mỗi hồ sơ có lý do và người xử lý |
| AC-04 | Chuyển nhóm bxQ8 đã có kết quả theo mã thao tác | Người dùng bấm lại cùng thao tác | Trả kết quả trước, không thêm vị trí hoặc tăng điểm |
| AC-05 | Nguồn hoặc quyền thay đổi sau khi mở bản đề xuất | Người duyệt xác nhận | Chặn chốt, lưu lý do và yêu cầu đánh giá lại; không tự chọn bản nguồn thay thế |
| AC-06 | Chưa xác định được kết quả thay bxP3 | Một người khác tiếp tục thao tác | Khóa bàn giao, đối chiếu sự kiện trước; không xác nhận hai bản cùng hiệu lực |

Bốn điểm phân tích thiết kế:

1. **Chốt tham chiếu đúng bản** để người duyệt có thể tái hiện đúng đầu vào đã duyệt, kể cả khi bằng chứng mới đã xuất hiện.
2. **Tách trạng thái hiệu lực khỏi lịch sử** để vừa giữ nguyên bản cũ vừa không đếm trùng trong báo cáo hiện hành.
3. **Giải trình ba cột độc lập** vì tổng chung đúng chưa chứng minh các cột NB/BCT được chép đúng từ dữ kiện giáo viên.
4. **Kiểm tra lại tại điểm chốt** vì quyền đọc, nguồn và vị trí chiếm dụng có thể đã khác lúc người lập mở màn hình.

Dấu vết nghiệm thu phải lần được từ bxQ8 tới SIM-HS-B@hxK4, dòng dịch vụ hủy, sự kiện xác nhận hủy và bản điều chỉnh lớp học; với C là đúng bản kết quả cùng sự kiện xác minh bằng chứng. Nhật ký có người thực hiện, vai trò, đối tượng/bản, kết quả, lý do và mốc sự kiện. Ghi chú “đã sửa” không đủ thay thế chuỗi này.

## 7. Nhánh ngoại lệ cần phân tích sâu

### 7.1. Hồ sơ được bổ sung sau khi kỳ đã chốt

Không mở khóa ảnh chụp cũ để chèn hồ sơ. Quy tắc học tập cho phép hai lựa chọn có phê duyệt: tạo phiên bản thay thế của lô còn trong kiểm soát nội bộ, hoặc chuyển hồ sơ sang một kỳ gom hư cấu khác có lý do. Lựa chọn nào cũng phải giữ kỳ nguồn, lịch sử bị giữ lại và người quyết định. Không lấy kỳ gom làm cách sửa bản chất của dịch vụ hoặc né kiểm tra trùng.

### 7.2. Gộp hồ sơ người bệnh trùng

Hai hồ sơ hành chính `SIM-NB-01` và `SIM-NB-02` có thể được kết luận cùng một người trong bài thực hành. Chỉ người có thẩm quyền mới phê duyệt gộp và lưu liên kết từ mã cũ sang mã chính. Các lô đã chốt vẫn giữ tham chiếu định danh tại lúc chốt; giao diện có thể hiển thị thêm mã chính hiện tại nhưng phải phân biệt hai thông tin.

Sau gộp cần rà soát các mục đối chiếu, lượt, chỉ định và hồ sơ đề nghị liên quan. Không xóa một hồ sơ đề nghị chỉ vì cùng người bệnh; cũng không cho qua hai mục đối chiếu giống nhau chỉ vì trước đó gắn hai mã người bệnh khác nhau. Nếu có xung đột, chặn xử lý và giao người phụ trách xác minh, không tự động gộp điểm hoặc xác định bên nào phải trả.

### 7.3. Trùng lịch hẹn

Hai lịch hẹn có thể cùng dẫn tới một lượt thực tế được xác minh. Danh sách ứng viên phải lần tới dịch vụ thực hiện và mục đối chiếu đã hình thành, không đếm số lịch hẹn. Nếu hai lượt thật khác nhau có dịch vụ giống nhau, không loại chỉ dựa trên cùng ngày, cùng tên dịch vụ hoặc cùng số điểm; cần người có quyền xác minh nguồn trước khi kết luận trùng.

### 7.4. Điều chỉnh kết quả có lưu vết

Ví dụ `SIM-KQ-07@hxK4` thay cho `SIM-KQ-07@hxA7` sau bước xác nhận của bộ phận có trách nhiệm. Bài chỉ xét mã bản và trạng thái hành chính, không xét nội dung chuyên môn.

Lô cũ tiếp tục trỏ đúng `hxA7`. Cờ rà soát ghi nhận kết quả đã có bản mới; người phụ trách xác định hồ sơ đề nghị có bị ảnh hưởng về bằng chứng, điều kiện chọn hay số điểm không. Khi cần thay bằng chứng trong lô, tạo bản hồ sơ/lô phù hợp và duyệt lại. Nếu kết luận không ảnh hưởng phạm vi hồ sơ, lưu kết luận có căn cứ, người quyết định và sự kiện nguồn; không âm thầm đổi tham chiếu sang `hxK4`.

### 7.5. Thao tác lặp, lỗi giữa chừng và hai người thao tác đồng thời

- **Bấm lặp:** tra cứu kết quả thao tác cùng mã trước khi tạo tác động mới. Mã thao tác khác nhau vẫn phải chịu cổng chống trùng mục đối chiếu.
- **Không biết thao tác đã thành công:** hiển thị trạng thái chưa xác định và đối chiếu sổ sự kiện nội bộ, không suy đoán thành công từ màn hình đóng lại.
- **Hai người cùng chọn hồ sơ:** cả hai có thể thấy ứng viên trước lúc chốt; chỉ một quyết định chiếm dụng được chấp nhận. Người còn lại nhận lý do xung đột và danh sách phải rà soát lại.
- **Lỗi khi thay `bxP3` bằng `bxQ8`:** giữ một bản hiệu lực rõ ràng và khóa bàn giao nếu chưa xác định được kết quả. Không tự đặt cả hai thành “đã chuyển”.

Đây là yêu cầu nghiệp vụ về tác động duy nhất và khả năng phục hồi, không phải chỉ dẫn kết nối hay truyền hồ sơ ra bên ngoài.

## 8. Quyền truy cập và trách nhiệm tại điểm bàn giao

| Vai trò học tập | Được làm trong phạm vi giao | Không tự làm |
|---|---|---|
| Nhân viên lập lô | Xem dữ liệu tối thiểu cần thiết, chọn ứng viên, lập bản nháp và giải trình chênh lệch | Sửa kết quả, phê duyệt gộp định danh, tự duyệt lô mình lập |
| Người duyệt nội bộ | Đọc bản chốt đề xuất, xem bằng chứng được cấp quyền, chấp nhận hoặc trả lại có lý do | Ghi đè hồ sơ nguồn để làm lô đạt điều kiện |
| Bộ phận quản lý định danh | Xác minh và phê duyệt liên kết/gộp hồ sơ theo phân quyền | Tự đổi tổng điểm của lô đã chốt |
| Bộ phận sở hữu bằng chứng | Xác nhận phiên bản nguồn và thông báo sửa đổi | Dùng quyền sửa nguồn để xóa dấu tham chiếu cũ |
| Bộ phận viện phí | Xác nhận đã chép đúng phân bổ điểm và bản điều chỉnh lớp học được cung cấp | Coi thay lô là đã hoàn tiền hoặc đã thu từ bên chi trả |
| Kiểm tra, kiểm toán | Đọc lịch sử phiên bản và sự kiện theo nhiệm vụ được giao | Sửa hoặc xóa sự kiện để làm sạch báo cáo |

Người lập lô cần biết bằng chứng có hợp lệ, đúng bản và đủ quyền sử dụng, không mặc nhiên cần đọc toàn bộ hồ sơ chuyên môn. Danh sách bàn giao nên dùng định danh tối thiểu thay vì sao chép họ tên, liên lạc và nội dung kết quả vào ghi chú tự do. Khi quyền đọc bằng chứng bị thu hồi hoặc hết phạm vi, việc mở bản lịch sử vẫn phải chịu kiểm tra quyền; lưu ảnh chụp không tạo quyền truy cập vĩnh viễn.

Nguồn gốc phiên bản trả lời “bản lô này hình thành từ đâu và do ai xác nhận”. Nhật ký kiểm toán trả lời “ai đã xem, thay đổi trạng thái, bị từ chối quyền hoặc bàn giao bản nào”. Hai loại dấu vết bổ sung cho nhau, không thay thế nhau.

## 9. Báo cáo và phép đối chiếu

Báo cáo cần ghi rõ đang xem **bản hiệu lực**, **toàn bộ lịch sử** hay **hàng đợi ngoại lệ**. Mỗi dòng tổng phải mở được tới danh sách thành viên và bản nguồn, trong quyền được cấp.

Các phép kiểm tra trọng yếu:

1. Số thành viên bằng số mã hồ sơ/bản được chọn, không dùng số lịch hẹn hoặc số người bệnh để thay thế.
2. Tổng điểm bằng tổng các dòng hồ sơ trong ảnh chụp, không lấy lại số hiện tại từ hồ sơ nguồn đang biến động.
3. Tổng điểm cột NB cộng tổng điểm cột BCT bằng tổng điểm trong giả định hai cột của bài.
4. Chênh lệch giữa hai phiên bản bằng tổng phần thêm, phần bỏ và phần thay bản; tách ba cột điểm thay vì chỉ giải thích tổng chung.
5. Sổ vị trí chiếm dụng đang hiệu lực không có hai vị trí cho cùng khóa mục đối chiếu; lịch sử có thể lặp khóa khi quan hệ thay thế rõ ràng.
6. Mọi hồ sơ bị giữ đều có lý do và người xử lý; mọi lô bị chặn nguồn có một quyết định giải quyết trước khi bàn giao tiếp.

Không cộng `bxP3` và `bxQ8` vào chỉ số khối lượng hiệu lực. Không gọi 1.750 điểm của SIM-LO-A@bxQ8 là “tiền bảo hiểm đã trả”. Đó là tổng cột BCT do giáo viên cung cấp, không phải tiền hoặc kết luận quyền lợi. Bàn giao nội bộ, quyết định xét duyệt ngoài đời và trạng thái thu/hoàn tiền là các khái niệm tách biệt; bài này chỉ thực hành khái niệm đầu.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách xử lý trong mô hình học tập |
|---|---|---|
| Danh sách lô đọc dữ liệu “mới nhất” mỗi lần mở | Người duyệt không chứng minh được đã duyệt bản nào | Chốt thành viên và tham chiếu đúng phiên bản |
| Đổi tên lô khi sửa nhưng không lưu quan hệ | Không biết bản nào thay bản nào | Mã lô ổn định, số phiên bản và lý do thay thế riêng |
| Tổng điểm đúng nhưng hồ sơ khác bản | Bằng chứng và điểm đối chiếu không còn cùng một ảnh chụp | Đối chiếu cả bản nguồn, thành viên, số tổng |
| Chống trùng chỉ theo mã hồ sơ | Cùng mục đối chiếu xuất hiện qua hai hồ sơ khác mã | Theo dõi token mục đối chiếu do giáo viên gán và liên kết dòng nguồn |
| Tự bỏ dòng hủy khỏi bản đã chốt | Mất giải thích điều chỉnh và khó đối chiếu lịch sử | Giữ bản cũ, tạo bản mới có chênh lệch |
| Kỳ nội bộ được mô tả như thời hạn ngoài đời | Người đọc tưởng nhãn kỳ tạo ra nghĩa vụ thực tế | Ghi rõ kỳ hư cấu và mục đích tổ chức nội bộ |
| Bản mới được duyệt nhưng quyền truy cập không kiểm tra lại | Bàn giao vượt phạm vi dữ liệu | Kiểm tra quyền ở thời điểm chốt và khi đọc lại |
| Đánh dấu chuyển nhóm bị hiểu là đã nhận tiền | Trộn bước bàn giao lớp học với giao dịch thực tế | Chỉ ghi sự kiện chuyển nhóm, không phát sinh hoặc xác nhận thu/hoàn tiền |

## Bài thực hành

Mỗi bài dưới đây dùng một bộ dữ kiện độc lập, không cộng với sản phẩm mẫu hay bài khác. Mọi giá trị là điểm lớp học không quy đổi; cột NB/BCT do giáo viên cho sẵn.

### Bài 1. Chọn thành viên và đối chiếu cơ bản

Kỳ gom SIM-KF dùng nhóm SIM-BCT-F. SIM-HS-F@hx31 có 480 điểm (NB 180, BCT 300), đã đủ bằng chứng; SIM-HS-G@hx62 có 220 điểm (NB 70, BCT 150), thiếu xác nhận bản kết quả; SIM-HS-H@hx94 có 300 điểm (NB 100, BCT 200), đã đủ bằng chứng nhưng thuộc SIM-BCT-H. Không mục nào đang bị chiếm dụng; các cổng khác đều đạt theo phiếu dữ kiện của giáo viên.

**Đầu ra:** Danh sách được chọn và bị giữ kèm lý do; số thành viên, ba tổng điểm; nêu một dữ kiện phải bổ sung trước khi đánh giá lại G. Không tự chuyển nhóm H.

### Bài 2. Bản kết quả đổi nhưng tổng điểm không đổi

SIM-LO-M@bx27 đã chốt một thành viên SIM-HS-M@hx52, tổng 700 điểm (NB 250, BCT 450), trỏ bằng chứng SIM-KQ-M@kx19. Giáo viên cung cấp sự kiện xác nhận bản kết quả mới SIM-KQ-M@kx83, không cung cấp kết luận ảnh hưởng tới hồ sơ và không thay số điểm. Chưa ai đánh giá lại nguồn.

**Đầu ra:** Viết ba điều kiện Given–When–Then cho việc mở bản cũ, tiếp tục bàn giao và giải quyết cờ rà soát. Nêu hai hướng giải quyết tùy kết luận của người phụ trách; chỉ rõ vì sao không tự đổi tham chiếu kx19.

### Bài 3. Gộp định danh, trùng lịch và thu hồi quyền

Trong bộ dữ liệu SIM-P, hai lịch hẹn SIM-LH-P và SIM-LH-Q đã được giáo viên xác nhận cùng dẫn tới một lượt và một dòng dịch vụ. Người có thẩm quyền cũng đã phê duyệt liên kết SIM-NB-P và SIM-NB-Q về mã chính SIM-NB-R. Hai hồ sơ đề nghị khác mã cùng trỏ mục đối chiếu SIM-MUC-P; mục này hiện bị lô SIM-LO-P@bx64 chiếm dụng. Người lập thứ hai vừa bị thu hồi quyền đọc bằng chứng, vẫn nhìn thấy mã lô trong hàng đợi.

**Đầu ra:** Lập bảng bốn kiểm soát: đếm lịch hẹn/lượt, kiểm tra trùng mục, bảo toàn định danh lịch sử, và truy cập bằng chứng. Mỗi dòng nêu được điều cho phép, điều phải chặn và dấu vết cần giữ. Không tự gộp tổng điểm hoặc cấp lại quyền.

### Bài 4. Thay bản đồng thời và giải trình toàn bộ

Dùng bộ dữ kiện thực hành độc lập sau:

- SIM-LO-X@bxP3 gồm SIM-HS-X@hxA7: tổng 900, NB 300, BCT 600; và SIM-HS-Y@hxA7: tổng 300, NB 100, BCT 200.
- Giáo viên cung cấp SIM-HS-Y@hxK4 giảm 60 điểm tổng, NB giảm 20 và BCT giảm 40.
- SIM-HS-Z@hxA7 mới đủ bằng chứng, tổng 500, NB 200, BCT 300; nhưng mục đối chiếu đang ở lô hiệu lực khác, chưa có quyết định giải quyết.
- Hai nhân viên cùng mở hai đề xuất thay bxP3. Một quyết định thay thế đã thành công trước; người còn lại chưa làm mới màn hình.

**Đầu ra:** Chọn thành viên đề xuất hợp lệ, tính ba tổng và chênh lệch; liệt kê dữ liệu bất biến của bxP3; mô tả kết quả cho người chốt sau; xác định dấu vết loại Z. Thêm tiêu chí xử lý khi phản hồi chốt bị mất. Không đổi mã hay chuyển kỳ để bỏ qua xung đột.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chỉ chọn F@hx31: một thành viên, tổng 480, NB 180, BCT 300; 180 + 300 = 480. G được giữ vì thiếu xác nhận đúng bản kết quả, cần sự kiện xác minh của vai trò sở hữu bằng chứng rồi kiểm tra lại mọi cổng. H không thuộc khóa nhóm nên không được cộng; “đủ bằng chứng” chưa đủ để cùng lô.

**Bài 2.** Ba điều kiện: (1) Given bx27 đã chốt, When mở lại, Then giữ tham chiếu kx19 và ba tổng cũ; (2) Given có sự kiện bản kx83 chưa đánh giá, When yêu cầu bàn giao, Then chặn và ghi lý do; (3) Given người phụ trách kết luận có căn cứ, When giải quyết cờ, Then lưu người quyết định, nguồn và kết luận trước khi tiếp tục. Nếu không ảnh hưởng, lưu kết luận rồi giải phóng cờ theo quyền; nếu phải thay bằng chứng, tạo bản hồ sơ và bản lô khác, duyệt lại dù tổng vẫn 700 / 250 / 450. Tự trỏ kx83 làm thay nội dung đã duyệt và phá khả năng tái hiện.

**Bài 3.**

| Kiểm soát | Được làm | Phải chặn | Dấu vết |
|---|---|---|---|
| Lịch hẹn/lượt | Lần hai lịch tới một lượt theo dữ kiện đã xác minh | Đếm thành hai dịch vụ chỉ vì hai lịch | Quan hệ lịch–lượt–dòng và sự kiện xác minh |
| Mục đối chiếu | Đưa xung đột vào hàng đợi người phụ trách | Tạo vị trí hiệu lực thứ hai cho SIM-MUC-P | Mục, lô đang chiếm dụng, lý do giữ, người xử lý |
| Định danh | Hiển thị liên kết mã chính hiện tại trong phạm vi quyền | Ghi đè mã định danh trong ảnh chụp cũ hoặc tự gộp điểm | Mã cũ, mã chính, quyết định phê duyệt và quan hệ hồ sơ |
| Bằng chứng | Hiển thị trạng thái tối thiểu còn được phép | Mở bằng chứng, dùng bản sao cũ để vượt thu hồi quyền hoặc tự cấp lại quyền | Quyết định từ chối truy cập với người, vai trò, bản và lý do |

Gộp định danh giải quyết danh tính hành chính; nó không thay kết luận kiểm tra trùng mục đối chiếu và không sinh quyền đọc mới.

**Bài 4.** Chọn X@hxA7 và Y@hxK4, giữ Z ngoài đề xuất. Bản mới: tổng 900 + 240 = **1.140**; NB 300 + 80 = **380**; BCT 600 + 160 = **760**. Bản cũ là 1.200 / 400 / 800, nên chênh lệch **-60 / -20 / -40**; 380 + 760 = 1.140. Giữ nguyên thành viên, token bản, bằng chứng, tổng, người duyệt và quyết định chốt của bxP3. Người chốt sau nhận xung đột do bản tiền nhiệm không còn hiệu lực, phải tải lại và rà soát, không được tạo bản hiệu lực thứ hai. Z có mã mục, lô đang chiếm dụng, lý do giữ và người xử lý. Nếu phản hồi chốt bị mất, tra kết quả theo mã thao tác/sổ sự kiện trước khi thử lại; khi chưa rõ thì khóa bàn giao, không suy đoán thất bại rồi tạo tác động mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kỳ nguồn và kỳ gom cần hai trường riêng dù thường có cùng nhãn?
2. Đổi bằng chứng nhưng không đổi tổng điểm có thể cần bản lô mới không? Vì sao?
3. Hai hồ sơ khác mã có đủ để kết luận không trùng mục đối chiếu không?
4. Cờ rà soát nguồn khác với sửa nội dung ảnh chụp ở điểm nào?
5. Tại sao lịch sử có hai bản nhưng báo cáo hiệu lực chỉ dùng một bản?
6. Nhật ký kiểm toán khác nguồn gốc phiên bản như thế nào?
7. Dấu chuyển nhóm nội bộ và cột điểm BCT cho phép kết luận gì về tiền thật hoặc quyền lợi?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Kỳ nguồn mô tả hoạt động gốc, kỳ gom tổ chức hàng đợi khi kiểm tra xong; tách riêng mới giải thích được hồ sơ hoàn tất muộn mà không sửa dữ kiện nguồn.
2. Có. Bằng chứng là một phần của nội dung được duyệt; nếu cần dùng bản khác thì phải đánh giá ảnh hưởng và tạo bản mới phù hợp, không chỉ so tổng điểm.
3. Không. Cùng mục đối chiếu có thể được gắn vào hai hồ sơ khác mã; phải lần về dòng nguồn, quan hệ định danh và vị trí hiệu lực đã được xác minh.
4. Cờ là sự kiện vận hành chặn tiếp bước trên một ảnh chụp giữ nguyên. Sửa ảnh chụp sẽ làm người xem không tái hiện được nội dung đã duyệt.
5. Hai bản mô tả hai ảnh chụp qua thời gian của cùng nhóm; cộng cả hai vào báo cáo hiệu lực làm đếm trùng. Quan hệ thay thế xác định bản hiện hành.
6. Nguồn gốc phiên bản giải thích dữ liệu được hình thành từ nguồn nào, bởi hoạt động và ai. Nhật ký kiểm toán ghi các sự kiện sử dụng hoặc bị từ chối như xem, đổi trạng thái và bàn giao; cần cả hai để lần nguồn và kiểm soát quyền.
7. Chỉ kết luận đã có bước bàn giao bài tập và một giá trị đối chiếu do giáo viên cho. Chúng không xác nhận đã nộp hồ sơ thật, được duyệt quyền lợi, có nghĩa vụ thanh toán hay đã thu/hoàn tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ căn cứ kỳ gom, kỳ nguồn và các mốc logic; không trình bày thành thời hạn thực tế.
- [ ] Giữ riêng hồ sơ người bệnh, lịch hẹn, lượt, chỉ định, kết quả và hồ sơ đề nghị.
- [ ] Mỗi thành viên có đúng token bản nguồn và chuỗi bằng chứng được cấp quyền.
- [ ] Danh sách bị giữ có lý do, người phụ trách và cổng phải kiểm tra lại.
- [ ] Tổng điểm bằng NB + BCT theo dữ kiện giáo viên; không suy ra mức hưởng, giá hoặc trách nhiệm thật.
- [ ] Mọi thay đổi sau chốt có giải trình thêm/bỏ/đổi bản và chênh lệch ba cột.
- [ ] Gộp hồ sơ và trùng lịch không tự gộp điểm hoặc bỏ kiểm tra trùng mục.
- [ ] Có cờ chặn khi nguồn thay đổi, đường giải quyết có căn cứ và người có quyền quyết định.
- [ ] Thử bấm lặp, hai người chốt và phản hồi mất; chỉ một kết quả hiệu lực được ghi nhận.
- [ ] Báo cáo hiệu lực không cộng các bản đã thay thế; lịch sử vẫn đọc lại được đúng nội dung trong quyền cho phép.
- [ ] Kiểm tra quyền khi chốt và khi đọc lại; người lập không tự duyệt, không dùng ảnh chụp để vượt thu hồi quyền.
- [ ] Không có dữ liệu thật, tệp nộp, mã hóa chuẩn, kết nối ngoài, hướng dẫn né kiểm soát hoặc lời khuyên lâm sàng/pháp lý/tài chính.

## Tài liệu tham khảo

Các nguồn chính thống sau chỉ được dùng để tra khái niệm về đối tượng yêu cầu, nguồn gốc dữ liệu và nhật ký. Mô hình lô, điểm, token, kỳ và quy tắc lớp học trong bài là thiết kế riêng, không phải đặc tả triển khai hay hướng dẫn gửi hồ sơ.

1. [HL7 FHIR R4 — Claim](https://hl7.org/fhir/R4/claim.html): tra phần Boundaries and Relationships để phân biệt đối tượng yêu cầu với phản hồi xét duyệt. Bài không sao chép trường, bộ mã, cấu trúc tệp hay giao dịch của chuẩn.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra Scope and Usage, Boundaries and Relationships để phân biệt nguồn, hoạt động, tác nhân và tham chiếu đúng phiên bản khi truy vết.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra Background and Context về sự kiện bảo mật, quyết định truy cập và khác biệt với nguồn gốc dữ liệu. Dùng để đặt câu hỏi nghiệm thu nhật ký nội bộ, không suy ra quyền đọc thực tế.
