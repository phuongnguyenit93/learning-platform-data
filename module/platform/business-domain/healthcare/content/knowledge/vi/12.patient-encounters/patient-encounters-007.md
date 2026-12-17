# Phân biệt hoàn tất chuyên môn với tất toán tài chính của lượt khám

> **Trọng tâm bài học:** “Đã được người có thẩm quyền xác nhận hoàn tất chuyên môn” và “Đã đối chiếu, xử lý xong nghĩa vụ tài chính trong phạm vi xác định” là hai kết luận khác nhau. **Nguyên tắc cốt lõi:** ghi nhận riêng hai chiều, kiểm tra bằng chứng của đúng chiều và không dùng một kết luận để tự động suy ra kết luận còn lại.

## Mục tiêu học tập

- Phân biệt được xác nhận hoàn tất chuyên môn, kết thúc tiến trình lượt và tất toán tài chính qua nguồn xác nhận, phạm vi và bằng chứng.
- Thiết kế được trạng thái độc lập cho hai chiều, kèm các lý do chưa tất toán có thể tồn tại đồng thời.
- Tính được phí hợp lệ, trách nhiệm từng bên, thu ròng, phải thu và phải trả trong một ca đã chốt phân bổ.
- Kiểm chứng được chuỗi hủy dịch vụ đã thu tiền, duyệt hoàn, chi hoàn và nhận tiền bảo hiểm bằng chứng từ tương ứng.
- Viết được điều kiện chấp nhận cho giao dịch gửi lặp, điều chỉnh kết quả và thay đổi sau tất toán mà vẫn giữ dấu vết.

## 1. Hai câu hỏi cần được trả lời riêng

Một cơ sở y tế có thể đã nhận xác nhận hoàn tất chuyên môn của lượt khám, nhưng vẫn đang chờ bảo hiểm chuyển tiền hoặc đang nợ người bệnh một khoản hoàn. Ngược lại, người bệnh có thể đã nộp đủ khoản tạm tính trong khi hoạt động chuyên môn vẫn tiếp diễn. Nếu hệ thống chỉ có một nhãn “Hoàn tất”, các bộ phận sẽ hiểu khác nhau và có thể đóng nhầm công việc, thu trùng hoặc bỏ sót khoản phải hoàn.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế. “Hoàn tất chuyên môn” được xem là **đầu vào do người hoặc hệ thống nguồn được cơ sở ủy quyền xác nhận**. Bài không đặt ra tiêu chí chẩn đoán, điều trị, đánh giá chất lượng chuyên môn hay điều kiện cho người bệnh rời cơ sở. Các số tiền, mã và quy trình bên dưới đều giả lập để học phân tích nghiệp vụ; không phải hướng dẫn áp dụng quyền lợi bảo hiểm, pháp luật, thuế hoặc tài chính cá nhân.

## 2. Xác định đối tượng trước khi nói “đóng lượt”

| Đối tượng | Vai trò trong quy trình | Điều không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện đúng người, liên kết các hoạt động theo quyền truy cập | Gộp hai hồ sơ không đồng nghĩa đã gộp hoặc tất toán mọi khoản thu |
| Lịch hẹn | Dự kiến thời gian, địa điểm và nguồn lực | Lịch đã kết thúc không chứng minh lượt khám đã hoàn tất chuyên môn hoặc đã thanh toán |
| Lượt khám | Ngữ cảnh tương tác thực tế được cơ sở quản lý | Một trạng thái lượt khám không thay cho số dư tài chính theo từng bên |
| Chỉ định/yêu cầu dịch vụ | Ghi nhận dịch vụ được yêu cầu và diễn biến thực hiện, hủy hoặc xử lý ngoại lệ | Đã thu tiền không chứng minh dịch vụ đã được thực hiện |
| Kết quả và các phiên bản | Ghi nhận đầu ra dịch vụ và lịch sử sửa đổi được phê duyệt | Có kết quả không tự chứng minh toàn bộ lượt khám đã hoàn tất; sửa kết quả không tự phát sinh thu thêm |
| Tài khoản viện phí, dòng phí, bảng kê | Tập hợp phạm vi tài chính và trách nhiệm thanh toán | Bảng kê đã phát hành không chứng minh tiền đã về |
| Giao dịch thu, hoàn, phân bổ tiền | Ghi nhận tiền và cách gắn tiền vào nghĩa vụ cụ thể | Có một giao dịch tiền không chứng minh mọi nghĩa vụ của lượt khám đã được xử lý |

Trong mô hình giả lập, một lượt khám liên kết một tài khoản viện phí để dễ theo dõi. Khi triển khai thật, một tài khoản có thể bao gồm nhiều lượt hoặc một lượt có các phạm vi thanh toán khác nhau. BA phải chốt rõ quan hệ này trước khi định nghĩa tất toán. Không lấy tổng tiền của toàn bộ hồ sơ người bệnh để thay cho số dư của một lượt khám.

HL7 FHIR R4 mô tả vòng đời của `Encounter` và liên kết của lượt khám với tài khoản dùng cho thanh toán. Đây là căn cứ tham khảo về việc nhận diện các đối tượng liên quan, không phải quy tắc rằng trạng thái kết thúc lượt khám chứng minh đã trả hết tiền. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

## 3. Định nghĩa hai loại hoàn tất trong đặc tả

### 3.1. Hoàn tất chuyên môn: xác nhận từ nguồn có thẩm quyền

Trong bài, hệ thống quản lý lượt khám chỉ tiếp nhận kết luận xác nhận. Những tiêu chí chuyên môn đứng sau kết luận thuộc trách nhiệm của cơ sở và người có thẩm quyền; không để nhân viên tài chính hoặc công thức tính phí tự quyết định.

Một xác nhận cần có tối thiểu:

| Thông tin | Ý nghĩa vận hành |
|---|---|
| Mã lượt khám và phạm vi xác nhận | Tránh dùng xác nhận của một dịch vụ hoặc lượt khác để đóng toàn bộ lượt |
| Mã, phiên bản xác nhận | Phân biệt xác nhận hiện hành với bản đã thay thế |
| Người xác nhận, vai trò, đơn vị | Kiểm tra đúng thẩm quyền trong phạm vi cơ sở giao |
| Thời điểm hiệu lực và thời điểm tiếp nhận | Phân biệt thời điểm nghiệp vụ với thời điểm dữ liệu đến hệ thống |
| Tham chiếu hồ sơ/bằng chứng nguồn | Cho phép người có quyền truy lại, không phải sao chép toàn bộ thông tin chuyên môn sang màn hình thu ngân |
| Trạng thái xác nhận và lý do thay đổi | Phản ánh việc xác nhận còn hiệu lực, bị thay thế hoặc được thu hồi theo luồng được phép |

Nếu đầu vào chỉ ghi “xong”, thiếu mã lượt hoặc không biết ai xác nhận, hệ thống phải để **chưa đủ bằng chứng xác nhận** và chuyển yêu cầu làm rõ đến đầu mối phù hợp. Không suy đoán từ việc người bệnh rời quầy, không còn chỉ định trên một màn hình hoặc tất cả kết quả đang hiển thị.

Trong đặc tả, nên dùng câu đầy đủ: “Lượt `LK-SIM-007` có xác nhận hoàn tất chuyên môn `XN-CM-007/v1`, còn hiệu lực, do vai trò được phân quyền phát hành”. Câu này kiểm chứng được hơn nhãn “đã xong khám”.

