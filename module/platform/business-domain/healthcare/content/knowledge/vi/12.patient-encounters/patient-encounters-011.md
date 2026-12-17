# Liên kết lần quay lại nhận kết quả với lượt khám ban đầu

> **Trọng tâm:** Một lần quay lại quầy nhận kết quả phải truy được về lượt khám phát sinh dịch vụ và đúng phiên bản kết quả đã phát hành. Việc người bệnh có mặt tại cơ sở lần nữa không tự động đồng nghĩa với một lượt khám mới.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn nhận kết quả, lượt khám gốc, chỉ định dịch vụ, kết quả và lần bàn giao.
- Thiết kế đường liên kết từ bản kết quả thực sự được giao về đúng chỉ định, lượt khám và phiên bản phát hành.
- Đặt điểm kiểm soát danh tính, quyền đại diện, trạng thái phát hành và dấu vết bàn giao.
- Phân loại việc giao hành chính với yêu cầu tương tác mới theo quy trình đã duyệt, không tự mở lượt khám hoặc phát sinh phí chỉ vì người bệnh quay lại.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế. Tất cả mã định danh, thời điểm, mức phí và chính sách bên dưới là **giả lập để thiết kế, kiểm thử nghiệp vụ**, không phải quy định áp dụng chung. Nội dung không diễn giải kết quả, không hướng dẫn chẩn đoán hoặc điều trị.

## 1. Bài toán vận hành: quay lại cơ sở nhưng không làm mất nguồn gốc

Một lượt khám có thể kết thúc phần tiếp nhận trong khi một số kết quả chưa sẵn sàng. Người bệnh sau đó quay lại, nhờ người đại diện nhận hộ hoặc sử dụng kênh điện tử được phép. Nếu hệ thống tạo một lượt khám mới cho mọi lần nhận, kết quả dễ bị gắn nhầm sang lượt mới; số lượt, công nợ và lịch sử sử dụng dịch vụ cũng bị phóng đại.

Ngược lại, ghi một dòng tự do “đã trả kết quả” vào hồ sơ người bệnh là chưa đủ. Cần trả lời được các câu hỏi cụ thể:

1. Kết quả thuộc chỉ định nào, phát sinh từ lượt khám nào?
2. Người nhận thực tế là người bệnh hay người đại diện nào, được phép nhận phần thông tin nào?
3. Đã giao bản nào, của phiên bản nào, tại thời điểm nào và qua kênh nào?
4. Nếu có bản điều chỉnh sau đó, lần giao cũ có còn được giữ nguyên để truy vết không?
5. Đây chỉ là bàn giao hành chính hay đã phát sinh một yêu cầu tương tác khác cần xử lý theo quy trình riêng?

Không dùng ngày người bệnh quay lại làm ngày phát sinh chỉ định. Không lấy “lượt đang mở gần nhất” để tự động thay cho lượt gốc. Trường hợp cùng một người có nhiều lượt trong thời gian ngắn, cách suy đoán này có thể trả nhầm kết quả dù tên người bệnh trùng khớp.

## 2. Những đối tượng phải tách biệt

| Đối tượng | Vai trò trong bài toán | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể của dịch vụ, liên kết lịch sử theo quyền được cấp | Một lần đến cơ sở hoặc giấy tờ của người nhận hộ |
| Lịch hẹn | Dự kiến thời gian, địa điểm, loại công việc cần phục vụ | Bằng chứng đã có mặt, đã được khám hoặc đã nhận kết quả |
| Lượt khám gốc | Ngữ cảnh nghiệp vụ phát sinh chỉ định | Lần quay lại nhận giấy tờ |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể trong ngữ cảnh lượt gốc | Kết quả đã được phép phát hành |
| Kết quả logic | Danh tính lâu dài của một báo cáo/kết quả có thể có nhiều phiên bản | Một tệp PDF bất kỳ có cùng tên |
| Phiên bản kết quả | Nội dung được quản lý theo một phiên bản cụ thể | Con trỏ “bản mới nhất” thay đổi theo thời gian |
| Bản phát hành | Gói kết quả được đơn vị có thẩm quyền cho phép giao, gắn với phiên bản và phạm vi người nhận | Bản nháp nội bộ hoặc bản in cũ còn ở quầy |
| Lần nhận/bàn giao | Sự kiện xử lý yêu cầu và giao một hoặc nhiều bản phát hành | Lượt khám mới hay chứng từ thu tiền |
| Quyền đại diện | Căn cứ xác minh người khác được nhận thông tin thay người bệnh | Quyền xem toàn bộ hồ sơ hoặc quyền quyết định tài chính mặc nhiên |

Một lượt khám có nhiều chỉ định. Một chỉ định có thể có nhiều thành phần kết quả hoặc nhiều lần phát hành. Một kết quả có thể được nhận nhiều lần qua các kênh hợp lệ. Vì vậy không đặt một cờ duy nhất `resultReceived = true` trên lượt khám rồi coi mọi kết quả của lượt đó đã được giao.

### Đường liên kết tối thiểu

```text
Hồ sơ người bệnh
  └─ Lượt khám gốc
       └─ Chỉ định dịch vụ
            └─ Kết quả logic
                 └─ Phiên bản kết quả
                      └─ Bản phát hành được phép giao
                           └─ Dòng bàn giao trong một lần nhận
```

Lần nhận còn liên kết đến người nhận, bằng chứng quyền đại diện nếu có, nhân viên thực hiện, kênh giao và các sự kiện kiểm soát. Lịch hẹn nhận kết quả có thể được tham chiếu nhưng không thay thế các liên kết nguồn gốc này.

Nếu một lần đến quầy nhận kết quả của nhiều lượt gốc, có thể có một yêu cầu phục vụ chung ở tầng tiếp nhận. **Từng dòng bàn giao vẫn phải giữ lượt gốc và chỉ định riêng**, không gom tất cả kết quả về một lượt được chọn tùy tiện.

### Mô hình minh họa

```mermaid
flowchart LR
    P[Hồ sơ người bệnh] --> E[Lượt khám gốc]
    E --> O[Chỉ định dịch vụ]
    O --> R[Kết quả logic]
    R --> V[Phiên bản cụ thể]
    V --> REL[Bản phát hành được duyệt]
    Q[Lần quay lại nhận] --> L[Dòng bàn giao]
    L --> REL
    L --> E
    Q --> REC[Người nhận thực tế]
    REC --> AUTH[Căn cứ nhận / quyền đại diện]
    Q -. có thể tham chiếu .-> A[Lịch hẹn nhận kết quả]
```

Liên kết trực tiếp từ dòng bàn giao đến lượt gốc giúp tra cứu nhưng không được mâu thuẫn với chuỗi chỉ định và kết quả. Nếu hai đường dẫn trả về hai lượt khác nhau, hệ thống phải giữ giao dịch để kiểm tra, không chọn một bên theo thứ tự ưu tiên rồi tiếp tục giao.

## 3. Chỉ giao hành chính hay cần tương tác mới?

Tên gọi “quay lại” mô tả việc người bệnh trở lại, không quyết định loại nghiệp vụ. Việc phân loại cần có tiêu chí, người được quyền quyết định và cách xử lý ngoại lệ do cơ sở phê duyệt.