### 3.2. Tất toán tài chính: kết luận có phạm vi, thời điểm và phiên bản

Trong mô hình học tập này, **tất toán toàn bộ tài chính của lượt khám** nghĩa là tại phiên bản đối chiếu hiện hành:

1. Phạm vi dòng phí đã được chốt theo thẩm quyền; các dòng chưa rõ được giải quyết hoặc có cách xử lý được phê duyệt, không bị âm thầm bỏ qua.
2. Tổng phí hợp lệ và trách nhiệm của từng bên đã được xác định trên căn cứ được chấp nhận trong tình huống.
3. Tiền thực nhận, khoản hoàn thực trả và phân bổ vào tài khoản đã được đối chiếu.
4. Không còn khoản phải thu, phải trả hoặc khoản chờ phân bổ thuộc phạm vi đó.
5. Chứng từ, liên kết và ngoại lệ bắt buộc đã được xử lý; kết luận tất toán được ghi cùng người xác nhận và bằng chứng.

Đây là **quy ước nghiệp vụ giả lập**. Cơ sở có thể dùng thuật ngữ hoặc cơ chế khác, nhưng BA vẫn phải nói rõ đâu là đóng phần người bệnh tại quầy và đâu là tất toán toàn bộ các bên. Nếu cơ sở chuyển công nợ sang một phạm vi theo dõi khác, cần quyết định được phê duyệt và tham chiếu nơi tiếp tục quản lý. Không gọi khoản nợ là “đã nhận tiền” chỉ vì đã chuyển sổ theo dõi.

Các nhãn sau phải tách biệt:

- **Đã nộp tạm ứng:** có tiền nhận trước; trách nhiệm cuối cùng có thể chưa chốt.
- **Người bệnh không còn phải nộp thêm tại thời điểm đối chiếu:** chỉ nói về phần người bệnh, chưa loại trừ khoản phải hoàn hoặc khoản bảo hiểm còn nợ.
- **Phần người bệnh đã đối chiếu xong:** nghĩa vụ và khoản thu/hoàn của người bệnh đã khớp trong phạm vi được chốt.
- **Đang chờ thanh toán bảo hiểm:** phần bảo hiểm còn phải thu hoặc còn đang chờ quyết định phân bổ cuối cùng.
- **Toàn bộ tài chính lượt khám đã tất toán:** đáp ứng đủ điều kiện toàn phạm vi, không chỉ phần tại quầy.

FHIR R4 `Account` là đối tượng theo dõi tài chính và các bên chịu trách nhiệm. Tài liệu nêu việc tính số dư, phân bổ trách nhiệm thuộc hệ thống thanh toán; không cung cấp một thuộc tính số dư đơn giản để thay cho toàn bộ sổ chi tiết. Vì vậy, không dùng riêng `Account.status` làm bằng chứng tất toán. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

## 4. Mô hình trạng thái độc lập, không dùng một cờ “completed”

Các mã dưới đây là **mã nội bộ minh họa**, không phải bộ mã chuẩn FHIR:

| Chiều theo dõi | Giá trị minh họa | Cách sử dụng |
|---|---|---|
| Tiến trình lượt khám | `DANG_DIEN_RA`, `DA_KET_THUC_VAN_HANH` | Theo dõi tiến trình lượt theo quy trình cơ sở đã duyệt |
| Xác nhận hoàn tất chuyên môn | `CHUA_XAC_NHAN`, `DA_XAC_NHAN`, `CAN_XAC_MINH_LAI` | Chỉ thay đổi theo nguồn và thẩm quyền xác nhận |
| Đối chiếu tài chính | `DANG_MO`, `DANG_DOI_CHIEU`, `DA_TAT_TOAN` | Kết luận đối chiếu theo phạm vi và phiên bản |
| Các lý do tài chính chưa tất toán | Chờ chốt phí; chờ bảo hiểm; phải hoàn; chưa khớp giao dịch; tranh chấp | Lưu đồng thời nhiều lý do, kèm số tiền, chủ xử lý và bằng chứng |

Không ép “chờ bảo hiểm” và “phải hoàn” vào một danh sách chọn chỉ được một giá trị. Một lượt có thể đang nợ người bệnh tiền hoàn và đồng thời đang chờ bảo hiểm trả phần còn lại.

### Các tổ hợp cần hiển thị đúng

| Tình trạng quan sát | Kết luận được phép | Kết luận không được tự suy ra |
|---|---|---|
| Đã thu đủ khoản tạm tính, chưa có xác nhận chuyên môn | Đã nhận tiền tạm ứng theo chứng từ; chuyên môn chưa được xác nhận | Đã hoàn tất chuyên môn hoặc đã tất toán cuối cùng |
| Đã có xác nhận chuyên môn, còn phải thu bảo hiểm | Hoàn tất chuyên môn; tài chính chưa tất toán | Người bệnh còn nợ đúng bằng khoản bảo hiểm chưa trả |
| Đã có xác nhận chuyên môn, còn tiền phải hoàn | Hoàn tất chuyên môn; phải hoàn theo luồng đã duyệt | Hủy dịch vụ đồng nghĩa hoàn tiền đã thành công |
| Mọi số dư bằng không, vẫn có giao dịch chưa khớp | Cần tiếp tục đối chiếu | Được tất toán vì tổng số học bằng không |
| Đủ điều kiện tất toán, chưa có đầu vào chuyên môn hợp lệ | Ghi nhận đúng kết luận tài chính trong phạm vi đã được chốt; chuyên môn vẫn chưa được xác nhận | Dùng xác nhận tài chính để tạo xác nhận chuyên môn |

Hai chiều có thể có điểm kiểm soát phối hợp. Ví dụ, cơ sở quy định chỉ chốt phí cuối cùng khi nhận tín hiệu ngừng phát sinh dòng phí từ đầu mối được giao. Điểm kiểm soát này là một điều kiện chốt phạm vi tài chính, không trao cho tài chính quyền xác nhận chuyên môn.

```mermaid
flowchart TD
    E[Luot kham duoc quan ly] --> C[Nguon co tham quyen gui xac nhan chuyen mon]
    C --> V{Dung luot, dung pham vi, con hieu luc?}
    V -->|Co| K[Ghi nhan da xac nhan chuyen mon]
    V -->|Chua du bang chung| W[Cho xac minh tai dau moi phu trach]
    E --> F[Chot dong phi va phan bo trach nhiem]
    F --> R[Doi chieu thu, hoan va tien bao hiem]
    R --> Q{Het phai thu, phai tra va ngoai le?}
    Q -->|Chua| O[Giu tai chinh mo va giao nguoi xu ly]
    Q -->|Roi, du chung tu va tham quyen| S[Ghi nhan tat toan phien ban hien hanh]
    K --> D[Hien thi rieng tung chieu tren luot kham]
    W --> D
    O --> D
    S --> D
```

Sơ đồ không thể hiện điều kiện điều trị hay quyết định cho người bệnh rời cơ sở. Hai nhánh chỉ mô tả cách hệ thống ghi nhận và đối chiếu thông tin nghiệp vụ.

## 5. Phân biệt phí, trách nhiệm, tiền và số dư

### 5.1. Những đại lượng không được thay thế nhau