| Tình huống | Cách xử lý vận hành | Điều không được tự làm |
|---|---|---|
| Chỉ nhận bản đã phát hành, không yêu cầu nội dung khác | Tạo yêu cầu nhận/bàn giao gắn lượt gốc; không tạo lượt khám mới theo chính sách giả lập của bài | Mở lượt khám, sao chép chỉ định hoặc tính lại phí dịch vụ gốc |
| Nhận lại bản đã giao hoặc nhận qua kênh khác | Tạo sự kiện giao lại, chỉ rõ bản và phiên bản, giữ sự kiện trước | Ghi đè thời điểm nhận lần đầu |
| Kết quả chưa đủ điều kiện phát hành | Ghi lý do đang chờ và đầu mối xử lý; hẹn lại nếu quy trình cho phép | Lấy bản nháp để đáp ứng người đang chờ |
| Người bệnh yêu cầu giải thích nội dung hoặc yêu cầu tương tác chuyên môn mới | Ghi yêu cầu và chuyển đến bộ phận được phân công; áp dụng quy trình phân loại đã duyệt | Nhân viên bàn giao tự diễn giải kết quả hoặc tự quyết định có cần khám mới |
| Quy trình đã duyệt xác định phải mở lượt tương tác mới và người có thẩm quyền đã chấp thuận | Tạo đối tượng đúng loại theo quy trình; nếu là lượt khám mới thì liên kết tham chiếu đến lượt gốc | Chuyển quyền sở hữu kết quả cũ sang lượt mới |
| Chưa rõ mục đích hoặc chưa rõ tiêu chí | Giữ yêu cầu ở trạng thái chờ phân loại, ghi đầu mối quyết định | Mặc định mọi lần đến đều là lượt khám hoặc mặc định mọi yêu cầu đều chỉ là giao giấy |

Không dùng trạng thái thanh toán, thời gian đã trôi qua hay số lần người bệnh quay lại làm tiêu chí duy nhất để quyết định mở lượt mới. Nếu quy trình có ngưỡng thời gian, phải chỉ ra phiên bản quy trình, phạm vi áp dụng và cách xử lý ngoại lệ.

Một lịch hẹn phục vụ tại quầy nhận có thể cần khung giờ, năng lực phục vụ và điểm danh. Nó vẫn có loại mục đích riêng. Nếu phần mềm chung yêu cầu ghi nhận một đối tượng tiếp xúc hành chính, đối tượng đó phải được phân loại rõ, có quan hệ với lượt gốc và được loại trừ/đếm riêng trong báo cáo phù hợp. Không vì hạn chế màn hình mà gắn nhãn mọi tiếp xúc là một lượt khám chuyên môn.

## 4. Quy trình bàn giao và các điểm chặn

### Bước 1: Tiếp nhận đúng yêu cầu

Tìm theo mã nhận, mã lượt hoặc chỉ định được cung cấp, sau đó xác minh thông tin theo quy trình. Không tìm chỉ bằng tên rồi chọn dòng đầu tiên. Ghi mục đích “nhận kết quả” hoặc yêu cầu khác bằng mã loại công việc phù hợp.

Nếu đã có yêu cầu đang xử lý của cùng người nhận cho cùng bản phát hành, nhân viên cần nhìn thấy để tránh hai quầy đồng thời xử lý. Khóa chống lặp không được ngăn một lần nhận lại hợp lệ có lý do và mã sự kiện mới.

### Bước 2: Xác minh chủ thể và quyền nhận

Xác định người bệnh là chủ thể của kết quả, người đang đứng tại quầy là người nhận thực tế. Với đại diện, kiểm tra căn cứ nhận, phạm vi, hiệu lực và các giới hạn kênh giao. Đạt kiểm tra danh tính chưa đồng nghĩa với được xem toàn bộ kết quả.

Chỉ thu thập, hiển thị và lưu bằng chứng ở mức cần thiết theo chính sách được duyệt. Không đưa ảnh giấy tờ, nội dung kết quả hoặc mã truy cập đầy đủ vào nhật ký phổ thông.

### Bước 3: Xác nhận chuỗi nguồn gốc

Dòng bàn giao phải trỏ đến đúng người bệnh, lượt gốc, chỉ định, kết quả và bản phát hành. Trạng thái lượt gốc đã đóng không phải lý do để đổi nguồn gốc sang một lượt mới. Ngược lại, lượt gốc đang mở cũng không chứng minh kết quả đã sẵn sàng giao.

Nếu chỉ định bị hủy, bị thay thế hoặc đang tranh chấp định danh, cần kiểm tra trạng thái phát hành và quy trình xử lý liên quan. Không suy ra “hủy chỉ định” đồng nghĩa với xóa kết quả, cũng không suy ra “có tệp” đồng nghĩa với được phép giao.

### Bước 4: Kiểm tra điều kiện phát hành

Nhân viên chỉ chọn bản phát hành đang được phép giao cho người nhận và kênh hiện tại. Màn hình cần phân biệt rõ:

- Chưa có kết quả.
- Có bản nháp nhưng chưa phát hành.
- Có bản phát hành hợp lệ.
- Bản đã bị thay thế hoặc thu hồi theo quy trình.
- Chỉ một phần kết quả trong lượt gốc đã sẵn sàng.

Với giao từng phần, liệt kê từng bản được giao và từng phần còn chờ. Không đánh dấu toàn bộ lượt “đã nhận đủ” chỉ vì một báo cáo đã được bàn giao.

### Bước 5: Chuẩn bị bản giao và kiểm tra lại ngay trước khi giao

Tạo bản in, gói điện tử hoặc đường dẫn theo kênh được duyệt, gắn với `releaseId` và phiên bản cụ thể. Có thể lưu dấu kiểm tra toàn vẹn của tệp nếu nền tảng hỗ trợ. Tên tệp “ket-qua-moi-nhat.pdf” không phải bằng chứng phiên bản.

Ngay trước khi giao, kiểm tra lại:

1. Quyền nhận vẫn còn hiệu lực và đúng phạm vi.
2. Bản phát hành vẫn được phép giao theo chính sách hiện tại.
3. Tệp/bản in đang cầm đúng với bản phát hành đã chọn.
4. Chưa có xung đột đồng thời khiến thao tác lặp hoặc chọn nhầm bản.

Nếu có bản mới hoặc quyền đã bị thu hồi trong lúc chuẩn bị, giữ thao tác và xử lý lại. Bản in không còn hợp lệ phải được kiểm soát theo quy trình bảo mật, không để lẫn trong khay giao. Việc xử lý bản in không làm mất nhật ký đã chuẩn bị trước đó.

### Bước 6: Ghi nhận đúng mức độ hoàn tất

Ghi người nhận thực tế, thời điểm, bản phát hành và kết quả giao. Phân biệt đã tạo tệp, đã gửi, đã phát tới nơi và đã được người nhận xác nhận theo khả năng của kênh. Không coi một lệnh gửi thành công ở hệ thống nội bộ là bằng chứng người nhận đã đọc.

Với giao trực tiếp, bằng chứng xác nhận nhận theo quy trình có thể là căn cứ đóng dòng bàn giao. Với kênh điện tử, chỉ gán mức trạng thái mà hệ thống có thể chứng minh. Lỗi mạng hoặc thiếu xác nhận cần một trạng thái chưa xác định/chờ đối soát, không được tự kết luận giao thất bại rồi gửi nhiều lần không kiểm soát.

### Bước 7: Đóng công việc hành chính, không đổi lượt gốc