- **Phí hợp lệ:** tổng dòng phí hiện hành sau điều chỉnh đã duyệt. Không cộng cả dòng gốc bị đảo và dòng thay thế như hai khoản phí còn hiệu lực.
- **Phần từng bên chịu:** phân bổ phí cho người bệnh, bảo hiểm hoặc bên khác. Phần dự kiến cần có nhãn “tạm tính”; không trình bày thành quyết định cuối cùng.
- **Đã thu gộp:** tiền thực nhận được xác nhận, chưa trừ tiền hoàn. Phiếu dự kiến thu hoặc giao dịch khởi tạo chưa thành công không thuộc số này.
- **Đã hoàn:** tiền thực trả lại được xác nhận. Đề nghị hoàn và duyệt hoàn chưa phải tiền đã hoàn.
- **Thu ròng:** đã thu gộp trừ đã hoàn, chỉ xét các giao dịch được phân bổ hợp lệ vào phạm vi đang đối chiếu.
- **Phải thu:** phần trách nhiệm còn chưa được bù bằng thu ròng đã phân bổ của chính bên đó.
- **Phải trả:** phần tiền giữ vượt trách nhiệm đã chốt, cần xử lý theo luồng hoàn hoặc xử lý khác được phê duyệt. Trong ca này, đó là khoản phải hoàn người bệnh.

Với mỗi bên thanh toán `p`, ca học tập dùng:

```text
Thu_rong_p = Da_thu_gop_p - Da_hoan_p
Chenh_lech_p = Trach_nhiem_da_chot_p - Thu_rong_p
Phai_thu_p = max(Chenh_lech_p, 0)
Phai_tra_p = max(-Chenh_lech_p, 0)

Tong_phi_hop_le = Tong_trach_nhiem_da_chot_cua_cac_ben
Tong_phi_hop_le = Tong_thu_rong + Tong_phai_thu - Tong_phai_tra
```

Các công thức này áp dụng cho **ca đơn giản đã chốt phân bổ**, không có tiền tệ khác nhau, thuế, giảm trừ chưa duyệt, khoản xóa nợ hay chuyển nghĩa vụ. Nếu có tiền chưa xác định lượt hoặc bên trả, phải để ở nhóm chờ phân bổ, chưa tính thành tiền đã thanh toán của lượt. Với tình huống khác, BA cần đặc tả thêm thay vì ép số vào công thức.

Số dư ròng tổng cộng bằng không vẫn có thể che giấu một bên thừa và một bên thiếu. Ví dụ độc lập: người bệnh thừa 200.000 đồng, bảo hiểm thiếu 200.000 đồng thì không được tự bù hai số để tất toán. Phải thu và phải trả theo từng bên vẫn tồn tại, trừ khi có nghiệp vụ xử lý được phê duyệt và lưu chứng từ phù hợp.

### 5.2. Bảo hiểm chấp thuận khác với tiền bảo hiểm đã nhận

Cần theo dõi riêng:

1. Số đề nghị bên bảo hiểm thanh toán.
2. Số được bên bảo hiểm xác nhận/chấp thuận trong phản hồi.
3. Số tiền thực nhận đã xác minh.
4. Số tiền đã phân bổ cho đúng lượt, đúng yêu cầu và đúng phiên bản.
5. Khoản còn phải thu hoặc khoản đang có bất đồng cần xử lý.

Một khoản tiền chuyển theo lô có thể dành cho nhiều lượt khám. Không đưa toàn bộ số tiền lô vào một lượt chỉ vì trùng bên bảo hiểm. Nếu nhận tiền trước khi nhận đủ chi tiết phân bổ, lưu khoản tiền thực nhận ở nhóm chờ phân bổ và tiếp tục xử lý ngoại lệ.

FHIR R4 phân biệt phản hồi xử lý yêu cầu `ClaimResponse` với thông tin đối chiếu thanh toán `PaymentReconciliation`: phản hồi chấp thuận không chứng minh tiền đã được thanh toán; đối chiếu thanh toán giúp gắn các khoản tiền với từng yêu cầu/chứng từ. Đây là cơ sở tham khảo cho việc tách các mốc trên. [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

Nếu bảo hiểm từ chối một phần, hệ thống không tự chuyển khoản đó sang người bệnh. Cần xác định căn cứ, người được quyết định, khả năng bổ sung hồ sơ hoặc điều chỉnh và phiên bản phân bổ mới. Khi trách nhiệm chưa rõ, hiển thị chưa chốt và giữ ngoại lệ mở.

## 6. Sản phẩm mẫu: đã hoàn tất chuyên môn nhưng tài chính còn hai việc

### 6.1. Dữ liệu và giả định

Toàn bộ mã và số tiền sau là dữ liệu giả lập, đơn vị đồng Việt Nam (VND), không thể hiện mức giá hoặc quyền lợi thực tế.

- Hồ sơ người bệnh: `NB-SIM-007`.
- Lịch hẹn: `LH-SIM-007`; lượt khám: `LK-SIM-007`.
- Tài khoản viện phí: `TK-SIM-007`; yêu cầu bảo hiểm: `YC-BH-007`.
- Chỉ định dịch vụ: `CD-A`, `CD-B`, `CD-C`. Chỉ mô tả trạng thái vận hành, không mô tả mục đích chẩn đoán hoặc cách thực hiện dịch vụ.
- Bảng kê đầu tiên dự kiến 2.300.000 đồng. Người bệnh đã nộp tạm ứng 900.000 đồng, có phiếu thu `PT-NB-007` xác nhận tiền thực nhận.
- Trong mô phỏng, `CD-C` không được thực hiện và có phê duyệt hủy hợp lệ. Điều chỉnh phí `DC-007` giảm 300.000 đồng thuộc phần người bệnh.
- Phân bổ cuối cùng của các dòng còn hiệu lực đã được đầu mối có thẩm quyền chốt theo dữ kiện ca. Không suy ra phân bổ này từ một tỷ lệ bảo hiểm ngoài ca.
- Không có khoản giảm trừ, lãi, phí chuyển tiền, bên chi trả thứ ba hoặc chênh lệch tỷ giá.

| Dòng phí | Giá trị trước hủy | Trạng thái sau xử lý | Phí còn hiệu lực | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---|---:|---:|---:|
| `DP-A`, gắn `CD-A` | 500.000 | Giữ nguyên | 500.000 | 200.000 | 300.000 |
| `DP-B`, gắn `CD-B` | 1.500.000 | Giữ nguyên | 1.500.000 | 400.000 | 1.100.000 |
| `DP-C`, gắn `CD-C` | 300.000 | Đảo phí theo `DC-007` | 0 | 0 | 0 |
| **Tổng sau điều chỉnh** | **2.300.000** | | **2.000.000** | **600.000** | **1.400.000** |

Dòng phí ban đầu và điều chỉnh được giữ trong lịch sử. Việc thể hiện phí hiện hành bằng 0 ở dòng hủy không có nghĩa xóa phiếu thu 900.000 đồng.

### 6.2. Chuỗi sự kiện và bằng chứng

| Mốc | Sự kiện | Bằng chứng và kết luận |
|---|---|---|
| T0 | Tiếp nhận lượt, nhận tạm ứng 900.000 | `PT-NB-007`; chưa kết luận hoàn tất chuyên môn, chưa tất toán |
| T1 | Phê duyệt hủy `CD-C`, ghi điều chỉnh 300.000; chốt phân bổ hiện hành | Quyết định hủy, `DC-007`, bảng kê `BK-007/v2`; phát sinh khoản cần hoàn 300.000 |
| T2 | Nhận xác nhận hoàn tất chuyên môn | `XN-CM-007/v1`, đúng lượt và phạm vi, còn hiệu lực; chỉ cập nhật chiều chuyên môn |
| T3 | Xác nhận bảo hiểm đã chuyển 400.000 và phân bổ đúng yêu cầu | Giao dịch `GD-BH-01`, chi tiết đối chiếu `DK-BH-01`; vẫn còn bảo hiểm phải trả cho cơ sở 1.000.000 |
| T4 | Đề nghị hoàn 300.000 được duyệt nhưng chưa chi | `DNH-007`; vẫn là phải trả người bệnh, không ghi “đã hoàn” |
| T5 | Hoàn thực tế 300.000 và đối chiếu thành công | `PH-007` cùng xác nhận giao dịch; phần người bệnh đã khớp |
| T6 | Nhận và phân bổ tiếp 1.000.000 từ bảo hiểm | `GD-BH-02`, `DK-BH-02`; không còn phải thu/phải trả; thực hiện kiểm tra chứng từ để xác nhận tất toán |

Cơ sở xác định tiêu chí và người phát hành `XN-CM-007/v1`; người thiết kế hệ thống không tái đánh giá nội dung chuyên môn từ các dòng phí. Việc chốt phân bổ trong ca là dữ kiện đã cho, không phải hệ quả tự động của xác nhận chuyên môn.

### 6.3. Đối chiếu tại ba thời điểm

| Chỉ tiêu | Sau T4, chưa chi hoàn | Sau T5, đã hoàn | Sau T6, bảo hiểm trả đủ |
|---|---:|---:|---:|
| Tổng phí hợp lệ | 2.000.000 | 2.000.000 | 2.000.000 |
| Người bệnh chịu | 600.000 | 600.000 | 600.000 |
| Bảo hiểm chịu | 1.400.000 | 1.400.000 | 1.400.000 |
| Đã thu gộp từ người bệnh | 900.000 | 900.000 | 900.000 |
| Đã hoàn thực trả người bệnh | 0 | 300.000 | 300.000 |
| Thu ròng người bệnh | 900.000 | 600.000 | 600.000 |
| Đã thu, phân bổ từ bảo hiểm | 400.000 | 400.000 | 1.400.000 |
| Phải thu bảo hiểm | 1.000.000 | 1.000.000 | 0 |
| Phải trả người bệnh | 300.000 | 0 | 0 |
| Tổng thu ròng của lượt | 1.300.000 | 1.000.000 | 2.000.000 |
| Tài chính toàn lượt | Chưa tất toán: chờ bảo hiểm và hoàn tiền | Chưa tất toán: chờ bảo hiểm | Đủ điều kiện số dư; chỉ ghi tất toán sau kiểm tra đầy đủ |

Kiểm tra sau T4:

```text
Người bệnh: 600.000 - (900.000 - 0) = -300.000 → phải trả 300.000
Bảo hiểm: 1.400.000 - 400.000 = 1.000.000 → phải thu 1.000.000
Toàn lượt: 2.000.000 = 1.300.000 + 1.000.000 - 300.000
```

Sau T5, khoản hoàn làm tổng thu ròng giảm còn 1.000.000; phí hợp lệ vẫn là 2.000.000. Không giảm phí thêm lần nữa khi chi hoàn vì việc giảm phí đã ghi ở `DC-007`.

Sau T6, đã thu gộp toàn lượt là 2.300.000, đã hoàn 300.000, thu ròng 2.000.000. Nếu kiểm tra chỉ nhìn số đã thu gộp, hệ thống sẽ nhận định sai là đang thừa 300.000. Nếu kiểm tra chỉ nhìn người bệnh không còn phải nộp thêm, hệ thống sẽ bỏ qua khoản phải thu bảo hiểm tại T4 và T5.

### 6.4. Kết luận nghiệp vụ và cách hiển thị

Tại T4, màn hình của người có quyền cần thể hiện riêng:

```text
Lượt khám: LK-SIM-007
Hoàn tất chuyên môn: Đã xác nhận, tham chiếu XN-CM-007/v1
Tài chính toàn lượt: Chưa tất toán
Người bệnh còn phải nộp: 0 VND
Cơ sở còn phải hoàn người bệnh: 300.000 VND, đã duyệt, chưa chi
Còn phải thu bảo hiểm: 1.000.000 VND
Ngoại lệ còn mở: Chi hoàn; thu và đối chiếu phần bảo hiểm còn lại
```

Tại T5, có thể ghi “Phần người bệnh đã đối chiếu xong”, nhưng không ghi “Toàn bộ lượt khám đã thanh toán đủ”. Mỗi trạng thái nên có thời điểm đối chiếu và phiên bản để người xem biết kết luận đang dựa trên bộ dữ liệu nào.

### 6.5. Bộ đầu ra nghiệm thu ở cuối luồng

Để hoàn tất kịch bản, tại T6 giả định đầu mối đối chiếu đã kiểm tra đủ chứng từ, xác nhận không có tiền chờ phân bổ hoặc ngoại lệ còn mở; người xác nhận thuộc vai trò được ủy quyền trong ca. Sản phẩm BA bàn giao gồm bản ghi tổng hợp dưới đây và các điều kiện chấp nhận tương ứng. Đây là mô hình dữ liệu nội bộ, không phải tài nguyên hay bộ mã FHIR.

| Trường của bản ghi đối chiếu | Giá trị hoàn chỉnh tại T6 |
|---|---|
| Mã đối chiếu, phạm vi | `DS-007/v1`; lượt `LK-SIM-007`, tài khoản `TK-SIM-007` |
| Mốc dữ liệu | Đã tiếp nhận và xác minh các sự kiện T0–T6; không gồm giao dịch ngoài phạm vi |
| Chiều chuyên môn | `DA_XAC_NHAN`; nguồn `XN-CM-007/v1`, còn hiệu lực, đúng lượt và thẩm quyền |
| Căn cứ phí hiện hành | `BK-007/v2`, `DC-007`; phí 2.000.000 = người bệnh 600.000 + bảo hiểm 1.400.000 |
| Người bệnh | Thu gộp 900.000 theo `PT-NB-007`; hoàn thực trả 300.000 theo `PH-007` và xác nhận giao dịch; thu ròng 600.000 |
| Bảo hiểm | Nhận và phân bổ 400.000 + 1.000.000 theo `GD-BH-01/02`, `DK-BH-01/02`; tổng 1.400.000 |
| Kiểm tra số dư | Phải thu từng bên = 0; phải trả từng bên = 0; tiền chờ phân bổ = 0; thu ròng toàn lượt = 2.000.000 |
| Kiểm tra kiểm soát | Chứng từ đủ, liên kết đúng, không còn ngoại lệ, không có giao dịch bị tính hai lần |
| Chiều tài chính | `DA_TAT_TOAN`; hiệu lực tại mốc đối chiếu T6, phiên bản `DS-007/v1` |
| Người xác nhận và lịch sử | Người thực hiện giả lập `NV-DC-007`, vai trò đối chiếu được ủy quyền `DOI_CHIEU-007`; bản ghi nhật ký `AUD-007` tại mốc thứ tự T6, liên kết các bằng chứng liệt kê trong bảng này |

Đặc tả không tự tạo thời điểm đồng hồ từ nhãn T6. T0–T6 chỉ là thứ tự sự kiện giả lập; bản triển khai phải lưu thời điểm nghiệp vụ, tiếp nhận và xác nhận thực tế của từng bản ghi.

| Điều kiện chấp nhận | Given: dữ kiện ban đầu | When: sự kiện xử lý | Then: đầu ra bắt buộc |
|---|---|---|---|
| `AC-007-A` | Sau T4, còn phải hoàn 300.000 và phải thu bảo hiểm 1.000.000 | Thu ngân xem phần được cấp quyền | Hiển thị riêng hai khoản và chủ xử lý; chuyên môn đã xác nhận, tài chính chưa tất toán |
| `AC-007-B` | Đã giảm phí một lần qua `DC-007`; hoàn mới chỉ được duyệt | Xác minh giao dịch `PH-007` thành công tại T5 | Tăng đã hoàn đúng 300.000; thu ròng người bệnh còn 600.000; phí hợp lệ vẫn 2.000.000 |
| `AC-007-C` | T6 đủ số dư, chứng từ, liên kết, quyền hạn và không còn ngoại lệ | Đầu mối đối chiếu xác nhận | Tạo `DS-007/v1` với bằng chứng như bảng trên; không phát hành lại xác nhận chuyên môn |
| `AC-007-D` | Đã có `DS-007/v1` | Nhận lại cùng giao dịch `GD-BH-02` từ cùng nguồn | Không cộng thêm tiền, không tạo phiên bản phí mới; lưu dấu vết nhận lặp và giữ tham chiếu đối chiếu |

### 6.6. Lý do thiết kế và nhánh ngoại lệ

1. **Hai chiều có nguồn và người xác nhận riêng:** cho phép bàn giao tài chính còn tồn mà không phủ nhận xác nhận chuyên môn đã hợp lệ; tiền thu đủ cũng không thay được xác nhận chuyên môn.
2. **Phí, phân bổ và dòng tiền có bằng chứng riêng:** `DC-007` thay nghĩa vụ, còn `PH-007` chứng minh hoàn thực trả. Tách hai bước ngăn giảm phí hoặc hoàn hai lần.
3. **Đối chiếu theo từng bên, rồi mới toàn lượt:** số 600.000 và 1.400.000 phải khớp trách nhiệm riêng. Tổng ròng đúng không cho phép tự bù tiền của người bệnh sang nghĩa vụ bảo hiểm.
4. **Kết luận gắn phiên bản:** giữ `BK-007/v2`, `XN-CM-007/v1`, `DS-007/v1` để giải thích chính xác kết luận tại từng mốc; thay đổi sau đó phải có lịch sử mới, không ghi đè quá khứ.

**Ngoại lệ tại T5:** nếu lệnh hoàn đã khởi tạo nhưng giao dịch báo thất bại, `PH-007` chưa đủ bằng chứng “đã hoàn thành công”. Giữ đã hoàn = 0, phải trả người bệnh = 300.000, tài chính chưa tất toán; giao bộ phận chi hoàn kiểm tra trạng thái giao dịch trước khi thử lại. Nếu kết quả chưa rõ thì giữ “chờ xác minh”, không tạo lệnh chi mới có thể gây trả hai lần. Chỉ khi có giao dịch hoàn thành công đã đối chiếu mới chuyển sang cột sau T5 trong bảng 6.3. Chiều chuyên môn giữ nguyên trừ khi có tín hiệu hợp lệ từ nguồn chuyên môn.

## 7. Chứng từ nào chứng minh việc gì?

Không phải mọi nơi đều sử dụng cùng tên chứng từ. Đặc tả cần mô tả tác dụng, trạng thái hiệu lực và liên kết thay vì chỉ ghi “có giấy tờ”. Danh sách dưới đây là mô hình kiểm soát của ca, không quy định mẫu biểu pháp lý.

| Bằng chứng | Chứng minh | Không tự chứng minh |
|---|---|---|
| Xác nhận hoàn tất chuyên môn | Đã có kết luận từ nguồn đủ thẩm quyền trong phạm vi xác nhận | Đã thu đủ viện phí |
| Bảng kê viện phí hiện hành | Các dòng phí và phân bổ đang được áp dụng | Tiền đã thực nhận |
| Phiếu thu và xác nhận giao dịch | Khoản tiền đã được nhận theo trạng thái xác minh | Tất cả các bên đã trả đủ |
| Phê duyệt hủy và điều chỉnh phí | Căn cứ đổi nghĩa vụ tài chính | Tiền đã được hoàn |
| Đề nghị/duyệt hoàn | Khoản hoàn đã được yêu cầu hoặc cho phép | Hoàn tiền thực tế thành công |
| Phiếu chi hoàn và xác nhận giao dịch | Tiền hoàn thực tế đã trả, sau đối chiếu | Kết quả chuyên môn bị hủy hoặc người bệnh chưa dùng mọi dịch vụ |
| Phản hồi bảo hiểm | Kết quả xử lý yêu cầu theo phiên bản phản hồi | Tiền đã về cơ sở |
| Giao dịch tiền và chi tiết phân bổ bảo hiểm | Tiền nhận và phần gắn với yêu cầu cụ thể | Mọi yêu cầu khác trong cùng lô cũng đã khớp |
| Biên bản/bản ghi tất toán | Ai xác nhận, tại thời điểm nào, với bộ số liệu nào | Mọi thay đổi tương lai đều bị cấm hoặc được phép sửa ngầm |

`Invoice` trong FHIR R4 biểu diễn chứng từ tính phí cho các hàng hóa/dịch vụ với số lượng và giá. Việc phát hành chứng từ tính phí cần được phân biệt với xác minh tiền và đối chiếu toàn bộ tài khoản. Không đồng nhất tài nguyên này với một mẫu hóa đơn pháp lý của một quốc gia. [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html).

## 8. Phân quyền và bàn giao giữa các bộ phận

| Vai trò trong mô phỏng | Được làm | Giới hạn cần kiểm soát |
|---|---|---|
| Người/đầu mối được ủy quyền xác nhận chuyên môn | Phát hành, thay thế hoặc đề nghị xử lý lại xác nhận trong phạm vi được giao | Không làm thay thao tác tất toán hoặc sửa giao dịch tiền |
| Tiếp nhận/điều phối | Kiểm tra định danh, liên kết lịch và lượt, theo dõi công việc còn mở | Không tự xác nhận chuyên môn vì lịch đã hết giờ |
| Thu ngân | Ghi nhận thu/chi hoàn trong quyền hạn, xem số tiền và tham chiếu cần thiết | Không tự thay phần bảo hiểm chịu hoặc xem toàn bộ nội dung kết quả khi không cần |
| Đầu mối bảo hiểm | Theo dõi yêu cầu, phản hồi, khoản tiền và chi tiết phân bổ được giao | Không biến phản hồi chấp thuận thành tiền thực nhận |
| Đầu mối đối chiếu tài chính | Kiểm tra số dư, chứng từ, xác nhận hoặc mở lại đối chiếu theo quy trình | Không chỉnh sửa kết luận chuyên môn để khớp thời gian kế toán |
| Người phê duyệt điều chỉnh/hoàn | Duyệt căn cứ và số tiền trong hạn mức, phạm vi được giao | Không bỏ qua kiểm tra người nhận hoặc bằng chứng hoàn thành giao dịch |
| Kiểm tra nội bộ được cấp quyền | Đọc chuỗi sự kiện và bằng chứng đúng phạm vi | Không sửa ngược lịch sử đã đối chiếu |

Quyền đọc cũng phải tách theo nhu cầu. Thu ngân có thể cần trạng thái xác nhận và số tiền, nhưng không mặc nhiên cần nội dung đầy đủ của kết quả. Khi chia sẻ chứng từ, chỉ đưa đúng thông tin cần cho đối tượng nhận và mục đích đã được phép.

Mỗi việc chưa xong cần có chủ xử lý. Ví dụ tại T4, công việc hoàn tiền giao cho bộ phận chi hoàn; khoản bảo hiểm 1.000.000 giao cho đầu mối công nợ bảo hiểm. Không để một nhãn “chưa đóng” chung chung làm cả hai bên chờ nhau.

## 9. Những nhánh thay đổi sau khi đã xác nhận

### 9.1. Điều chỉnh kết quả có lưu vết

Giả sử sau T6, kết quả `KQ-B/v1` được người có thẩm quyền thay bằng `KQ-B/v2`:

- Giữ tham chiếu phiên bản cũ, bản mới, người thực hiện, lý do, thời điểm và các nơi đã được cấp bản cũ.
- Chuyển việc đánh giá tác động chuyên môn đến đầu mối có thẩm quyền. Hệ thống không tự kết luận lượt phải mở lại hoặc tiếp tục hoạt động chuyên môn.
- Kiểm tra riêng tác động tài chính. Nếu chỉ thay nội dung kết quả và không có quyết định đổi phí hoặc trách nhiệm, không tự mở lại công nợ hay thu thêm.
- Nếu có quyết định điều chỉnh tài chính hợp lệ, tạo dòng điều chỉnh và phiên bản đối chiếu mới. Bản tất toán cũ vẫn là kết luận tại thời điểm cũ; không sửa nó thành như chưa từng tồn tại.

Có thể cần đưa chiều xác nhận chuyên môn về “cần xác minh lại” theo tín hiệu của nguồn có thẩm quyền. Trạng thái tài chính chỉ thay đổi khi có căn cứ tài chính tương ứng hoặc một kiểm soát bắt buộc thực sự chưa được đáp ứng.

### 9.2. Phát hiện hồ sơ trùng

Nếu `NB-SIM-007` được xem xét là trùng một hồ sơ khác, việc gộp cần đúng người xét duyệt, phạm vi, khả năng truy nguyên và nhật ký. Không gộp chỉ theo trùng tên. Khi gộp được chấp thuận:

- Bảo toàn mã lượt, dòng phí, giao dịch và tham chiếu cũ để không thu/hoàn hai lần.
- Không cộng lại tiền của cùng một giao dịch vì nó xuất hiện dưới hai đường dẫn hồ sơ.
- Không tự đổi bên chịu tiền hoặc chuyển khoản hoàn sang người khác.
- Nếu chưa làm rõ chủ thể hoặc quyền nhận hoàn, giữ ngoại lệ chờ xử lý đúng thẩm quyền thay vì tự hoàn sang thông tin không chắc chắn.

### 9.3. Hai lịch hẹn có vẻ trùng

Hai lịch hẹn cho cùng người vào cùng thời điểm là tín hiệu cần xác minh, không đủ chứng minh có hai lượt thực tế hoặc hai khoản phí. Khi hủy lịch trùng, cần kiểm tra liên kết với lượt, chỉ định và giao dịch trước khi điều chỉnh. Không tự xóa lượt đã có hoạt động chỉ để làm lịch “sạch”.

### 9.4. Dữ liệu đến muộn hoặc bị gửi lại

- Xác nhận chuyên môn gửi lại cùng mã và phiên bản không tạo thêm một lần hoàn tất.
- Thông báo ngân hàng gửi lặp không được nhân đôi số tiền nhận.
- Phê duyệt hoàn chỉ tạo một nghĩa vụ hoàn tương ứng; thao tác lại không tạo thêm tiền phải trả.
- Tiền đến sau thời điểm đối chiếu phải được ghi nhận theo thời điểm nghiệp vụ, thời điểm tiếp nhận và phạm vi đúng. Nếu phát sinh thừa hoặc phân bổ nhầm, mở ngoại lệ, không sửa lùi bản ghi tất toán để che chênh lệch.

Quy tắc nhận diện trùng cần dùng mã giao dịch, nguồn và phạm vi, không chỉ số tiền và ngày vì nhiều giao dịch hợp lệ có thể cùng giá trị.

## 10. Điều kiện chấp nhận nghiệp vụ cho giải pháp

Các kiểm chứng dưới đây dùng chính dữ liệu ca, không đòi người kiểm thử đưa ra phán đoán chuyên môn:

1. **Nhận xác nhận hợp lệ tại T2:** chiều chuyên môn chuyển sang “đã xác nhận”, lưu đúng `XN-CM-007/v1`; trạng thái tài chính không tự đổi thành tất toán.
2. **Cùng lúc chờ thu và chờ hoàn tại T4:** hiển thị phải thu bảo hiểm 1.000.000 và phải trả người bệnh 300.000; không gộp thành khoản người bệnh phải nộp 700.000.
3. **Hoàn được duyệt nhưng chưa chi:** `DNH-007` không làm trường “đã hoàn” tăng; số phải trả vẫn là 300.000.
4. **Chi hoàn được xác nhận tại T5:** ghi đã hoàn 300.000, thu ròng người bệnh 600.000; không ghi giảm phí thêm lần hai.
5. **Phản hồi bảo hiểm chấp thuận nhưng chưa có tiền:** cập nhật thông tin phản hồi; không tăng số tiền thực nhận và không xóa phải thu chỉ vì có chấp thuận.
6. **Nhận đủ tiền tại T6:** chỉ cho ghi tất toán khi số dư từng bên, tiền chờ phân bổ và ngoại lệ đều đã được xử lý, chứng từ đủ và người xác nhận đúng quyền.
7. **Xác nhận chuyên môn thiếu thẩm quyền hoặc sai lượt:** không đổi thành hoàn tất; ghi rõ lý do và giao người xác minh, không dùng tiền đã thu làm bằng chứng thay thế.
8. **Điều chỉnh kết quả không đổi phí:** bảo toàn lịch sử phiên bản; không tự tạo khoản thu mới hoặc thay bản tất toán tài chính.
9. **Gửi lặp giao dịch thu/hoàn:** không nhân đôi số đã thu hoặc đã hoàn, giữ dấu vết lần nhận lại để đối chiếu.

## Lỗi thường gặp và cách sửa

| Cách mô tả dễ gây lỗi | Hậu quả | Cách làm rõ |
|---|---|---|
| “Đã khám xong thì đóng lượt” | Không biết đóng nhánh nào, ai được phép | Nêu rõ tiến trình lượt, xác nhận chuyên môn và đối chiếu tài chính |
| “Bảo hiểm đã duyệt nên coi là đã trả” | Mất khoản phải thu còn tồn | Tách đề nghị, phản hồi, tiền nhận và phân bổ |
| “Người bệnh không nợ là tất toán” | Bỏ sót hoàn tiền và công nợ bảo hiểm | Hiển thị số dư từng bên cùng khoản phải thu/phải trả |
| “Hủy dịch vụ là xóa dòng thu” | Mất dấu tiền thực nhận và khoản hoàn | Giữ dòng thu, ghi hủy/điều chỉnh phí, xử lý hoàn riêng |
| “Tổng số dư bằng không là đủ” | Bù nhầm giữa các bên hoặc các lượt | Kiểm tra từng bên, từng phạm vi và tiền chưa phân bổ |
| “Sửa kết quả thì tự mở lại viện phí” | Phát sinh khoản thu không có căn cứ | Đánh giá tác động chuyên môn và tài chính qua hai luồng có thẩm quyền |
| “Đã tất toán thì không được thay đổi gì” | Nhân viên sửa ngầm để xử lý sai sót | Cho phép luồng điều chỉnh có phê duyệt và phiên bản đối chiếu mới |

Khi nghiệm thu, câu hỏi quyết định là: **“Kết luận này đúng với nhánh nghiệp vụ nào, tại phiên bản nào, ai xác nhận và còn nghĩa vụ nào chưa giải quyết?”** Trả lời được cả bốn ý sẽ tránh việc một nhãn hoàn tất che khuất công việc và số tiền còn tồn.

## Bài thực hành

Các ca dưới đây **độc lập với nhau và với `LK-SIM-007`**, dùng VND và dữ liệu giả lập. Không cộng dồn các ca, không suy ra mức giá hoặc quyền lợi thực tế. Khi đề ghi phân bổ đã chốt, xem đó là đầu vào từ vai trò có thẩm quyền.

### Bài 1. Ghi nhận đúng hai chiều

**Đầu vào:** lượt `BT-01` có xác nhận `XN-01/v1` còn hiệu lực, đúng lượt và thẩm quyền. Phí hợp lệ và phân bổ đã chốt: 1.200.000, người bệnh chịu 300.000, bảo hiểm chịu 900.000. Đã thu và phân bổ 300.000 từ người bệnh, 0 từ bảo hiểm; không có khoản hoàn hoặc tiền chờ phân bổ. Phản hồi bảo hiểm đã chấp thuận 900.000 nhưng chưa chuyển tiền.

**Đầu ra:** viết 2 dòng trạng thái chuyên môn/tài chính; tính số phải thu, phải trả từng bên; nêu bằng chứng còn thiếu để kết luận tài chính đã tất toán.

### Bài 2. Hủy dịch vụ đã thu tiền nhưng hoàn chưa thành công

**Đầu vào:** lượt `BT-02` chỉ có người bệnh trả tiền; phí và tiền thu ban đầu đều 800.000. Có phê duyệt hủy và điều chỉnh giảm phí 150.000 đã ghi sổ. Đề nghị hoàn 150.000 được duyệt; lệnh hoàn đang chờ xác minh trạng thái ngân hàng, chưa có bằng chứng chi thành công. Chưa có xác nhận hoàn tất chuyên môn.

**Đầu ra:** lập bảng phí hiện hành, thu gộp, đã hoàn, thu ròng, phải thu/phải trả; nêu trạng thái hai chiều và hai bước kiểm soát trước khi được ghi “đã hoàn”.

### Bài 3. Lô bảo hiểm đến trước chi tiết phân bổ

**Đầu vào:** lượt `BT-03` đã chốt phí 1.000.000, người bệnh chịu và đã nộp đủ 200.000, bảo hiểm chịu 800.000. Cơ sở nhận một lô tiền bảo hiểm 1.800.000 có mã ngân hàng `LOT-03`; khi mới nhận chưa có chi tiết phân bổ. Sau đó nhận bảng chi tiết hợp lệ: 800.000 cho `BT-03`, 1.000.000 cho lượt khác. Ngân hàng tiếp tục gửi lại đúng `LOT-03` từ cùng nguồn; không có giao dịch tiền mới. Xác nhận chuyên môn của `BT-03` hợp lệ; chứng từ khác đều đủ, không có hoàn hoặc ngoại lệ khác.

**Đầu ra:** mô tả phải thu của `BT-03` trước và sau khi phân bổ; cách xử lý 1.000.000 ngoài phạm vi; viết một điều kiện Given–When–Then chống cộng tiền hai lần và điều kiện để xác nhận tất toán.

### Bài 4. Điều chỉnh kết quả sau tất toán trong hồ sơ đang nghi trùng

**Đầu vào:** lượt `BT-04` đã tất toán theo `DS-04/v1`: phí 700.000, người bệnh chịu và đã thu ròng 250.000, bảo hiểm chịu và đã thu 450.000. Nguồn được ủy quyền gửi kết quả sửa đổi `KQ-04/v2` thay `v1` và tín hiệu cần xác minh lại xác nhận chuyên môn. Không có quyết định đổi phí/phân bổ. Hồ sơ đang được đề nghị gộp với một hồ sơ khác vì nghi trùng; chưa được phê duyệt. Một nhân viên đề nghị gộp ngay, xóa bản cũ và thu thêm 100.000 vì “đã sửa kết quả”.

**Đầu ra:** viết quyết định xử lý đề nghị đó; lập tối thiểu 4 bản ghi/tham chiếu cần giữ và chủ xử lý của hai chiều; viết 2 điều kiện chấp nhận bảo vệ lịch sử và số tiền. Không tự đặt tiêu chí chuyên môn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chuyên môn: “Đã xác nhận, `XN-01/v1`”. Tài chính: “Chưa tất toán, chờ bảo hiểm 900.000”. Người bệnh thu ròng 300.000, phải thu/phải trả đều 0; bảo hiểm thu ròng 0, phải thu 900.000, phải trả 0. Cần bằng chứng tiền bảo hiểm thực nhận và phân bổ đúng lượt, sau đó kiểm tra đầy đủ chứng từ và quyền xác nhận. Phản hồi chấp thuận không chứng minh đã có tiền nên chưa đủ để tất toán.

**Bài 2.** Phí hiện hành = 800.000 − 150.000 = 650.000; thu gộp 800.000; đã hoàn 0; thu ròng 800.000; phải thu 0; phải trả 150.000. Chuyên môn “chưa xác nhận”; tài chính “chưa tất toán, chờ xác minh hoàn”. Hai kiểm soát: (1) đối chiếu nguồn ngân hàng và mã lệnh để biết lệnh hiện tại thành công, thất bại hay chưa rõ trước khi thử lại; (2) khi thành công, kiểm tra đúng người nhận, số tiền, liên kết điều chỉnh và chứng từ chi trong quyền hạn rồi mới ghi đã hoàn. Nếu chi thành công 150.000 thì thu ròng còn 650.000, phí vẫn 650.000 vì đã giảm từ trước.

**Bài 3.** Trước phân bổ, `BT-03` vẫn phải thu bảo hiểm 800.000; khoản lô 1.800.000 được giữ chờ phân bổ ở phạm vi nhận tiền, không coi là tiền của lượt. Sau khi kiểm tra và phân bổ, lượt có thu ròng 200.000 + 800.000 = 1.000.000 và không còn phải thu/phải trả. Số 1.000.000 còn lại được phân bổ sang lượt tương ứng theo chi tiết hợp lệ, không ghi vào `BT-03`. **Given** `LOT-03` đã được ghi nhận từ nguồn ngân hàng này, **When** nhận lại cùng mã và cùng giao dịch, **Then** không tăng tiền nhận hoặc phân bổ lần hai, chỉ lưu dấu vết nhận lại. Có thể xác nhận tất toán khi số dư từng bên khớp, không còn tiền chờ phân bổ trong phạm vi lượt, chứng từ/ngoại lệ đã kiểm tra và người xác nhận đúng quyền; đủ tiền về tài khoản cơ sở chưa đáp ứng các điều kiện ấy.

**Bài 4.** Không chấp thuận gộp ngay, xóa lịch sử hoặc thu thêm. Chuyển chiều chuyên môn sang “cần xác minh lại” theo tín hiệu nguồn được ủy quyền; giữ kết luận tài chính của `DS-04/v1` vì chưa có căn cứ đổi phí. Giữ tối thiểu: `KQ-04/v1` và quan hệ bị thay thế bởi `v2`; tín hiệu xác minh lại kèm nguồn/phiên bản; `DS-04/v1` kèm giao dịch người bệnh 250.000 và bảo hiểm 450.000; hồ sơ đề nghị gộp cùng lý do, người đề nghị và trạng thái chờ phê duyệt. Đầu mối chuyên môn xử lý xác nhận; đầu mối đối chiếu theo dõi tác động tài chính; vai trò được giao duyệt gộp giải quyết hồ sơ trùng. **AC1:** Given có kết quả `v1` đã được phát hành, When tiếp nhận `v2` hợp lệ, Then giữ liên kết cũ–mới, nhật ký và trạng thái xác minh lại, không xóa bản cũ. **AC2:** Given chưa có quyết định đổi phí, When nhận yêu cầu thu thêm dựa riêng vào việc sửa kết quả, Then không sinh khoản thu 100.000 hoặc sửa `DS-04/v1`; ghi lý do và chuyển người có thẩm quyền nếu cần làm rõ. Các kiểm soát này bảo vệ bằng chứng mà không thay người có thẩm quyền quyết định chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhãn “đã hoàn tất” không đủ cho cả người điều phối và người đối chiếu tài chính?
2. Tài khoản có trạng thái không hoạt động hoặc bảng kê đã phát hành có tự chứng minh tất toán không? Cần kiểm tra gì thêm?
3. Vì sao tổng chênh lệch bằng 0 vẫn chưa đủ khi một bên thừa và một bên thiếu?
4. Trong chuỗi hủy dịch vụ → giảm phí → duyệt hoàn → chi hoàn, bước nào thay nghĩa vụ và bước nào thay tiền thực giữ?
5. Nếu xác nhận chuyên môn gửi lại cùng mã/phiên bản nhưng đến muộn, hệ thống nên giữ các thời điểm và dấu vết nào?
6. Thu ngân cần tra tình trạng hoàn tất để đối chiếu tiền. Vì sao không mặc nhiên cấp quyền đọc toàn bộ kết quả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mỗi bộ phận cần biết một kết luận khác nhau và phần việc còn tồn. Nhãn chung có thể che khoản bảo hiểm chưa thu hoặc khoản phải hoàn, trong khi xác nhận chuyên môn vẫn hợp lệ; cần tách nguồn, phạm vi, phiên bản và chủ xử lý cho từng chiều.
2. Không. Trạng thái của đối tượng và việc phát hành bảng kê không thay sổ chi tiết tiền; cần kiểm tra phí/phân bổ hiện hành, tiền thu/hoàn đã xác minh, số dư từng bên, tiền chờ phân bổ, chứng từ, ngoại lệ và quyền xác nhận.
3. Số tổng có thể bù nhầm các chủ thể độc lập. Còn phải trả một bên và phải thu bên khác vẫn là hai nghĩa vụ phải xử lý; muốn chuyển nghĩa vụ phải có căn cứ và phê duyệt riêng, không chỉ phép cộng.
4. Điều chỉnh giảm phí đã được phê duyệt thay nghĩa vụ hiện hành. Chỉ chi hoàn thành công đã xác minh mới thay tiền thực giữ và số đã hoàn; duyệt hoàn chỉ là quyền thực hiện, không phải bằng chứng tiền đã ra. Không giảm phí lần nữa ở bước chi.
5. Giữ thời điểm nghiệp vụ/hiệu lực tại nguồn, thời điểm tiếp nhận và lần nhận lại cùng nguồn, mã, phiên bản. Không tạo một xác nhận mới chỉ vì dữ liệu đến lại; phân biệt hai thời điểm giúp giải thích dữ liệu đến muộn mà không sửa ngược lịch sử.
6. Nhu cầu đối chiếu thường chỉ cần trạng thái, tham chiếu xác nhận và dữ liệu tài chính trong phạm vi được cấp. Nội dung kết quả đầy đủ không mặc nhiên cần thiết; hạn chế theo vai trò và mục đích giúp tránh lộ thông tin ngoài nhiệm vụ mà vẫn truy nguyên được bằng chứng khi người có quyền cần kiểm tra.

</details>

## Checklist nghiệm thu

- [ ] Tách được tiến trình lượt, xác nhận hoàn tất chuyên môn và kết luận tài chính; không dùng một cờ thay tất cả.
- [ ] Mỗi xác nhận chuyên môn có đúng mã lượt, phạm vi, nguồn được ủy quyền, phiên bản và trạng thái hiệu lực; không tự suy từ phí/kết quả.
- [ ] Chốt rõ phạm vi tài khoản–lượt và phiên bản bảng kê/phân bổ trước khi tính số dư.
- [ ] Kiểm tra tổng phí 2.000.000 = người bệnh 600.000 + bảo hiểm 1.400.000 trong ca mẫu; không cộng dòng bị hủy như phí còn hiệu lực.
- [ ] Tại T4 hiển thị đồng thời phải thu bảo hiểm 1.000.000 và phải trả người bệnh 300.000; không bù thành khoản thu của người bệnh.
- [ ] Chỉ ghi đã hoàn 300.000 khi có `PH-007` cùng xác nhận giao dịch thành công; không coi `DNH-007` là tiền đã chi.
- [ ] Tại T5 thu ròng người bệnh bằng 600.000 và phí vẫn 2.000.000; tại T6 thu gộp toàn lượt 2.300.000 trừ hoàn 300.000 bằng thu ròng 2.000.000.
- [ ] Tiền bảo hiểm nhận theo lô chỉ tính cho lượt sau khi phân bổ đúng; phản hồi chấp thuận không tự xóa phải thu.
- [ ] Tất toán chỉ được ghi sau khi số dư từng bên, tiền chờ phân bổ, chứng từ, ngoại lệ và quyền xác nhận đều đạt điều kiện đã chốt.
- [ ] Gửi lặp giao dịch thu/hoàn hoặc xác nhận không làm tăng tiền hoặc tạo kết luận trùng; dữ liệu đến muộn có dấu vết riêng.
- [ ] Hủy lịch trùng, gộp hồ sơ hoặc sửa kết quả không xóa giao dịch/lịch sử; thay đổi sau tất toán có căn cứ, phê duyệt và phiên bản khi cần.
- [ ] Phân quyền đọc/ghi theo vai trò; thu ngân không cần toàn bộ nội dung kết quả để đối chiếu tiền, và mọi ca chỉ dùng dữ liệu giả lập trong phạm vi nghiệp vụ.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được mở để đối chiếu mô hình tham khảo. Bài chọn cố định **FHIR R4 v4.0.1**, không trộn bộ mã của phiên bản khác. Quy trình, mã trạng thái nội bộ, số tiền và điều kiện tất toán trong ca là thiết kế giả lập của bài, không phải quy định bắt buộc từ FHIR.

- [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html): vòng đời lượt khám, phạm vi và quan hệ với các đối tượng liên quan.
- [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html): tài khoản theo dõi tài chính, bên chịu trách nhiệm và ranh giới với hệ thống tính số dư.
- [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html): chứng từ tính phí và các dòng phí.
- [HL7 FHIR R4: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): phản hồi xử lý yêu cầu, phân biệt với tiền nhận thực tế.
- [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): liên hệ khoản tiền thanh toán theo lô với các yêu cầu/chứng từ cụ thể để đối chiếu.