Đóng yêu cầu khi tất cả dòng đã có kết quả xử lý rõ ràng. Phần còn chờ được giữ thành việc theo dõi có người phụ trách. Lượt khám gốc và chỉ định không được mở lại, sao chép hoặc chuyển chủ sở hữu chỉ để đóng yêu cầu nhận.

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu nhận] --> B[Xác minh danh tính và quyền nhận]
    B --> C{Đủ điều kiện?}
    C -- Không --> H[Giữ / từ chối theo lý do và chuyển đầu mối]
    C -- Có --> D[Đối chiếu người bệnh - lượt gốc - chỉ định]
    D --> E{Có bản phát hành được phép giao?}
    E -- Chưa --> W[Ghi phần đang chờ và đầu mối xử lý]
    E -- Có --> F[Chuẩn bị bản giao gắn đúng phiên bản]
    F --> G[Kiểm tra lại quyền và bản phát hành trước giao]
    G --> I{Còn hợp lệ và khớp bản thực tế?}
    I -- Không --> H
    I -- Có --> J[Thực hiện giao theo kênh được duyệt]
    J --> K[Ghi bằng chứng và trạng thái thực tế]
    K --> L[Đóng việc hoặc theo dõi phần còn chờ]
```

Nhánh yêu cầu tương tác mới được chuyển sang quy trình riêng tại bất kỳ bước tiếp nhận phù hợp nào. Nó không phải đường tắt để bỏ qua các điểm chặn phát hành hoặc quyền nhận.

## 5. Quản lý phiên bản: “đã nhận” luôn đi cùng “nhận bản nào”

Nên phân biệt ba lớp:

- **Kết quả logic:** định danh ổn định của báo cáo thuộc chỉ định gốc.
- **Phiên bản nội dung:** ví dụ `v1`, `v2`, có người lập, người duyệt và quan hệ thay thế theo quy trình.
- **Bản phát hành:** gói cụ thể được cho phép giao, có mã, thời điểm hiệu lực và trạng thái sử dụng. Một phiên bản có thể có các gói phát hành theo phạm vi/kênh nếu quy trình cho phép.

Không lưu chỉ `resultId` ở sự kiện bàn giao rồi khi tra cứu tự lấy nội dung mới nhất. Nếu làm vậy, một lần nhận `v1` trong quá khứ có thể bị hiển thị thành đã nhận `v2`, khiến cơ sở không còn biết bản nào thực sự đã tới người nhận.

Một dòng bàn giao tối thiểu cần lưu các tham chiếu bất biến:

| Nhóm trường | Dữ liệu minh họa | Ý nghĩa kiểm soát |
|---|---|---|
| Lần nhận và dòng giao | `RCV-011-01`, `LINE-01` | Phân biệt một sự kiện với lần giao lại |
| Nguồn gốc | `ENC-011-01`, `ORD-011-A` | Không gắn nhầm sang lượt mới |
| Kết quả và phiên bản | `RPT-011-A`, `v2` | Xác định nội dung được giao |
| Bản phát hành | `REL-011-A-02` | Xác định đúng gói được phép giao |
| Người nhận | `REP-011-01`, vai trò đại diện | Không ghi người bệnh là người nhận nếu người khác nhận hộ |
| Căn cứ quyền nhận | `AUTH-011-01`, phiên bản, thời điểm kiểm tra | Chứng minh phạm vi và hiệu lực lúc giao |
| Bằng chứng thực hiện | Kênh, thời điểm, nhân viên, mã xác nhận | Phân biệt chuẩn bị với giao thực tế |
| Tính toàn vẹn | Mã tệp hoặc dấu kiểm tra của bản được giao | Đối soát bản in/gói điện tử, không chỉ tên tệp |
| Kết quả thao tác | Đã giao, chờ xác nhận, thất bại hoặc từ chối kèm lý do | Không làm mất nhánh chưa hoàn tất |

Đây là mô hình nghiệp vụ minh họa, không phải tên trường bắt buộc của một chuẩn tích hợp.

### Bản điều chỉnh xuất hiện sau khi đã giao

Giả sử `v1` đã giao thật sự, sau đó đơn vị có thẩm quyền phát hành `v2` thay thế. Khi đó:

1. Giữ nguyên sự kiện đã giao `v1` và bằng chứng của nó.
2. Ghi quan hệ `v2` thay thế `v1`, người phê duyệt và thời điểm hiệu lực ở hệ thống nguồn có thẩm quyền.
3. Tạo việc xử lý bản thay thế theo quy trình đã duyệt; kiểm tra người được liên hệ, quyền nhận và kênh liên hệ tại thời điểm xử lý.
4. Nếu giao `v2`, tạo một dòng bàn giao mới có liên kết tới lần giao trước và lý do giao bản thay thế.
5. Theo dõi riêng việc thông báo và việc thực sự bàn giao. Thông báo rằng có bản mới không đồng nghĩa người nhận đã nhận bản đó.

Nhân viên quầy không sửa nội dung báo cáo, không tự đánh giá mức độ thay đổi và không diễn giải ý nghĩa chuyên môn. Họ chuyển các yêu cầu đó đến đơn vị được phân quyền. Các bản lịch sử bị thay thế không tiếp tục được giao theo luồng thông thường; yêu cầu lấy bản lịch sử cần quy trình truy xuất riêng nếu cơ sở cho phép.

### Cập nhật đồng thời tại thời điểm bàn giao

Không thể giải quyết bằng cách chỉ kiểm tra “mới nhất” lúc mở màn hình. Hệ thống cần một điểm chốt có kiểm soát và dấu vết kiểm tra. Nếu phát hiện bản khác được phát hành trước khi giao, chặn bản cũ theo chính sách đã duyệt. Nếu bản mới phát hành sau khi bản cũ đã được giao thực tế, giữ sự thật lịch sử và đi theo quy trình bản thay thế, không sửa ngược thời điểm.

Nếu ghi nhận trên hệ thống muộn hơn thao tác giao thực tế, cần ghi riêng thời điểm thực hiện và thời điểm nhập, lý do nhập muộn, người xác nhận. Không điều chỉnh thời điểm để tạo cảm giác bản mới đã được giao ngay từ đầu.

## 6. Quyền đại diện và ranh giới truy cập

Quyền đại diện không nên chỉ là một ô “có người nhà”. Với ca giả lập, cơ sở yêu cầu kiểm tra tối thiểu:

- Đại diện nào đang nhận, đã đối chiếu danh tính theo hình thức được chấp nhận chưa?
- Căn cứ đại diện nào được cơ sở chấp nhận theo quy trình hiện hành?
- Quyền đó áp dụng cho người bệnh nào, lượt nào hoặc nhóm tài liệu nào?
- Được xem, nhận bản giấy, nhận qua kênh điện tử hay chỉ làm thủ tục?
- Có giới hạn thời gian, điều kiện thu hồi hoặc phạm vi tài liệu không?
- Ai có thẩm quyền xác nhận trường hợp đặc biệt và lưu dấu vết phê duyệt ở đâu?

Quan hệ gia đình, việc cầm phiếu thu hoặc biết mã lượt không tự động thay thế căn cứ nhận kết quả. Một người được thanh toán hộ cũng không mặc nhiên được xem kết quả; người nhận kết quả hộ không mặc nhiên có quyền đề nghị hoàn tiền hoặc đổi bên chịu phí.

Nếu quyền chỉ bao phủ một phần tài liệu, hệ thống phải chọn/generate gói phát hành đúng phạm vi theo cơ chế đã duyệt. Nhân viên bàn giao không được tự xóa dòng, che nội dung hoặc sửa tệp để tạo “bản phù hợp”. Nếu chưa có gói hợp lệ, giữ yêu cầu và chuyển người có thẩm quyền.

| Vai trò vận hành | Quyền điển hình trong ví dụ | Giới hạn cần thể hiện |
|---|---|---|
| Nhân viên tiếp nhận | Tạo yêu cầu, tìm lượt theo quyền, ghi mục đích | Không cần thấy toàn bộ nội dung kết quả để ghi nhận đến nhận |
| Nhân viên bàn giao | Kiểm tra căn cứ nhận, chọn bản được phép, ghi bằng chứng | Không phát hành bản nháp, sửa kết quả hoặc tự diễn giải |
| Đơn vị phát hành có thẩm quyền | Duyệt, phát hành, điều chỉnh hoặc thu hồi theo quy trình | Tách dấu vết nội dung với thao tác giao tại quầy |
| Đầu mối kiểm tra quyền | Quyết định ngoại lệ trong phạm vi được giao | Phải ghi căn cứ và phạm vi, không dùng quyền vượt vai trò tùy ý |
| Bộ phận tài chính | Đối soát phí, phân bổ và hoàn tiền theo quyền | Không vì truy cập chứng từ mà mặc nhiên được xem nội dung kết quả |
| Người đại diện | Nhận đúng phần được phép qua kênh được phép | Không được mở rộng sang kết quả của lượt khác |

Đây là cách phân vai để phân tích, không phải quy định pháp lý về ai đương nhiên có quyền đại diện. BA phải đối chiếu quy định và chính sách thực tế với bộ phận có trách nhiệm trước khi triển khai.

## 7. Sản phẩm mẫu: nhận hộ đúng lượt gốc sau khi có bản thay thế

### 7.1. Dữ kiện giả lập

| Đối tượng | Mã và dữ kiện |
|---|---|
| Người bệnh | `PAT-011-01`, không dùng thông tin người thật |
| Lịch hẹn ban đầu | `APT-011-01`, mục đích tiếp nhận dịch vụ tại ngày N |
| Lượt khám gốc | `ENC-011-01`, mở ngày N, đã đóng phần tiếp nhận trong ngày N |
| Chỉ định | `ORD-011-A`, thuộc `ENC-011-01` |
| Kết quả logic | `RPT-011-A`, thuộc `ORD-011-A`; bài học không chứa nội dung chuyên môn |
| Bản đầu | `v1`, phát hành ngày N+1 thành `REL-011-A-01` |
| Đại diện | `REP-011-01` |
| Căn cứ đại diện | `AUTH-011-01`, cho phép nhận bản giấy của kết quả này; hiệu lực đến hết N+3, chưa bị thu hồi |
| Lịch hẹn quay lại | `APT-011-PICKUP`, mục đích nhận kết quả, không phải lịch khám mới |
| Yêu cầu nhận | `RCV-011-01`, tạo ngày N+2, tham chiếu lượt gốc |

Chính sách giả lập cho phép đóng lượt gốc khi kết quả còn chờ, và không thu phí cho lần giao hành chính này. Đây là dữ kiện bài tập, không phải kết luận áp dụng cho mọi cơ sở.

### 7.2. Diễn biến và quyết định

1. **08:40 ngày N+2:** Đại diện tới quầy. Nhân viên xác minh danh tính và `AUTH-011-01`, tìm đúng `ORD-011-A` thuộc `ENC-011-01`. Quầy chuẩn bị bản in từ `REL-011-A-01`.
2. **08:45:** Đơn vị có thẩm quyền phát hành `v2` thành `REL-011-A-02`; bản đầu được đánh dấu đã bị thay thế. Quầy không tạo hoặc sửa nội dung `v2`.
3. **08:50, trước bàn giao:** Điểm kiểm tra phát hiện `REL-011-A-01` không còn được phép giao qua luồng thường. Bản in cũ bị giữ để xử lý bảo mật. Sự kiện chuẩn bị bị hủy có lý do; chưa có sự kiện “đã nhận v1”.
4. Nhân viên kiểm tra quyền nhận vẫn hiệu lực, chọn đúng `REL-011-A-02`, chuẩn bị bản hợp lệ và đối chiếu bản thực tế với bản phát hành.
5. **08:55:** Hoàn thành bàn giao theo quy trình, lưu người nhận thật `REP-011-01` và bằng chứng. Dòng `LINE-01` của `RCV-011-01` trỏ đến `RPT-011-A/v2`, `REL-011-A-02`, `ORD-011-A`, `ENC-011-01`.
6. Hệ thống đóng yêu cầu nhận. `ENC-011-01` vẫn giữ trạng thái cũ; không sinh chỉ định mới, không thu lại phí dịch vụ.

Bảng đối soát sau xử lý:

| Câu hỏi | Trả lời phải truy xuất được |
|---|---|
| Người bệnh đã trực tiếp nhận chưa? | Chưa có bằng chứng người bệnh trực tiếp nhận; đại diện đã nhận theo căn cứ hợp lệ |
| Đã giao v1 chưa? | Chưa; v1 mới được chuẩn bị và đã bị chặn trước giao |
| Đã giao bản nào? | `REL-011-A-02`, phiên bản `v2`, lúc 08:55 ngày N+2 |
| Kết quả thuộc lượt nào? | `ENC-011-01`, qua chỉ định `ORD-011-A` |
| Có thêm lượt khám không? | Không trong ca chỉ giao hành chính này |
| Vì sao bản v1 không giao? | Bản phát hành đã bị thay thế trước điểm bàn giao |

### 7.3. Biến thể cần phân biệt

- Nếu `v1` đã được giao thật lúc 08:42, sự kiện đó phải còn nguyên. Việc phát hành `v2` lúc 08:45 tạo yêu cầu xử lý bản thay thế theo quy trình, không biến lần nhận 08:42 thành đã nhận `v2`.
- Nếu quyền đại diện bị thu hồi lúc 08:48, không giao lúc 08:55 dù đại diện đã qua kiểm tra lúc 08:40. Ghi lý do giữ, không giải thích nội dung kết quả cho người không còn quyền nhận.
- Nếu đại diện hỏi ý nghĩa của nội dung, nhân viên ghi nhận và chuyển yêu cầu theo quy trình tương tác mới. Việc đã có bản phát hành không cấp quyền tư vấn cho nhân viên quầy.
- Nếu người bệnh đề nghị một cuộc gặp mới và quy trình đã duyệt xác định cần lượt mới, lượt mới có mã riêng và liên kết tham chiếu `ENC-011-01`. Bản kết quả cũ vẫn thuộc chỉ định và lượt gốc.

### 7.4. Bộ tiêu chí chấp nhận cho ca mẫu

Sản phẩm BA là bộ quy tắc dưới đây cùng bảng đối soát ở mục 7.2. Mỗi hàng có thể chuyển thành một ca kiểm thử độc lập; các nhánh biến thể không được cộng thành diễn biến đã xảy ra của ca chính.

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | `RCV-011-01` chỉ nhận giấy, quyền hợp lệ, nguồn gốc khớp | Quầy tiếp nhận lúc 08:40 ngày N+2 | Gắn yêu cầu với `ENC-011-01`; ghi nhận đã xác minh, chưa ghi đã giao; không tạo lượt khám mới |
| AC-02 | Đã chuẩn bị `REL-011-A-01`, chưa giao; `REL-011-A-02` thay thế có hiệu lực lúc 08:45 | Kiểm tra trước giao lúc 08:50 | Chặn bản in cũ, giữ sự kiện chuẩn bị và lý do hủy bước chuẩn bị; không có dòng giao thành công `v1` |
| AC-03 | Đã chọn bản `REL-011-A-02`, quyền và bản vẫn hợp lệ, bản giấy khớp, có bằng chứng nhận lúc 08:55 | Nhân viên xác nhận giao | `LINE-01` ghi `REP-011-01`, `AUTH-011-01`, `RPT-011-A/v2`, `REL-011-A-02`, `ORD-011-A`, `ENC-011-01`, kênh trực tiếp, thời điểm và tham chiếu bằng chứng; yêu cầu được đóng |
| AC-04 | Trong biến thể độc lập, quyền bị thu hồi có hiệu lực lúc 08:48; chưa có giao thực tế | Nhân viên kiểm tra lúc 08:50 | Giữ yêu cầu với lý do quyền không còn hiệu lực, bảo vệ bản in, không giao `v1` hoặc `v2`; không dùng kết quả xác minh 08:40 để bỏ chặn |
| AC-05 | Trong biến thể độc lập, có bằng chứng đã giao `v1` lúc 08:42 trước khi `v2` được phát hành | Xử lý bản thay thế sau 08:45 | Sự kiện giao `v1` còn nguyên; mở việc xử lý bản thay thế; chỉ ghi giao `v2` khi có một sự kiện giao riêng đủ điều kiện và bằng chứng |

### 7.5. Vì sao chọn thiết kế này?

1. **Định danh dòng giao thay vì cờ trên lượt:** `LINE-01` chốt một bản phát hành và người nhận cụ thể. Cách này giữ được lịch sử khi nhận từng phần, nhận lại hoặc khi một yêu cầu chứa kết quả của nhiều lượt.
2. **Kiểm tra lại ở điểm giao thay vì chỉ ở bước tiếp nhận:** khoảng từ xác minh tới bàn giao có thể xuất hiện bản thay thế hoặc quyền bị thu hồi. Cần kiểm soát thay đổi đồng thời tại điểm chốt; nếu chưa xác định được thứ tự sự kiện thì giữ để đối soát, không suy đoán đã giao hợp lệ.
3. **Tách sự kiện phát hành với sự kiện bàn giao:** đơn vị có thẩm quyền chịu trách nhiệm `v2`; quầy chỉ giao đúng gói được phép. Vì vậy lỗi chọn bản không được sửa bằng cách quầy chỉnh tệp hoặc sửa ngược lịch sử.
4. **Tách yêu cầu hành chính với tương tác mới:** đóng `RCV-011-01` không thay đổi lượt gốc và không nhân đôi chỉ định hay khoản thu. Yêu cầu tương tác mới được chuyển và phân loại riêng, vẫn có thể tham chiếu kết quả của lượt cũ.

## 8. Lịch hẹn, hồ sơ trùng, hủy dịch vụ và phần phí mỗi bên chịu

Các quy trình liên quan có thể tác động đến lần nhận nhưng không được làm đứt nguồn gốc.

### 8.1. Tránh đặt trùng lịch nhận

Trước khi tạo `APT-011-PICKUP`, kiểm tra lịch nhận đang hiệu lực cho cùng yêu cầu và quy tắc năng lực của quầy. Nếu có lịch trùng, xử lý xác nhận, chuyển lịch hoặc hủy lịch theo quy trình; không tạo hai lượt khám để “giữ chỗ”. Một lịch khám mới có mục đích khác không được tự hủy chỉ vì trùng ngày với lịch nhận.

Lịch hẹn bị hủy không có nghĩa đã hủy chỉ định gốc. Lịch hẹn đã điểm danh cũng không có nghĩa bản kết quả đã được giao.

### 8.2. Phát hiện hồ sơ người bệnh có thể trùng

Nếu đại diện đưa một mã hồ sơ khác nhưng cùng tên, giữ bước giao để xác minh theo quy trình định danh. Không tự gộp hồ sơ, đổi chủ thể của kết quả hoặc chọn hồ sơ chỉ theo số điện thoại tương tự.

Nếu việc gộp đã được người có thẩm quyền phê duyệt, tra được mã chuẩn hiện hành và ánh xạ mã cũ. Lượt, chỉ định và bản phát hành giữ định danh nguồn gốc; lịch sử sự kiện giữ bối cảnh định danh tại thời điểm xảy ra cùng liên kết đến quyết định gộp. Không xóa các mã cũ khỏi dấu vết bàn giao. Quyền đại diện phải được đối chiếu lại với đúng chủ thể sau khi giải quyết định danh, không tự chuyển quyền chỉ vì hai hồ sơ được đánh dấu có khả năng trùng.

### 8.3. Phí của lần nhận không bằng phí dịch vụ gốc

Giả sử dòng dịch vụ gốc trong ca xuyên suốt có phí giả lập **600.000 đồng**, với phân bổ đã được phê duyệt cho bài tập:

| Khoản | Số tiền giả lập | Cách ghi nhận |
|---|---:|---|
| Người bệnh chịu | 180.000 đồng | Đã thu, gắn chứng từ của dịch vụ gốc |
| Bên bảo hiểm chịu | 420.000 đồng | Khoản phải thu theo quyết định phân bổ giả lập, chưa nhận tiền |
| Tổng phí dịch vụ gốc | 600.000 đồng | 180.000 + 420.000 |
| Lần nhận hành chính | 0 đồng | Không tạo khoản phải thu mới trong chính sách của ca này |

Lần quay lại không làm 420.000 đồng thành đã thu và không thu lại 180.000 đồng. Người đại diện nhận kết quả không trở thành người chịu phần phí của người bệnh. Các con số này không phải quy tắc chi trả bảo hiểm thực tế.

Nếu có tương tác mới cần thu phí theo chính sách đã duyệt, khoản đó có dòng dịch vụ, căn cứ và phân bổ riêng. Không sao chép hóa đơn cũ hoặc tự chuyển công nợ sang lượt mới. Nếu cơ sở có phí sao bản/giao nhận, BA cần mô hình hóa rõ căn cứ và đối tượng thu thay vì mặc định tất cả cơ sở đều miễn phí.

### 8.4. Một dịch vụ đã thu tiền bị hủy

Khi một chỉ định trong lượt gốc bị hủy sau thu tiền, xử lý hủy dịch vụ, điều chỉnh khoản thu và hoàn tiền theo quy trình tài chính riêng. Cần biết dòng dịch vụ nào bị hủy, bên nào đã trả bao nhiêu, bên nào còn phải trả và ai được quyền nhận hoàn. Không dùng người nhận kết quả làm người nhận hoàn mặc định.

Việc hoàn tiền không tự xóa lượt gốc, không xóa lịch sử kết quả và không đổi sự kiện đã giao thành chưa giao. Trạng thái cho phép phát hành phải được kiểm tra riêng theo quyết định của đơn vị có thẩm quyền. Nếu chưa rõ một bản có còn được giao sau thay đổi dịch vụ hay không, giữ để xử lý, không dùng chứng từ thu/hoàn thay cho quyết định phát hành.

Không mặc định việc còn công nợ là căn cứ giữ kết quả. Nếu có điều kiện bàn giao liên quan tài chính, điều kiện đó phải được bộ phận có trách nhiệm xác nhận hợp lệ và được ban hành trong quy trình; BA không tự đặt thêm từ suy luận của màn hình thu phí.

## 9. Trạng thái công việc và nhật ký có thể đối soát

### Không nhét mọi trạng thái vào lượt khám

Có thể quản lý ba chiều độc lập:

| Chiều | Ví dụ trạng thái | Lợi ích |
|---|---|---|
| Yêu cầu nhận | Đã tiếp nhận, đang xử lý, đang giữ, đã đóng, đã hủy | Biết công việc phục vụ đang ở đâu |
| Điều kiện từng dòng | Chờ xác minh, chờ phát hành, đủ điều kiện, không được giao | Biết vì sao một phần chưa thể bàn giao |
| Thực hiện giao | Chưa thực hiện, đã chuẩn bị, đang gửi, chờ đối soát, đã giao có bằng chứng, thất bại | Không biến việc in/gửi thành bằng chứng nhận |

Tên trạng thái cần được thống nhất trong dự án. Không được hiểu rằng mọi kênh đều có thể chứng minh mức “đã nhận”. Một yêu cầu đóng vì từ chối hoặc hủy phải có kết quả đóng tương ứng, không cộng vào thống kê giao thành công.

### Nhật ký tối thiểu theo sự kiện

Các sự kiện đáng lưu gồm tạo yêu cầu, xác minh danh tính, kiểm tra/đổi quyền, chọn bản phát hành, chuẩn bị, chặn bản, giao, xác nhận, ghi nhận lỗi, giao lại và đóng việc. Mỗi sự kiện cần có:

- Mã yêu cầu/dòng bàn giao và mã tương quan giữa các lần thử.
- Chủ thể người bệnh, lượt gốc, chỉ định và bản phát hành liên quan trong phạm vi cần thiết.
- Người thực hiện, vai trò, thời điểm xảy ra, thời điểm ghi nhận nếu khác nhau.
- Hành động, kết quả và mã lý do; tham chiếu căn cứ phê duyệt khi có ngoại lệ.
- Người nhận thực tế, kênh và căn cứ quyền nhận tại thời điểm liên quan.
- Tham chiếu bằng chứng được bảo vệ, không chép toàn bộ nội dung vào nhật ký chung.

Nhật ký và bằng chứng cần phân quyền truy cập, thời hạn lưu và cách sửa sai theo chính sách. Sửa một thông tin bàn giao nhập nhầm phải có sự kiện điều chỉnh và lý do, không xóa bản ghi cũ để mất dấu.

### Chống lặp và đối soát sau lỗi

- Nhấn “xác nhận giao” hai lần cho cùng một thao tác chỉ tạo một kết quả nghiệp vụ; các lần gọi lại được nhận diện bằng mã thao tác.
- Nhận lại bản giấy là một sự kiện có chủ đích khác, cần lý do và mã mới, không bị gộp mất bởi cơ chế chống lặp.
- Nếu kết nối gián đoạn sau khi giao giấy, đối soát bằng bằng chứng thực tế trước khi quyết định giao lại hoặc ghi nhận hoàn tất.
- Một kênh gửi lỗi không được ghi “đã nhận”. Nếu kênh không cho biết người nhận đã mở, lưu đúng mức trạng thái có bằng chứng.

## 10. Tiêu chí nghiệm thu cho luồng này

Các kiểm chứng sau bám vào nghiệp vụ của bài, không thay thế toàn bộ kiểm thử tích hợp của hệ thống:

1. **Gắn đúng lượt gốc:** Cho cùng người bệnh có hai lượt, khi chọn kết quả của chỉ định ở lượt thứ nhất thì dòng bàn giao vẫn trỏ về lượt thứ nhất, bất kể lượt thứ hai đang mở.
2. **Không phát sinh lượt khám do giao hành chính:** Với ca `RCV-011-01`, sau hoàn tất vẫn chỉ có lượt khám gốc trong phạm vi ca, không có chỉ định hoặc phí dịch vụ gốc bị nhân đôi.
3. **Chặn bản nháp:** Khi kết quả chưa được phát hành, nhân viên thấy lý do chờ và không thể giao bản nháp qua luồng thông thường.
4. **Chốt đúng bản trước giao:** Khi `v2` thay thế `v1` sau lúc in nhưng trước lúc giao, hệ thống chặn bản in `v1` và lưu dấu vết xử lý.
5. **Không viết lại lịch sử:** Khi `v1` đã giao thật rồi mới phát hành `v2`, truy xuất lịch sử vẫn thấy đã giao `v1`; việc giao `v2` là sự kiện khác.
6. **Đúng người nhận và phạm vi:** Đại diện chỉ được nhận tài liệu trong quyền đang hiệu lực. Trường hợp hết hạn/thu hồi trước giao bị giữ với lý do, không chỉ hiển thị cảnh báo rồi cho bỏ qua tùy ý.
7. **Từng phần rõ ràng:** Nếu hai kết quả đã phát hành và một còn chờ, hệ thống ghi đúng hai dòng đã giao và một phần chờ, không đánh dấu đã nhận đủ ba.
8. **Không trộn nghiệp vụ:** Yêu cầu giải thích được chuyển đúng đầu mối. Quầy không sửa nội dung, không tự tư vấn; lượt mới chỉ được tạo khi quy trình được duyệt xác định phù hợp.
9. **Không mất dấu sau gộp hồ sơ:** Tra cứu sau quyết định gộp được duyệt vẫn lần ra mã gốc, lượt gốc, bản đã giao và căn cứ người nhận tại thời điểm giao.
10. **Tài chính độc lập, có liên kết:** Tổng phân bổ dịch vụ gốc không đổi chỉ vì nhận lại; hủy/hoàn phải tham chiếu đúng dòng dịch vụ và người có quyền nhận hoàn.
11. **Thao tác lặp an toàn:** Hai lần gửi lại cùng mã thao tác không tạo hai lần giao thành công; yêu cầu nhận lại hợp lệ có mã mới và lý do riêng.
12. **Đúng bằng chứng của kênh:** Bản ghi đã chuẩn bị hoặc đã gửi không tự biến thành đã nhận khi chưa có bằng chứng tương ứng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong mô hình nghiệp vụ |
|---|---|---|
| Tạo lượt khám mới mỗi lần người bệnh tới | Tăng sai số lượt, có nguy cơ thu trùng, kết quả mất ngữ cảnh gốc | Phân loại mục đích; dùng yêu cầu bàn giao riêng và quan hệ tham chiếu |
| Gắn kết quả vào lượt mới nhất của người bệnh | Giao sai kết quả khi có nhiều lượt gần nhau | Đi theo chuỗi lượt gốc → chỉ định → kết quả → bản phát hành |
| Chỉ lưu cờ “đã trả” trên hồ sơ | Không biết nhận phần nào, bản nào hoặc ai nhận | Ghi từng dòng bản phát hành cùng người nhận và bằng chứng |
| Lưu liên kết luôn trỏ bản mới nhất | Lịch sử giao tự thay đổi khi kết quả điều chỉnh | Chốt mã phiên bản và bản phát hành bất biến |
| Kiểm tra quyền một lần lúc xếp hàng | Quyền có thể hết hiệu lực trước giao | Kiểm tra lại tại điểm bàn giao và lưu thời điểm/căn cứ |
| Coi người thanh toán hộ là người được xem kết quả | Mở quyền không đúng phạm vi | Tách quyền nhận thông tin với quyền thanh toán/nhận hoàn |
| Đánh dấu đã giao khi bấm in | Không phân biệt chuẩn bị với nhận thật | Tách trạng thái chuẩn bị và bằng chứng bàn giao |
| Ghi đè bản đã giao sau điều chỉnh | Không truy được ai đã nhận bản cũ | Giữ sự kiện gốc, tạo luồng xử lý bản thay thế |
| Nhân viên quầy tự sửa tệp để khớp quyền | Tạo bản ngoài kiểm soát phát hành | Chuyển đơn vị có quyền tạo gói phát hành hợp lệ |
| Dùng hoàn tiền để xóa toàn bộ lịch sử dịch vụ | Mất liên kết nguồn gốc và dấu vết giao trước đó | Tách trạng thái tài chính, trạng thái phát hành và sự kiện lịch sử |

## Bài thực hành

Bốn bài độc lập dưới đây đi từ truy liên kết đến kiểm soát ngoại lệ và thiết kế tổng hợp. Mã, số tiền và chính sách chỉ áp dụng trong từng bài; không cộng dữ kiện giữa các bài.

### Bài 1. Hai lượt cùng một người bệnh

`PAT-X` có `ENC-X1` phát sinh `ORD-X1` và `ENC-X2` phát sinh `ORD-X2`. `ENC-X1` đã đóng; `ENC-X2` đang mở. Người bệnh đến nhận bản `REL-X1-v1` của `RPT-X1/v1` thuộc `ORD-X1`, không yêu cầu tương tác khác. Danh tính đã được xác minh, bản vẫn được phép giao và đã có xác nhận người bệnh nhận trực tiếp. Chính sách ca giả lập coi đây là giao hành chính không thu phí.

**Đầu ra:** lập một dòng bàn giao gồm chuỗi nguồn gốc, người nhận, kênh và bằng chứng; liệt kê các đối tượng không cần tạo thêm và điều kiện đóng yêu cầu. Giải thích vì sao lượt đang mở không phải lựa chọn đúng.

### Bài 2. Quyền bị thu hồi trước giao

Đại diện được xác minh lúc 09:00. Bản đã phát hành được in lúc 09:05. Hệ thống ghi quyền đại diện bị thu hồi có hiệu lực lúc 09:07. Nhân viên chuẩn bị giao lúc 09:10; chưa có bàn giao thực tế.

**Đầu ra:** lập bảng ba hàng cho các mốc 09:00, 09:07 và 09:10, chỉ ra sự kiện đã xảy ra và quyết định hiện tại. Nêu cách xử lý bản in, những gì không được ghi thành “đã nhận”, căn cứ cần lưu và đầu mối xử lý tiếp. Phân biệt việc đã kiểm tra thành công trước đó với hiệu lực quyền tại thời điểm giao.

### Bài 3. Bản thay thế sau khi đã nhận

Người bệnh đã nhận `v1` có bằng chứng vào ngày N. Ngày N+1, đơn vị có thẩm quyền phát hành `v2` thay thế. Đến hết N+1 chưa có bằng chứng giao `v2`.

**Đầu ra:** viết hai dòng lịch sử tính đến hết N+1 và ba bước công việc cần mở theo quy trình bản thay thế. Giải thích vì sao không được sửa dòng ngày N thành đã nhận `v2` và điều kiện nào mới cho phép bổ sung sự kiện giao `v2`. Không diễn giải nội dung kết quả.

### Bài 4. Giao từng phần và ranh giới tương tác mới

`PAT-Z` có lượt gốc `ENC-Z`, hai chỉ định `ORD-ZA` và `ORD-ZB`. `RPT-ZA/v1` đã có bản hợp lệ `REL-ZA-1`; `RPT-ZB` chỉ có bản nháp, chưa có bản phát hành. `REP-Z` có căn cứ `AUTH-Z` đang hiệu lực, chỉ cho nhận bản giấy của `RPT-ZA`. Tại quầy, đại diện đã nhận đúng `REL-ZA-1` có bằng chứng, sau đó yêu cầu nhận thêm bản nháp của B và giải thích nội dung A. Quy trình giả lập yêu cầu chuyển yêu cầu giải thích cho đầu mối được phân công, chưa có quyết định mở lượt mới. Yêu cầu nhận ban đầu có hai dòng; phần còn chờ được tách thành việc theo dõi có người phụ trách trước khi đóng yêu cầu.

Phí dịch vụ A giả lập là **500.000 đồng**: người bệnh chịu và đã trả **150.000 đồng**, bảo hiểm chịu **350.000 đồng** còn phải thu. Lần giao hành chính miễn phí; không có hủy dịch vụ hay điều chỉnh khoản thu trong bài này.

**Đầu ra:** lập bảng trạng thái hai dòng nhận, ba tiêu chí Given–When–Then cho giao từng phần/quyền nhận/tương tác mới, và bảng đối soát bốn số: tổng phí A, người bệnh đã trả, bảo hiểm còn phải thu, khoản thu mới do giao hành chính. Nêu cách đóng yêu cầu mà không làm người đọc hiểu B đã giao, không mở lượt mới hoặc thu tiền ngoài dữ kiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4 sau khi tự giải</summary>

**Bài 1.** Dòng giao trỏ `PAT-X → ENC-X1 → ORD-X1 → RPT-X1/v1 → REL-X1-v1`; người nhận là chính `PAT-X`, kênh trực tiếp. Lưu mã yêu cầu/dòng, thời điểm giao, nhân viên, tham chiếu xác minh danh tính và bằng chứng xác nhận nhận. Không tạo thêm hồ sơ, lượt khám, chỉ định hoặc phí dịch vụ gốc. Có thể đóng yêu cầu khi dòng này có kết quả giao đủ bằng chứng và không còn phần chưa xử lý. `ENC-X2` đang mở không làm thay đổi nguồn gốc của `ORD-X1`, nên gắn sang đó là sai ngữ cảnh.

**Bài 2.**

| Mốc | Sự kiện và ý nghĩa |
|---|---|
| 09:00 | Xác minh đạt tại thời điểm đó; chưa phải bàn giao và không bảo đảm quyền tiếp tục có hiệu lực |
| 09:07 | Thu hồi có hiệu lực; cần tham chiếu căn cứ thu hồi, thời điểm và người/nguồn có thẩm quyền |
| 09:10 | Giữ thao tác, ghi lý do quyền không còn hiệu lực và thời điểm kiểm tra lại; chuyển đầu mối kiểm tra quyền theo quy trình |

Bản in lúc 09:05 được giữ và xử lý bảo mật, không giao cho đại diện. Giữ lịch sử xác minh và chuẩn bị, không tạo sự kiện giao thành công hay xác nhận người bệnh đã nhận. Chỉ tiếp tục khi có căn cứ hợp lệ được kiểm chứng lại, vì đã chuẩn bị giấy không khôi phục quyền bị thu hồi.

**Bài 3.** Hai dòng lịch sử là: ngày N đã giao `v1` có bằng chứng; ngày N+1 phát hành `v2` thay thế nhưng chưa có bằng chứng giao `v2`. Ba bước tiếp theo: (1) ghi quan hệ thay thế và căn cứ phát hành từ đơn vị có thẩm quyền; (2) tạo việc xử lý bản thay thế với người phụ trách, kiểm tra người được liên hệ/quyền/kênh hiện tại; (3) theo dõi thông báo và tổ chức giao lại theo quy trình. Nếu sau đó giao thật, ghi một sự kiện mới tham chiếu `v2`, bản phát hành, người nhận và bằng chứng, liên kết lần cũ. Không sửa dòng ngày N vì sự thật được chứng minh là đã giao `v1`, không phải `v2`.

**Bài 4.**

| Dòng | Kết quả xử lý và nguồn gốc |
|---|---|
| A | Đã giao `REL-ZA-1`, `RPT-ZA/v1`, `ORD-ZA`, `ENC-Z` cho `REP-Z` theo `AUTH-Z`; lưu thời điểm, nhân viên và bằng chứng thực tế |
| B | Chưa giao: chưa phát hành và không nằm trong quyền của `AUTH-Z`; ghi riêng cả hai lý do, chuyển việc chờ tới đầu mối phù hợp, không lấy bản nháp thay thế |

Ba tiêu chí chấp nhận: (1) Given A đủ điều kiện và B chỉ có nháp, When đối soát, Then chỉ A được tính là đã giao, B có việc theo dõi và người phụ trách; (2) Given quyền chỉ phủ A, When đại diện yêu cầu B, Then không mở nội dung B hoặc mở rộng quyền theo suy đoán, kể cả khi B được phát hành sau này; (3) Given có yêu cầu giải thích A nhưng chưa có quyết định lượt mới, When tiếp nhận, Then ghi và chuyển yêu cầu đúng đầu mối, quầy không diễn giải, không tự mở lượt mới hoặc chuyển quyền sở hữu kết quả.

Đối soát: tổng phí A **500.000**, người bệnh đã trả **150.000**, bảo hiểm còn phải thu **350.000**, thu mới do giao hành chính **0 đồng**; 150.000 + 350.000 = 500.000 là phân bổ, không phải toàn bộ đã thu. Đóng yêu cầu theo kết quả “giao một phần, phần B chuyển theo dõi” với liên kết việc chờ, không đóng theo mã “đã nhận đủ”. Việc nhận A không đổi bên chịu phí, không làm bảo hiểm đã thanh toán và không giải quyết điều kiện còn thiếu của B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn nhận đã điểm danh không đủ để kết luận đã bàn giao kết quả?
2. `resultId`, phiên bản nội dung và `releaseId` khác nhau ở đâu trong truy vết lần nhận?
3. Một bản đã phát hành hợp lệ có đồng nghĩa mọi người nhận đều được nhận bản đó không? Vì sao?
4. Nếu dòng bàn giao chỉ lượt A nhưng chuỗi chỉ định–kết quả dẫn về lượt B, hệ thống nên làm gì?
5. Nếu ghi nhận trên hệ thống sau khi giao giấy, cần lưu các mốc nào để không làm sai lịch sử?
6. Một người có quyền thanh toán hộ có đương nhiên được nhận kết quả và nhận tiền hoàn không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Điểm danh chỉ chứng minh một bước phục vụ của lịch hẹn. Để kết luận bàn giao cần xác định bản phát hành, người nhận thực tế, thời điểm và bằng chứng của kênh, nên không dùng lịch hẹn thay sự kiện nhận.
2. `resultId` chỉ kết quả logic lâu dài; phiên bản chốt nội dung tại một lần thay đổi; `releaseId` chỉ gói được phép giao với phạm vi/kênh tương ứng. Lưu cả ba tránh biến lịch sử đã giao bản cũ thành bản mới hoặc nhầm các gói cùng phiên bản.
3. Không. Tình trạng phát hành và quyền của người nhận là hai điều kiện độc lập; còn phải kiểm tra danh tính, phạm vi, kênh, hiệu lực và trạng thái thu hồi ngay trước giao.
4. Giữ thao tác, ghi xung đột và chuyển kiểm tra nguồn gốc; không chọn một tham chiếu làm đúng theo thứ tự ưu tiên. Hai đường phải nhất quán trước khi tiếp tục để tránh giao sai ngữ cảnh.
5. Lưu riêng thời điểm giao thực tế và thời điểm nhập, người nhập, lý do ghi muộn cùng căn cứ xác nhận. Cách này cho phép đối chiếu bản nào có hiệu lực lúc giao, không giả lập rằng thao tác thực tế xảy ra ở thời điểm nhập.
6. Không. Quyền thanh toán, nhận thông tin và nhận hoàn là các phạm vi khác nhau; phải kiểm chứng từng căn cứ để không mở rộng quyền từ một giao dịch tài chính.

</details>

## Checklist nghiệm thu

- [ ] Truy một dòng bàn giao về đúng người bệnh, lượt gốc, chỉ định, kết quả, phiên bản và bản phát hành; mọi đường tham chiếu nhất quán.
- [ ] Kiểm thử ca chỉ giao hành chính không tự tạo lượt khám, sao chép chỉ định hoặc thu lại phí dịch vụ gốc.
- [ ] Kiểm tra quyền nhận đúng người, phạm vi, kênh và hiệu lực tại điểm giao; ca thu hồi giữa lúc chuẩn bị và giao bị chặn.
- [ ] Chặn bản nháp, bản không còn được phép giao và bản in sai phiên bản; lưu lý do cùng cách xử lý bản in.
- [ ] Kiểm thử bản thay thế trước giao và sau giao cho hai lịch sử khác nhau; không sửa ngược sự kiện đã giao bản cũ.
- [ ] Giao từng phần tạo trạng thái riêng từng dòng, liên kết việc chờ có người phụ trách, không báo đã nhận đủ.
- [ ] Nhật ký phân biệt chuẩn bị, gửi, giao có bằng chứng và chờ đối soát; ghi riêng thời điểm thực hiện với thời điểm nhập khi cần.
- [ ] Nhấn lặp cùng mã thao tác không tạo thêm giao thành công; nhận lại hợp lệ có mã mới và giữ liên kết lần trước.
- [ ] Ca nghi trùng hồ sơ bị giữ xác minh; sau gộp có phê duyệt vẫn truy được mã cũ, nguồn gốc và căn cứ quyền ở thời điểm giao.
- [ ] Đối soát tách khoản người bệnh chịu/đã trả, bảo hiểm chịu/còn phải thu và phí giao hành chính; hủy/hoàn không xóa lịch sử giao.
- [ ] Yêu cầu giải thích được chuyển đúng đầu mối, không bị quầy diễn giải hoặc tự động tạo lượt mới; nếu có lượt mới vẫn giữ kết quả thuộc lượt gốc.
- [ ] Bằng chứng và nhật ký được phân quyền; không lưu nội dung kết quả, ảnh giấy tờ hoặc mã truy cập đầy đủ vào nhật ký chung.

## Kết luận

Liên kết đúng lần quay lại nhận kết quả không nằm ở việc chọn một lượt khám thuận tiện để lưu. Nó nằm ở khả năng chứng minh **đúng người bệnh, đúng lượt gốc, đúng chỉ định, đúng bản phát hành, đúng người nhận và đúng sự kiện thực tế**. Lần giao hành chính, tương tác mới, điều chỉnh kết quả và điều chỉnh tài chính có liên hệ nhưng là những quy trình khác nhau. Giữ ranh giới đó giúp cơ sở phục vụ tiếp mà không làm sai lịch sử, mở rộng quyền hoặc ghi nhận dịch vụ không thực sự xảy ra.

## Tài liệu tham khảo

Các trang chính thức dưới đây thuộc **HL7 FHIR R4, phiên bản 4.0.1**. Chúng hỗ trợ tra cứu ranh giới đối tượng và thông tin truy vết; các quy tắc bàn giao, thẩm quyền đại diện, miễn phí và mở lượt trong bài là quyết định thiết kế của ca giả lập, không phải yêu cầu mặc định của FHIR hoặc kết luận pháp lý tại Việt Nam.

1. [HL7 FHIR R4 — Encounter, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): tra cứu ranh giới Encounter với Appointment và việc phạm vi một lượt phụ thuộc bối cảnh, chính sách tổ chức; không suy ra mọi lần đến quầy đều phải mở lượt khám mới.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tra cứu `basedOn`, `subject`, `encounter`, `status`, `issued` và `presentedForm` khi đối chiếu báo cáo với yêu cầu, chủ thể và lượt nguồn; chỉ dùng phần quản lý thông tin, không diễn giải nội dung kết quả.
3. [HL7 FHIR R4 — Consent](https://hl7.org/fhir/R4/consent.html): tra cứu cách biểu diễn cho phép/từ chối theo người nhận, hành động, mục đích và thời hạn; một bản ghi Consent không tự thay thế việc xác minh thẩm quyền hay thực thi kiểm soát truy cập.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu dấu vết sự kiện an ninh, quyết định truy cập, chủ thể thực hiện và đối tượng liên quan; đối chiếu cách bảo vệ tính toàn vẹn nhật ký, không dùng nhật ký an ninh thay toàn bộ hồ sơ bàn giao nghiệp vụ.
5. [HL7 FHIR R4 — RESTful API, vread và history](https://hl7.org/fhir/R4/http.html): tra cứu đọc một phiên bản cụ thể và lịch sử tài nguyên khi máy chủ hỗ trợ; không đồng nhất số phiên bản tài nguyên kỹ thuật với phiên bản nội dung hoặc gói phát hành nghiệp vụ.
