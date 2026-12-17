# Quyền nhập, rà soát và phê duyệt kết quả của từng bộ phận

> **Trọng tâm:** một tài khoản nhìn thấy báo cáo không có nghĩa là được nhập, sửa, rà soát, phê duyệt hành chính hoặc phát hành báo cáo đó. Mỗi quyền phải gắn với đúng hành động, bộ phận, hồ sơ, phiên bản, thời hạn và người chịu trách nhiệm.
>
> **Giới hạn bài học:** đây là thiết kế vận hành hành chính trong module BUSINESS_DOMAIN_HEALTHCARE. Mọi người, mã hồ sơ, thời điểm, khoản phí và tài liệu đều là giả lập. Nội dung chuyên môn được biểu diễn bằng một gói dữ liệu trừu tượng; bài không hướng dẫn thực hiện xét nghiệm, đánh giá giá trị/ngưỡng, quyết định phê duyệt chuyên môn, chẩn đoán hoặc điều trị. “Phê duyệt” bên dưới luôn là **phê duyệt hành chính**, trừ khi nói rõ đó là bằng chứng chuyên môn đầu vào do một quy trình ngoài phạm vi cung cấp.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách ít nhất sáu hành động: nhập, sửa bản nháp, rà soát hành chính, chấp thuận hành chính, phát hành và xem/tải.
2. Lập một ma trận quyền có phạm vi theo cơ sở, bộ phận, đối tượng và thời gian; không suy quyền chỉ từ chức danh.
3. Chỉ ra người thao tác, người chịu trách nhiệm và căn cứ ủy nhiệm khi nhập thay hoặc bàn giao ca.
4. Theo dõi một quyết định hành chính đến đúng phiên bản báo cáo và phiên bản chính sách quyền.
5. Xử lý được sai bộ phận, bất đồng giữa các bên, ủy nhiệm hết hạn, sửa sau phát hành và yêu cầu trùng.
6. Chứng minh rằng chuyển trạng thái kết quả không tự đổi nghĩa vụ viện phí, khoản thu hoặc khoản hoàn.

## 1. Bối cảnh và bài toán vận hành

Giả sử cùng một lượt dịch vụ có ba bộ phận tham gia. Bộ phận A quản lý một báo cáo, bộ phận B quản lý một báo cáo khác, còn bộ phận điều phối chuyển hồ sơ cho người nhận. Nếu tất cả đều được gán quyền “quản lý kết quả”, hệ thống không trả lời được:

- Ai thực sự đã nhập dữ liệu và ai chịu trách nhiệm về nguồn đã cung cấp?
- Việc rà soát đang áp dụng cho bản nào?
- Người duyệt của A có được thao tác trên báo cáo thuộc B không?
- Người đã chuyển ca có còn được quyết định trên công việc đã bàn giao không?
- Một báo cáo đã phát hành có được ghi đè chỉ vì người sửa mang chức danh cao hơn không?

Bài học tập trung vào các câu hỏi này. Kỹ thuật phân tích yêu cầu, cách viết use case và các khái niệm BA nền tảng đã có trong BUSINESS_ANALYSIS; ở đây chỉ áp dụng chúng vào ranh giới thẩm quyền của quy trình kết quả.

## 2. Từ “kết quả” đến các đối tượng có thể phân quyền

### 2.1. Không gom mọi dữ liệu vào một bản ghi

| Đối tượng giả lập | Ví dụ | Câu hỏi hành chính cần trả lời |
|---|---|---|
| Hồ sơ người sử dụng dịch vụ | `HS-GIA-04` | Báo cáo gắn đúng hồ sơ nào? Người thao tác được xem phạm vi nào? |
| Lượt dịch vụ | `LUOT-GIA-09` | Quan hệ làm việc và bộ phận phụ trách tại thời điểm nào? |
| Yêu cầu dịch vụ | `YC-GIA-31` | Đơn vị nào nhận xử lý yêu cầu và đầu mối nào chịu trách nhiệm? |
| Báo cáo logic | `BC-GIA-A` | Chuỗi phiên bản nào thuộc cùng một báo cáo? |
| Phiên bản báo cáo | `BC-GIA-A/v1` | Gói dữ liệu và metadata nào đang được rà soát hoặc phát hành? |
| Bằng chứng chuyên môn đầu vào | `NGUON-GIA-71` | Có tham chiếu nguồn và người chịu trách nhiệm từ quy trình ngoài phạm vi hay chưa? |
| Phiếu rà soát hành chính | `RS-GIA-21` | Ai đã đối chiếu liên kết, phạm vi và chứng từ của phiên bản cụ thể? |
| Quyết định hành chính | `QD-GIA-11` | Ai chấp thuận việc chuyển tiếp phiên bản theo chính sách nào? |
| Lần phát hành | `PH-GIA-06` | Bản nào được cung cấp cho nhóm người nhận nào và lúc nào? |
| Ủy nhiệm | `UN-GIA-05` | Người được giao quyền có thể làm hành động gì trong khoảng nào? |
| Hồ sơ phí | `PHI-GIA-31` | Nghĩa vụ các bên, khoản đã thu và khoản còn phải thu là gì? |

Một báo cáo logic có thể có nhiều phiên bản. Một phiên bản có thể có nhiều lần gửi đến các nhóm người nhận được phép. Không lấy số lần gửi làm số lượng dịch vụ phát sinh phí.

### 2.2. Gói chuyên môn là đầu vào không diễn giải

Trong ví dụ, nội dung báo cáo chỉ được gọi là `GOI-TRUU-TUONG-01`. Người học không được suy ra ý nghĩa sức khỏe, mức độ bất thường hoặc tính đúng đắn chuyên môn từ mã đó.

Phân biệt hai việc:

- **Kiểm tra hành chính của bằng chứng:** tham chiếu có tồn tại, trỏ đến đúng báo cáo/phiên bản, đúng đơn vị phát hành và có đầu mối chịu trách nhiệm theo hồ sơ được cấp phép.
- **Đánh giá chuyên môn:** xem xét nội dung, điều kiện hoặc kết luận nghiệp vụ chuyên môn. Đây là trách nhiệm của quy trình ngoài phạm vi bài học; bài không định nghĩa tiêu chí, không thay thế quyết định đó.

Một bằng chứng có mặt không tạo ra quyền mới cho người dùng. Ngược lại, có quyền hành chính không cho phép tạo giả hoặc sửa thay bằng chứng chuyên môn.

### 2.3. Thuộc tính tối thiểu của hồ sơ quyền

Một quyết định cho phép cần xét đồng thời:

```text
Chủ thể thực hiện + vai trò được cấp + hành động xin thực hiện
+ cơ sở/bộ phận chịu trách nhiệm + đối tượng/phiên bản cụ thể
+ mục đích công việc + khoảng hiệu lực + phân công/ủy nhiệm còn hiệu lực
+ trạng thái hành chính hiện tại + ràng buộc tách nhiệm vụ
+ phiên bản chính sách áp dụng
```

Đây là mẫu mô tả yêu cầu nghiệp vụ, không phải mã điều khiển truy cập hay cấu hình bảo mật có thể triển khai trực tiếp. Không có quy tắc nào kiểu “trưởng bộ phận luôn được tất cả”. Khi thiếu căn cứ để cho phép, yêu cầu chuyển sang đầu mối có thẩm quyền; không tự mở rộng phạm vi.

## 3. Tách các hành động dễ bị nhầm

| Hành động | Nội dung hành chính được phép xét | Không được hiểu là |
|---|---|---|
| Nhập bản nháp | Gắn gói được giao với đúng mã yêu cầu, nguồn và người chịu trách nhiệm | Người nhập trở thành tác giả của nguồn |
| Sửa bản nháp | Điều chỉnh metadata được giao trước khi gửi rà soát; có lịch sử thay đổi | Được sửa mọi trường hay sửa bản đã phát hành |
| Gửi rà soát | Chuyển một phiên bản đã chốt sang hàng đợi đúng bộ phận | Đã được chấp thuận hoặc đã cung cấp cho người nhận |
| Rà soát hành chính | Đối chiếu mã liên kết, phạm vi, chứng từ và tính đầy đủ của trách nhiệm | Xác nhận nội dung chuyên môn đúng |
| Chấp thuận hành chính | Ghi nhận quyết định cho phép phiên bản đi tiếp trong luồng hành chính | Chữ ký chuyên môn hoặc căn cứ pháp lý tự động |
| Phát hành | Tạo bản phát hành đến nhóm người nhận đã được xác định và được phép | Mở quyền cho mọi người hoặc xóa yêu cầu quyền xem |
| Xem/tải | Truy cập đúng phiên bản, đúng mục đích, trong phạm vi được cấp | Được sửa, duyệt, tái sử dụng hoặc chuyển tiếp tự do |
| Đề nghị hiệu chỉnh/thu hồi | Mở một công việc có lý do và người xử lý | Tự sửa lịch sử hay tự làm mất bản đã được gửi |
| Quản trị quyền | Quản lý phân công, khoảng hiệu lực và chính sách được duyệt | Quyền phê duyệt nội dung hoặc xóa audit |

Trong bài, “rà soát” không chỉ là bấm một nút. Phiếu rà soát cần chỉ được phiên bản đã xem, kết quả đối chiếu hành chính, người thực hiện, thời điểm và lý do chuyển trả nếu có. Các nhãn trạng thái này là quy ước giả lập của hệ thống học tập, không phải tên trạng thái bắt buộc của chuẩn trao đổi dữ liệu.

## 4. Ma trận thẩm quyền theo bộ phận

### 4.1. Bối cảnh tổ chức giả lập

Cơ sở `CS-GIA-01` có các đầu mối sau:

- **BP-A, BP-B:** hai bộ phận nguồn độc lập. Mỗi bên phụ trách báo cáo được phân công cho chính mình; tên này không đại diện cho chức năng chuyên môn cụ thể.
- **BP-DP:** điều phối hành chính, theo dõi người nhận việc và thời hạn.
- **BP-HS:** quản lý phát hành hồ sơ theo phân công.
- **BP-TC:** viện phí và đối soát khoản thu, không chỉnh báo cáo.
- **BP-QT:** quản trị tài khoản và cấp quyền theo quy trình đã được phê duyệt.
- **BP-KT:** kiểm tra tuân thủ, được xem dấu vết trong phạm vi nhiệm vụ.

Trong mỗi bộ phận nguồn có thể có nhiều cá nhân và nhiều vai trò. Việc một người đồng thời giữ hai vai trò không được làm mất yêu cầu tách người nhập và người chấp thuận đối với cùng phiên bản trong chính sách mẫu này.

### 4.2. Ma trận mẫu cho báo cáo thuộc BP-A

Ký hiệu: `ĐK` = chỉ được làm khi thỏa phạm vi và điều kiện hành chính đã ghi; `ĐN` = chỉ được đề nghị; `—` = không có quyền theo vai trò đó. Tất cả các quyền dưới đây còn chịu giới hạn theo đối tượng và thời gian.

| Vai trò hành chính | Nhập/sửa nháp A | Rà soát A | Chấp thuận A | Phát hành A | Đề nghị hiệu chỉnh A | Xem dữ liệu cần thiết |
|---|---:|---:|---:|---:|---:|---|
| Người nhập được giao của BP-A | ĐK | — | — | — | ĐN | Bản nháp và hồ sơ liên kết tối thiểu được giao |
| Người rà soát của BP-A | — | ĐK | — | — | ĐN | Phiên bản và bằng chứng hành chính được giao |
| Người chấp thuận của BP-A | — | — | ĐK | — | ĐN | Phiên bản, phiếu rà soát và căn cứ cần thiết |
| Người nhập/duyệt của BP-B | — | — | — | — | ĐN | Không mặc định có quyền xem A |
| Điều phối BP-DP | — | — | — | — | ĐN | Trạng thái, người phụ trách và hạn việc; không mặc định xem gói |
| Người phát hành BP-HS | — | — | — | ĐK | ĐN | Bản đã được phép phát hành và nhóm nhận được giao |
| Nhân viên BP-TC | — | — | — | — | ĐN | Mã yêu cầu, mốc hành chính cần đối soát; không mặc định xem gói |
| Quản trị BP-QT | — | — | — | — | ĐN | Hồ sơ cấp quyền; không mặc định xem nội dung báo cáo |
| Kiểm tra BP-KT | — | — | — | — | ĐN | Nhật ký và hồ sơ được cấp cho cuộc kiểm tra cụ thể |

Ma trận cho BP-B được lập riêng. Không sao chép quyền A sang B chỉ vì hai bên cùng thuộc một cơ sở. Người thuộc B chỉ có thể nhận một công việc của A nếu tồn tại quyết định phân công/ủy nhiệm hợp lệ cho hành động đó; quyền làm việc ở B không tự biến thành quyền ở A.

### 4.3. Điều kiện đi kèm một ô “ĐK”

Ví dụ ô chấp thuận hành chính không chỉ chứa `Có/Không` mà phải có:

| Chiều giới hạn | Giá trị giả lập cho một quyết định |
|---|---|
| Chủ thể | `U-DUYET-A02`, dùng danh tính cá nhân, không dùng tài khoản chung |
| Hành động | Chấp thuận hành chính, không nhập và không phát hành |
| Phạm vi tổ chức | `CS-GIA-01 / BP-A` |
| Phạm vi đối tượng | Báo cáo được phân công trong `YC-GIA-31`; không mở cả hồ sơ |
| Phiên bản | `BC-GIA-A/v1`, không phải “phiên bản mới nhất” không xác định |
| Khoảng hiệu lực | Từ mốc giao việc đến mốc kết thúc ghi trong phân công |
| Tách nhiệm vụ | Chủ thể không phải người đã nhập phiên bản này |
| Đầu vào hành chính | Có phiếu rà soát còn áp dụng và tham chiếu nguồn đúng phiên bản |
| Chính sách | `CSQ-GIA/3`, ghi lại phiên bản tại thời điểm quyết định |
| Đầu ra | Quyết định có định danh, thời điểm, lý do và trách nhiệm |

Các điều kiện trên chỉ là chính sách của tình huống học tập. Danh sách ai được làm công việc chuyên môn trong tổ chức thực tế phải do tổ chức và các đầu mối có thẩm quyền xác lập; không thể suy từ bảng này.

## 5. Trách nhiệm khác với quyền bấm nút

### 5.1. Bốn danh tính không được đánh tráo

Một thao tác nhập thay có thể liên quan đến:

1. **Người thao tác:** tài khoản đã thực sự nhập vào hệ thống.
2. **Đầu mối nguồn:** người/bộ phận được ghi nhận trong tài liệu đầu vào ngoài phạm vi.
3. **Người chịu trách nhiệm công việc hành chính:** nhận bàn giao hoặc được phân công xử lý.
4. **Người ra quyết định hành chính:** đã rà soát/chấp thuận/phát hành theo quyền được cấp.

Có thể một người giữ nhiều trách nhiệm trong các công việc khác nhau, nhưng từng vai trò phải được ghi rõ. Không đổi `người thao tác` thành tên đầu mối nguồn để làm báo cáo trông như được nhập trực tiếp từ nguồn. Không ghi một người đã chuyển ca là người quyết định nếu người đó không thực hiện quyết định.

HL7 FHIR R4 mô tả Provenance như thông tin về hoạt động và các bên góp phần tạo hoặc thay đổi một tài nguyên, có thể gắn với phiên bản cụ thể. Ý tưởng này hữu ích khi mô tả nguồn của một bản báo cáo và trách nhiệm nhập thay; việc ánh xạ phải do dự án xác lập. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

### 5.2. Bàn giao là một nghiệp vụ riêng

Bàn giao cần có: công việc, phiên bản đang chờ, người giao, người nhận, thời điểm hiệu lực, phạm vi nhận và những vấn đề chưa giải quyết. Nhận bàn giao không có nghĩa là đã chấp thuận báo cáo.

Ví dụ `U-RS-A01` chuyển việc `CV-GIA-12` cho `U-RS-A03`:

- Phiếu bàn giao ghi `BC-GIA-A/v1` đang chờ đối chiếu giấy tờ liên kết.
- Người nhận xác nhận nhận công việc, không xác nhận thay kết quả rà soát chưa làm.
- Nếu người nhận chưa có quyền hành động, công việc ở trạng thái chờ phân công hợp lệ.
- Nếu công việc chuyển sang v2 trong lúc bàn giao, phải hiển thị v1 là căn cứ cũ; không tiếp tục quyết định trên v2 bằng phiếu bàn giao mơ hồ.

Mỗi công việc có một đầu mối chịu trách nhiệm hiện tại theo chính sách tình huống. Có thể có nhiều người phối hợp, nhưng không để “mọi người cùng chịu” làm mất người phải phản hồi.

## 6. Luồng hành chính và ràng buộc phiên bản

### 6.1. Một luồng mẫu

```mermaid
flowchart TD
    A["Nhận gói trừu tượng và căn cứ nguồn"] --> B["Tạo bản nháp theo phân công"]
    B --> C["Chốt phiên bản gửi rà soát hành chính"]
    C --> D{"Đúng phạm vi và đủ liên kết hành chính?"}
    D -- Chưa --> E["Trả lại kèm lý do và người nhận việc"]
    E --> B
    D -- Có --> F["Ghi phiếu rà soát cho phiên bản cụ thể"]
    F --> G["Người được giao chấp thuận hành chính"]
    G --> H{"Quyền, phân công và phiên bản còn phù hợp?"}
    H -- Chưa --> I["Tạm dừng để đầu mối có thẩm quyền xử lý"]
    H -- Có --> J["Ghi quyết định hành chính"]
    J --> K["Người phát hành kiểm tra phạm vi nhận"]
    K --> L["Tạo lần phát hành của đúng phiên bản"]
    L --> M["Theo dõi giao nhận và đề nghị hiệu chỉnh nếu có"]
```

Sơ đồ không mô tả điều kiện chấp thuận chuyên môn. Việc tham chiếu bằng chứng từ quy trình ngoài phạm vi chỉ nhằm giữ liên kết trách nhiệm và phiên bản.

### 6.2. Bảng chuyển trạng thái mẫu

| Trạng thái trước | Hành động | Người có thể thực hiện | Đầu ra hành chính |
|---|---|---|---|
| Nháp | Gửi rà soát | Người nhập được giao | Chốt định danh phiên bản và tạo việc rà soát |
| Chờ rà soát | Trả lại | Người rà soát được giao | Lý do, người nhận việc và lịch sử chuyển trả |
| Chờ rà soát | Ghi rà soát xong | Người rà soát được giao | Phiếu gắn với phiên bản đã xem |
| Đã rà soát | Chấp thuận hành chính | Người được giao khác người nhập | Quyết định cho đúng phiên bản, không phát hành ngầm |
| Được phép phát hành | Phát hành | Người phát hành được giao | Lần phát hành, nhóm nhận, thời điểm và trạng thái giao |
| Đã phát hành | Đề nghị hiệu chỉnh | Chủ thể có quyền đề nghị | Công việc mới liên kết bản cũ, không ghi đè |
| Đang hiệu chỉnh | Gửi phiên bản mới | Người được giao trong phạm vi sửa | Chuỗi mới quay qua luồng hành chính thích hợp |

Một quyết định chấp thuận cho v1 không tự áp dụng cho v2. Nếu sửa lỗi hành chính làm thay đổi dữ liệu mà người rà soát/duyệt đã dựa vào, dự án cần xác định bằng chính sách hoạt động nào phải làm lại; trong tình huống học tập này, phiên bản mới phải có quyết định hành chính mới. Không biến một sửa đổi thành “không đáng kể” chỉ để tránh lưu vết.

### 6.3. Cái nhìn hiện tại và lịch sử

Nên biểu diễn riêng, chẳng hạn ảnh chụp công việc khi v1 đã được cung cấp và v2 còn đang chuẩn bị:

```text
Báo cáo logic: BC-GIA-A
Bản đang được cung cấp theo chính sách: v1 / lần phát hành PH-GIA-06
Bản đang chuẩn bị hiệu chỉnh: v2 / chưa phát hành
Quyết định gần nhất trên v1: QD-GIA-11
Công việc đang mở trên v2: CV-GIA-19
```

Không dùng một nhãn “Đã duyệt” duy nhất cho cả báo cáo logic. Người dùng cần biết nhãn đó thuộc bản nào. Việc v2 đang chờ không tự làm v1 trở thành không tồn tại. Nếu cơ quan có thẩm quyền quyết định tạm ngừng cung cấp v1, phải có một quyết định riêng nêu rõ phạm vi và thời điểm; giao diện không tự suy điều đó từ việc có bản mới.

HL7 FHIR R4 có mô hình DiagnosticReport để biểu diễn báo cáo và liên hệ với yêu cầu, đối tượng liên quan cùng các tài nguyên khác. Mô hình trao đổi này giúp tham khảo cách tách định danh báo cáo và liên kết nguồn, nhưng không quy định ma trận quyền của từng bệnh viện. Các nhãn hành chính trong bài không phải ánh xạ mặc định sang `DiagnosticReport.status`. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 7. Thời điểm, ủy nhiệm và thay đổi quyền

### 7.1. Một mốc thời gian không đủ

| Mốc | Ý nghĩa | Không được thay thế bằng |
|---|---|---|
| Thời điểm nguồn được ghi nhận | Mốc trên hồ sơ đầu vào giả lập | Thời gian người nhập mở màn hình |
| Thời điểm thao tác thực tế | Khi người dùng thực hiện hành động | Thời điểm được nhập lại theo lời kể |
| Thời điểm hệ thống ghi nhận | Khi sự kiện được lưu nhận | Mặc định luôn bằng thời điểm xảy ra |
| Hiệu lực phân công/ủy nhiệm | Khoảng được phép làm công việc | Thời gian đăng nhập tài khoản |
| Thời điểm quyết định | Khi quyết định cho phiên bản được ghi | Mốc phát hành về sau |
| Thời điểm phát hành và giao nhận | Khi tạo bản cung cấp và khi ghi nhận kết quả giao | Thời điểm chấp thuận hành chính |

Tình huống dùng múi giờ `UTC+07:00`. Dữ liệu nhập muộn phải giữ cả mốc được khai báo và mốc hệ thống ghi nhận, kèm căn cứ. Không lùi ngày quyết định để làm một ủy nhiệm hết hạn trở nên hợp lệ.

### 7.2. Ủy nhiệm có đối tượng và giới hạn

Ví dụ `UN-GIA-05` chỉ giao quyền rà soát hành chính cho `U-RS-A03` tại `CS-GIA-01/BP-A`, cho nhóm công việc được nêu, từ `08:00` đến trước `12:00` ngày giả lập D. Nó không cho phép:

- Chấp thuận thay vì rà soát.
- Xử lý báo cáo BP-B hoặc cơ sở khác.
- Ủy nhiệm lại cho người thứ ba nếu không có căn cứ riêng.
- Hoàn thành quyết định lúc `12:05` chỉ vì đã mở màn hình lúc `11:50`.
- Sửa hoặc xóa các quyết định đã tồn tại.

Quyền cần được đánh giá tại lúc thực hiện hành động nghiệp vụ, không chỉ tại lúc bắt đầu phiên làm việc. Nếu thiếu quyền tại thời điểm gửi quyết định, hệ thống không ghi nhận thành công rồi “bổ sung quyền sau”. Người phụ trách nhận việc được thông báo qua quy trình đã xác lập.

### 7.3. Thu hồi quyền không sửa lịch sử

Khi một người chuyển bộ phận:

- Các công việc chưa hoàn thành cần được chuyển cho đầu mối có phạm vi phù hợp.
- Hành động mới phải xét quyền hiện tại.
- Quyết định cũ còn được lưu với căn cứ và chính sách tại lúc đã thực hiện; không xóa dấu vết người đó từng làm.
- Nếu có nghi vấn quyền cũ không hợp lệ, mở hồ sơ xem xét. Người có thẩm quyền quyết định cách xử lý các phiên bản/lần phát hành bị ảnh hưởng; không tự coi mọi bản cũ đều hợp lệ hoặc đều vô hiệu.

Quyền hiện tại và bằng chứng về quyền tại thời điểm quá khứ là hai loại dữ liệu khác nhau, cần tách trong báo cáo kiểm tra.

## 8. Bất đồng giữa các bộ phận và xử lý ngoại lệ

### 8.1. Bất đồng không được giải bằng cách ghi đè

BP-A cho rằng `BC-GIA-A/v1` thuộc `YC-GIA-31`; BP-DP phản ánh liên kết phải là yêu cầu khác. Người điều phối không có quyền sửa báo cáo để làm hai danh sách khớp nhau.

Hồ sơ bất đồng cần ghi:

1. Mã báo cáo và phiên bản bị phản ánh.
2. Các bên nêu ý kiến, vai trò và thời điểm.
3. Phạm vi thông tin được cung cấp cho từng bên, không đính kèm toàn bộ hồ sơ theo thói quen.
4. Nội dung bất đồng ở mức hành chính và tài liệu tham chiếu được phép dùng.
5. Đầu mối chịu trách nhiệm phân xử hành chính, thời hạn phản hồi và trạng thái chờ.
6. Quyết định cuối, căn cứ, các bản phát hành liên quan và công việc tiếp theo.

Trong khi chờ, chỉ những chuyển tiếp bị ảnh hưởng mới bị tạm dừng theo quyết định có thẩm quyền. Không tự mở quyền xem toàn bộ dữ liệu cho tất cả các bên chỉ để trao đổi thuận tiện. Nếu vấn đề thuộc nội dung chuyên môn, ghi nhận tuyến chuyển đến quy trình chuyên môn ngoài phạm vi; bài này không hướng dẫn giải quyết nội dung đó.

### 8.2. Các nhánh ngoại lệ cần nêu rõ

| Ngoại lệ | Cách xử lý hành chính trong tình huống | Bằng chứng cần giữ |
|---|---|---|
| Người nhập không thuộc bộ phận sở hữu | Không ghi thay; chuyển yêu cầu đến người được phân công | Người đề nghị, phạm vi thiếu, người nhận việc |
| Cùng người nhập và người chấp thuận | Không ghi quyết định chấp thuận theo chính sách tách nhiệm vụ của bài | Hai vai trò trên cùng phiên bản, lý do từ chối |
| Không có người chấp thuận trong ca | Chờ phân công hợp lệ hoặc ủy nhiệm đúng phạm vi | Chủ công việc, mốc chờ, hồ sơ phân công |
| Ủy nhiệm hết hạn khi gửi | Không công nhận hành động mới theo ủy nhiệm cũ | Mốc yêu cầu, mốc hết hạn và kết quả kiểm tra quyền |
| Phiếu rà soát trỏ v1 nhưng đang duyệt v2 | Trả về luồng rà soát phiên bản phù hợp | Quan hệ v1/v2 và quyết định không dùng phiếu cũ |
| Hai người xử lý cùng phiên bản | Không âm thầm lấy quyết định đến sau thay quyết định trước | Căn cứ mỗi yêu cầu và kết quả giải quyết xung đột |
| Gửi lặp do người dùng chưa thấy phản hồi | Đối chiếu yêu cầu nghiệp vụ đã nhận; không sinh hai quyết định hoặc hai khoản phí | Mã yêu cầu, kết quả đã xử lý, liên kết sự kiện lặp |
| Phát hành thất bại đến một nhóm nhận | Giữ quyết định cũ, quản lý lần giao thất bại và giao lại đúng phạm vi | Nhóm nhận, phiên bản, lý do và kết quả giao lại |
| Đề nghị thu hồi bản đã cung cấp | Mở quy trình có thẩm quyền; ghi phạm vi thu hồi và thông báo được giao | Lần phát hành liên quan, trạng thái xử lý từng nơi nhận |
| Đối tác ngoài cơ sở gửi gói báo cáo | Xác định nguồn, phạm vi tiếp nhận và người chịu trách nhiệm; không nhận diện đối tác bằng tài khoản nội bộ giả | Tham chiếu nguồn và quyết định tiếp nhận hành chính |

Một người giữ chức danh cao hơn không mặc định được “bỏ qua” các nhánh trên. Ngoại lệ cần có quyết định phù hợp với chính sách và lưu dấu vết, không có tài khoản dùng chung hay quyền không giới hạn dành cho lúc bận.

## 9. Audit và nguồn gốc: trả lời hai nhóm câu hỏi

### 9.1. Dấu vết hành động

Audit cần đủ để trả lời: ai đã xin thực hiện hành động gì, trên đối tượng/phiên bản nào, trong phạm vi nào, khi nào, kết quả ra sao và theo căn cứ quyền nào. Cả yêu cầu được chấp nhận lẫn bị từ chối đều có ý nghĩa đối với việc xem xét tuân thủ, theo chính sách ghi nhận của dự án.

Mẫu sự kiện nghiệp vụ trừu tượng:

```text
Sự kiện: SK-GIA-204
Người thao tác: U-DUYET-A02
Vai trò dùng khi thao tác: Chấp thuận hành chính BP-A
Đối tượng: BC-GIA-A/v1
Hành động được yêu cầu: Chấp thuận hành chính
Công việc: CV-GIA-14
Phân công: PC-GIA-08
Chính sách tại thời điểm quyết định: CSQ-GIA/3
Thời điểm xảy ra / thời điểm ghi nhận: hai giá trị được giữ riêng
Kết quả: Được ghi nhận
Quyết định được tạo: QD-GIA-11
Liên kết phiếu rà soát: RS-GIA-21
Nội dung gói chuyên môn: Không sao chép vào sự kiện này
```

Nhật ký không nên trở thành một bản sao đầy đủ của báo cáo nhạy cảm. Việc xem log cũng cần quyền. Khi phát hiện nhật ký sai, ghi bản bổ sung/đính chính theo quy trình quản lý nhật ký thay vì cho người thao tác xóa vết cũ.

FHIR R4 AuditEvent là mô hình ghi sự kiện phục vụ theo dõi an ninh và audit, có thể ghi chủ thể, đối tượng, thời điểm cùng kết quả. Trang đặc tả cũng phân biệt audit với thông tin nguồn gốc và lưu ý bảo vệ tính toàn vẹn nhật ký. Trong bài, đó là nguồn tham khảo cho yêu cầu lưu vết, không phải một công cụ tự cấp quyền. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 9.2. Nguồn gốc một phiên bản

Nguồn gốc trả lời: phiên bản này được hình thành từ gói nào, thao tác nào, người/bộ phận nào liên quan và nó thay thế hoặc kế thừa bản nào. Một chuỗi nguồn gốc tốt không thay thế nhật ký ai đã xem hoặc xin tải dữ liệu.

Ví dụ cần lần theo được:

```text
NGUON-GIA-71 → nhập theo PC-GIA-07 → BC-GIA-A/v1
BC-GIA-A/v1 + đề nghị hiệu chỉnh HC-GIA-02 → BC-GIA-A/v2
RS-GIA-21 → chỉ áp dụng BC-GIA-A/v1
QD-GIA-11 → chỉ áp dụng BC-GIA-A/v1
PH-GIA-06 → cung cấp BC-GIA-A/v1 cho nhóm nhận được ghi trong lần phát hành
```

Việc người dùng tải báo cáo không làm họ trở thành người tạo ra phiên bản đó. Việc một phiên bản có đầy đủ nguồn gốc cũng không tự chứng minh mọi lần truy cập vào nó đều hợp lệ.

## 10. Ví dụ hoàn chỉnh: hai bộ phận, một lượt, hai báo cáo

### 10.1. Dữ kiện ban đầu

Tất cả dữ kiện dưới đây thuộc một ngày giả lập D, dùng `UTC+07:00`:

- Hồ sơ `HS-GIA-04`, lượt `LUOT-GIA-09`, yêu cầu `YC-GIA-31` thuộc `CS-GIA-01`.
- `BC-GIA-A` do BP-A quản lý; `BC-GIA-B` do BP-B quản lý. Hai báo cáo không phải hai phiên bản của nhau.
- `GOI-TRUU-TUONG-01` có tham chiếu nguồn `NGUON-GIA-71`; nội dung không được trình bày trong bài.
- `U-NHAP-A01` được nhập bản nháp A; `U-RS-A03` được rà soát A theo `UN-GIA-05`, hiệu lực `08:00–trước 12:00`.
- `U-DUYET-A02` được chấp thuận hành chính A, không phải người nhập. `U-PH-HS01` được phát hành A cho `NHOM-NHAN-GIA-1` theo hồ sơ quyền riêng.
- `U-DUYET-B01` chỉ có quyền thuộc BP-B; `U-DP01` chỉ theo dõi trạng thái và điều phối.
- Bằng chứng chuyên môn theo quy trình ngoài phạm vi đã được cung cấp dưới dạng tham chiếu được quản lý; bài không đánh giá nội dung của bằng chứng đó.

### 10.2. Các bước xảy ra

| Mốc giả lập | Sự kiện | Kết quả hành chính đúng |
|---|---|---|
| 08:15 | `U-NHAP-A01` nhập A theo phân công | Tạo nháp A, giữ danh tính người nhập và tham chiếu nguồn riêng |
| 08:30 | Người nhập gửi rà soát | Chốt `BC-GIA-A/v1`, tạo công việc cho người rà soát phù hợp |
| 08:35 | `U-DUYET-B01` muốn chấp thuận A vì thấy A cùng lượt | Không cho phép theo quyền BP-B; ghi yêu cầu và đầu mối xử lý |
| 08:45 | `U-RS-A03` đối chiếu hành chính đúng phạm vi | Tạo `RS-GIA-21` cho A/v1, không áp dụng cho B |
| 09:00 | `U-DUYET-A02` chấp thuận hành chính | Tạo `QD-GIA-11` cho A/v1, gắn phân công và chính sách |
| 09:10 | `U-PH-HS01` phát hành đúng nhóm nhận | Tạo `PH-GIA-06`, không mở quyền xem cho toàn cơ sở |
| 10:00 | Điều phối phát hiện cần làm rõ một liên kết hành chính của A | Mở `HC-GIA-02`, giao đúng đầu mối; không sửa thay |
| 10:20 | Người được giao chuẩn bị bản hiệu chỉnh | Tạo A/v2 liên kết A/v1; A/v2 chưa có quyết định mới |
| 12:05 | `U-RS-A03` gửi rà soát cho A/v2 bằng ủy nhiệm cũ | Không chấp nhận hành động mới; chờ phân công hợp lệ |
| 12:20 | Đầu mối có quyền giao `U-RS-A04` rà soát A/v2 theo `PC-GIA-09`, hiệu lực từ `12:20` đến trước `14:00` | Ghi bàn giao và phân công mới; không sửa thời gian hết hạn cũ |
| 12:35 | `U-RS-A04` thực hiện rà soát hành chính A/v2 trong phạm vi mới | Tạo `RS-GIA-22` chỉ cho A/v2; không đổi `RS-GIA-21` |
| 12:45 | `U-DUYET-A02` chấp thuận hành chính A/v2 theo `PC-GIA-10` còn hiệu lực, khác người nhập | Tạo `QD-GIA-12` dựa trên `RS-GIA-22` và `CSQ-GIA/3`; giữ nguyên quyết định v1 |
| 13:00 | `U-PH-HS01` được phân công phát hành A/v2, đối chiếu lại quyền của `NHOM-NHAN-GIA-1` tại lúc phát hành | Tạo `PH-GIA-07` của A/v2; ghi giao thành công cho nhóm được phép, liên kết lần cung cấp v1 |

Tại ảnh chụp `12:20`, A/v2 vẫn chưa được rà soát: nhận việc không phải là hoàn thành việc. Chỉ khi sự kiện `12:35` thực sự xảy ra mới có `RS-GIA-22`; tương tự, không được ghi sớm quyết định hoặc lần phát hành của các mốc sau.

Đầu ra cuối ca tại `13:00` là chuỗi `A/v1 → A/v2`, hai phiếu `RS-GIA-21/22`, hai quyết định `QD-GIA-11/12` và hai lần phát hành `PH-GIA-06/07` có đích phiên bản rõ ràng. A/v2 có lần cung cấp mới nhất theo chính sách giả lập của ca; A/v1 vẫn được bảo toàn cùng lịch sử đã cung cấp. Báo cáo B không bị đổi trạng thái, không bị gộp vào chuỗi của A. Không tái sử dụng quyết định v1 cho v2 và không tạo khoản phí mới.

### 10.3. Điểm thiết kế và tiêu chí chấp nhận

| Điểm thiết kế | Tiêu chí có thể quan sát |
|---|---|
| Quyền theo bộ phận | Yêu cầu của người duyệt B trên A không tạo được quyết định A |
| Phân tách người nhập và người chấp thuận | Nhật ký cho thấy hai danh tính khác nhau cho cùng A/v1 |
| Quyết định theo phiên bản | Màn hình và bản xuất chỉ rõ `QD-GIA-11` thuộc A/v1, không thuộc A/v2 |
| Nhập thay không giả tác giả | Hồ sơ hiển thị người thao tác và nguồn ở hai thuộc tính khác nhau |
| Quyền có thời hạn | Mốc `12:05` không được nhận theo ủy nhiệm hết trước `12:00` |
| Điều phối không được sửa | `HC-GIA-02` tạo việc và trách nhiệm, không trực tiếp đổi gói hoặc liên kết báo cáo |
| Người nhận theo phạm vi | Chỉ nhóm được giao có lần phát hành; không suy quyền từ cùng lượt |
| Không mất lịch sử | Có thể đọc chuỗi v1, v2 và các quyết định tương ứng theo quyền được cấp |
| Không sinh phí vì thao tác lặp | Gửi lại một yêu cầu phát hành không tự tạo dịch vụ hoặc khoản thu mới |

Đối với từng tiêu chí, dữ liệu kiểm chứng phải là hồ sơ và nhật ký giả lập được phép xem. Không sử dụng hồ sơ bệnh nhân thật để minh họa.

**Vì sao chọn các điểm thiết kế này?**

1. **Khóa quyết định vào phiên bản, không vào tên báo cáo:** người nhận có thể đang giữ v1 trong lúc v2 được chuẩn bị. Lưu riêng hai căn cứ giúp giải thích đúng bản nào đã được xem, thay vì làm lịch sử đổi theo màn hình hiện tại.
2. **Tách vai trò và phạm vi bộ phận:** người của BP-B có thể biết cùng một lượt nhưng không có trách nhiệm với A. Phân công có đối tượng ngăn việc phối hợp hành chính bị biến thành quyền quyết định ngoài phạm vi.
3. **Kiểm tra thời hạn tại hành động:** mở màn hình không giữ chỗ cho quyền đã hết. Từ chối lúc 12:05 và giao mới lúc 12:20 giữ đúng trách nhiệm, không hợp thức hóa hồi tố.
4. **Tách phát hành, giao nhận và tài chính:** chấp thuận chưa chứng minh đã giao, giao lại chưa chứng minh có dịch vụ mới, và cả hai chưa chứng minh có tiền vào. Các hồ sơ tách biệt tránh suy trạng thái từ một nút “đã xong”.

### 10.4. Sản phẩm BA bàn giao và tiêu chí Given–When–Then

Bộ bàn giao của ca gồm ma trận mục 4, bảng luồng mục 6, bảng sự kiện mục 10.2 và các tiêu chí dưới đây. Mỗi yêu cầu phải có danh tính cá nhân, hành động, báo cáo/phiên bản, công việc, căn cứ phân công/ủy nhiệm, phiên bản chính sách, mốc thực hiện/ghi nhận và kết quả. Lần phát hành bổ sung nhóm nhận cùng kết quả giao; hồ sơ phí chỉ được tham chiếu, không bị sửa bởi quyết định kết quả.

| Mã | Given — dữ kiện đã có tại mốc xét | When — hành động | Then — đầu ra và điều không được làm |
|---|---|---|---|
| AC-01 | 08:35, người duyệt chỉ có quyền BP-B, đích A/v1 | Yêu cầu chấp thuận A/v1 | Không tạo quyết định; giữ sự kiện không được phép và đầu mối điều phối, không mở quyền BP-A |
| AC-02 | 08:45, ủy nhiệm rà soát A còn hiệu lực; A/v1 là đích được giao | Gửi rà soát hành chính | Tạo đúng một RS-GIA-21 cho A/v1, không đánh dấu B hoặc A/v2 |
| AC-03 | 09:00, có RS-GIA-21 và người chấp thuận A khác người nhập | Ghi quyết định A/v1 | Tạo QD-GIA-11 gắn A/v1 và căn cứ quyền; chưa phát hành ngầm |
| AC-04 | 12:05, ủy nhiệm cũ hết trước 12:00; A/v2 đang chờ | Người rà soát cũ gửi phiếu rà soát | Không tạo phiếu rà soát thành công cho v2; giữ yêu cầu bị từ chối và công việc chờ, không lùi thời gian |
| AC-05 | 12:20, PC-GIA-09 vừa có hiệu lực nhưng chưa có thao tác rà soát mới | Người nhận xác nhận bàn giao | Chỉ đổi người chịu trách nhiệm công việc; A/v2 vẫn chờ rà soát |
| AC-06 | 13:00, RS-GIA-22, QD-GIA-12 và quyền phát hành/nhận A/v2 đều hợp lệ theo chính sách ca | Phát hành A/v2 cho nhóm đã giao | Tạo PH-GIA-07 với phiên bản, nhóm nhận và trạng thái giao; bảo toàn PH-GIA-06, không tự cấp quyền cho nhóm khác |
| AC-07 | PH-GIA-07 đã được xử lý; không có nghiệp vụ phí mới | Gửi lại cùng yêu cầu phát hành nghiệp vụ | Trả liên kết kết quả đã có, ghi nhận yêu cầu lặp theo chính sách; không nhân đôi quyết định, lần phát hành nghiệp vụ hay khoản phí |

Các dòng trên là tiêu chí nghiệm thu nghiệp vụ trên dữ liệu giả lập, không phải quy trình xác nhận chuyên môn hay cấu hình điều khiển truy cập có thể triển khai nguyên xi. Đánh giá AC-04 không được dùng phân công mới của AC-05 làm bằng chứng rằng người cũ đã có quyền lúc 12:05.

## 11. Phí và trách nhiệm các bên là một luồng tách biệt

### 11.1. Một bảng đối soát độc lập

Trong chính ca giả lập trên, `PHI-GIA-31` là nghĩa vụ của dịch vụ đã có căn cứ riêng:

| Khoản | Nghĩa vụ theo hồ sơ phí giả lập | Đã thu | Còn phải thu |
|---|---:|---:|---:|
| Người sử dụng dịch vụ | 400.000 đồng | 400.000 đồng | 0 đồng |
| Bên chi trả giả lập | 600.000 đồng | 250.000 đồng | 350.000 đồng |
| Tổng | 1.000.000 đồng | 650.000 đồng | 350.000 đồng |

Không có khoản hoàn hoặc khoản điều chỉnh trong bảng này, nên tiền thu ròng là `650.000 đồng`. Các số tiền chỉ là dữ liệu học tập, không đại diện cho biểu giá hoặc quy định bảo hiểm nào.

Khi báo cáo A từ v1 sang v2 do hiệu chỉnh hành chính:

- Không tự sinh phí dịch vụ lần hai.
- Không biến `350.000 đồng` còn phải thu thành đã nhận.
- Không đổi người chịu khoản tiền chỉ vì đổi người chấp thuận báo cáo.
- Không coi thao tác “chấp thuận hành chính” là chấp nhận thanh toán của bên chi trả.
- Không cho BP-TC sửa gói báo cáo để làm bộ hồ sơ phí khớp nhanh hơn.

Nếu một bên đề nghị điều chỉnh phí, BP-TC mở hồ sơ điều chỉnh với căn cứ và thẩm quyền riêng. Liên kết đến báo cáo giúp truy vết, không thay thế quyết định tài chính. Nếu đề nghị hoàn được chấp thuận, cần phân biệt **nghĩa vụ phải hoàn** và **tiền đã thực sự hoàn**; kết quả báo cáo vẫn có lịch sử riêng.

### 11.2. Luồng kết quả không làm “khóa mềm” trách nhiệm

Không tự đặt quy tắc “chưa trả hết phí thì được đổi trạng thái báo cáo” hoặc “đã phát hành thì mọi bên đã thanh toán”. Nếu tổ chức có chính sách về quyền cung cấp hồ sơ, chính sách đó phải được đầu mối có thẩm quyền xác lập và xem xét theo quy định áp dụng; không suy ra từ ví dụ tài chính của bài.

BP-TC chỉ được tiếp cận phần dữ liệu cần cho đối soát đã được cấp phép. Có liên kết phí với kết quả không đồng nghĩa với quyền tải toàn bộ báo cáo. Tương tự, người phát hành báo cáo không được tự chấp thuận hoàn tiền.

```mermaid
flowchart LR
    YC["Yêu cầu dịch vụ giả lập"] --> KQ["Chuỗi phiên bản và quyết định hành chính"]
    YC --> PHI["Hồ sơ nghĩa vụ phí"]
    KQ --> PHAT["Phát hành và giao nhận đúng phạm vi"]
    PHI --> THU["Khoản thu thực tế"]
    PHI --> DC["Hồ sơ điều chỉnh hoặc hoàn nếu được duyệt riêng"]
    KQ -. Tham chiếu đối soát, không tự đổi tiền .-> PHI
```

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách làm rõ yêu cầu |
|---|---|---|
| Một quyền “quản lý kết quả” cho mọi bộ phận | Không xác định được phạm vi nhập, duyệt, phát hành | Tách hành động, đối tượng, bộ phận và thời hạn |
| Coi người nhập là người chịu trách nhiệm nguồn | Mất căn cứ nhập thay | Lưu danh tính thao tác, nguồn và người nhận trách nhiệm riêng |
| Dùng chức danh thay cho phân công | Người không nhận việc vẫn có thể quyết định | Yêu cầu căn cứ vai trò và phạm vi công việc còn hiệu lực |
| Coi cùng lượt là cùng quyền | Rò rỉ báo cáo giữa các bộ phận | Xét quyền từng báo cáo và từng mục đích |
| Chỉ kiểm tra quyền khi đăng nhập | Ủy nhiệm hết hạn vẫn bị dùng | Xét căn cứ quyền tại hành động quyết định |
| “Đã duyệt” không kèm phiên bản | Quyết định cũ bị dùng cho nội dung mới | Hiển thị phiên bản đích và quyết định tương ứng |
| Tự nhận việc bằng tài khoản chung | Không xác định được ai chịu trách nhiệm | Danh tính cá nhân và bản ghi bàn giao rõ ràng |
| Ghi đè bản đã phát hành | Mất đối chiếu giữa bản người nhận đã thấy và bản hiện tại | Chuỗi phiên bản và lần phát hành có liên kết |
| Xóa lần phát hành thất bại để báo cáo đẹp | Không giải thích được việc chậm giao | Giữ sự kiện thất bại và kết quả xử lý tiếp |
| Thu hồi quyền bằng cách xóa lịch sử | Không kiểm tra được quyết định quá khứ | Tách quyền hiện tại khỏi dấu vết lịch sử |
| Log sao chép mọi nội dung chuyên môn | Mở thêm kho dữ liệu nhạy cảm không cần thiết | Ghi định danh, phạm vi, kết quả và tham chiếu tối thiểu |
| “Đã duyệt kết quả” đồng nghĩa “đã duyệt phí” | Sổ nghĩa vụ và tiền thực thu sai | Hai luồng, hai thẩm quyền, liên kết để đối soát |

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, dùng dữ liệu giả lập và UTC+07:00. Không cộng tiền, quyền hay sự kiện giữa các bài; không cần dữ liệu của ca mẫu để giải.

### Bài 1. Đọc ma trận thay vì đoán quyền

`U-X` có quyền rà soát hành chính tại BP-A, được giao `BC-TH-01-A/v3` trong ngày D. Người này nhìn thấy danh sách có `BC-TH-01-B/v1` cùng lượt, thuộc BP-B. Không có phân công chéo và không có quyền chấp thuận hoặc tải báo cáo B được cung cấp trong dữ kiện. U-X đề nghị:

1. Rà soát A/v3.
2. Chấp thuận A/v3.
3. Rà soát B/v1.
4. Tải toàn bộ báo cáo B để giải thích vì sao chậm.

**Đầu ra:** một bảng bốn dòng nêu hành động nào có căn cứ để tiếp tục kiểm tra quyền, hành động nào chưa có căn cứ và thông tin còn phải xác minh. Nêu ít nhất hai điều cần kiểm tra tại thời điểm gửi rà soát A/v3. Không suy quyền từ việc danh sách đã hiển thị.

### Bài 2. Đối soát tài chính không suy từ trạng thái báo cáo

Trong ca độc lập `PHI-TH-02`, hồ sơ phí có đúng các số liệu sau:

| Bên chịu nghĩa vụ | Nghĩa vụ | Đã thu thực tế | Còn phải thu |
|---|---:|---:|---:|
| Người sử dụng dịch vụ | 400.000 đồng | 400.000 đồng | 0 đồng |
| Bên chi trả giả lập | 600.000 đồng | 250.000 đồng | 350.000 đồng |

Không có khoản điều chỉnh, khoản thu mới hoặc khoản hoàn. `BC-TH-02/v2` vừa được phát hành để thay thế việc cung cấp v1 sau hiệu chỉnh hành chính. Nhân viên đề nghị ghi bên chi trả đã thanh toán đủ vì “kết quả đã được duyệt lại”.

**Đầu ra:** tính tổng nghĩa vụ, tổng đã thu, tổng còn phải thu và tiền thu ròng; viết hai câu phân biệt căn cứ đổi số đã thu với căn cứ phát hành báo cáo. Nêu người/bộ phận nào phải nhận một đề nghị điều chỉnh tài chính, không tự chấp nhận đề nghị đó.

### Bài 3. Phiên bản và thời hạn tại mốc quyết định

Ủy nhiệm rà soát của `U-Y` cho báo cáo `BC-TH-03` thuộc BP-A kết thúc trước `15:00` ngày D. Người này mở v4 lúc `14:50`. Lúc `14:55`, một công việc hiệu chỉnh tạo v5; chưa có rà soát mới cho v5. Lúc `15:02`, U-Y gửi phiếu rà soát mang nhãn chung “BC-TH-03”, không chỉ phiên bản. Công việc hiện do điều phối `U-DP-03` theo dõi; điều phối không có quyền rà soát hay cấp ủy nhiệm.

**Đầu ra:** chỉ ra ít nhất ba điểm không đủ để ghi nhận rà soát thành công; lập một bản ghi xử lý ngoại lệ gồm đích phiên bản chưa rõ, mốc thực hiện, kết quả quyền, người theo dõi và tuyến chuyển đến đầu mối có thẩm quyền phân công. Giữ công việc có trách nhiệm mà không lùi ngày, không tự áp dụng phiếu cũ cho bản mới.

### Bài 4. Thiết kế hồ sơ nhập thay, bàn giao và bất đồng

Báo cáo `BC-TH-04/v1` thuộc BP-A, gắn yêu cầu `YC-TH-04`. Điều phối được theo dõi trạng thái, ghi phiếu phản ánh và chuyển việc đến đầu mối A, không được nhập/sửa, rà soát hoặc chấp thuận báo cáo. Người điều phối nhận một gói trừu tượng từ BP-A rồi nhờ người nhập BP-B “giúp cho kịp”. Chưa có phân công chéo. A và B bất đồng về ai phải xử lý lỗi liên kết yêu cầu dịch vụ; đầu mối phụ trách hành chính của A có thẩm quyền tiếp nhận việc và đề nghị người có quyền phân công. Chưa có quyết định phân xử.

**Đầu ra:** (a) mô tả một phiếu bất đồng có ít nhất tám trường dữ liệu để bàn giao; (b) lập bảng ba vai trò gồm điều phối, người nhập B và đầu mối A, nêu việc mỗi bên được làm ngay và việc phải chờ; (c) viết hai tiêu chí Given–When–Then cho yêu cầu nhập chưa được phân công và cho việc bàn giao. Không quyết định nội dung gói, không giả danh nguồn, không tạo quyền hồi tố.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** dữ kiện chỉ hỗ trợ việc tiếp tục xem xét quyền rà soát A/v3 trong công việc được giao; vẫn phải kiểm tra hiệu lực phân công, đúng phiên bản và trạng thái hành chính tại lúc gửi. Không có căn cứ cho chấp thuận A/v3, rà soát B/v1 hoặc tải B. Bảng cần ghi “chưa đủ căn cứ, không thực hiện” cho ba hành động sau, thay vì tự thêm quyền. Một dòng trạng thái được hiển thị không chứng minh quyền xem gói hoặc tải báo cáo.

**Bài 2:** nghĩa vụ `400.000 + 600.000 = 1.000.000 đồng`; đã thu `400.000 + 250.000 = 650.000 đồng`; còn phải thu `0 + 350.000 = 350.000 đồng`; không có hoàn nên thu ròng `650.000 đồng`. Phát hành v2 không phải chứng từ nhận tiền và không đổi bên chịu nghĩa vụ. Trong dữ kiện không có nghiệp vụ tài chính mới, nên không số nào thay đổi; ghi thêm tiền đã nhận chỉ có căn cứ khi thực sự có khoản thu được xác nhận với chứng từ phù hợp. Đề nghị điều chỉnh chuyển BP-TC/đầu mối tài chính có thẩm quyền xem xét riêng; một phê duyệt điều chỉnh cũng không tự chứng minh tiền đã vào.

**Bài 3:** ba điểm chính là ủy nhiệm hết hiệu lực tại 15:02, đích phiếu không rõ v4/v5, và việc mở v4 không cung cấp căn cứ rà soát v5 vừa tạo. Bản ghi ngoại lệ giữ nguyên 15:02, ghi yêu cầu không được chấp nhận theo ủy nhiệm cũ, không sinh phiếu rà soát thành công; ghi tham chiếu v4 đã mở và v5 đang chờ để đầu mối làm rõ đích. U-DP-03 tiếp tục theo dõi thời hạn và chuyển đến đầu mối có thẩm quyền phân công, nhưng không tự rà soát/cấp quyền. Người mới phải có phân công hợp lệ và thực hiện việc cho phiên bản xác định; không đổi người hoặc lùi ngày trên quyết định chưa hợp lệ.

**Bài 4:** phiếu có thể chứa mã phiếu, BC-TH-04/v1, YC-TH-04 và liên kết đang bị phản ánh, danh tính người đề nghị/người thao tác thực tế, nguồn gói, mốc xảy ra/ghi nhận, căn cứ quyền đã có/còn thiếu, ý kiến A/B, tài liệu tham chiếu được phép dùng, đầu mối A, hạn phản hồi và trạng thái/quyết định tiếp theo. Đây là hơn tám trường có công dụng riêng, không sao chép toàn bộ gói.

| Vai trò | Được làm ngay trong dữ kiện | Phải chờ căn cứ riêng |
|---|---|---|
| Điều phối | Tạo phiếu bất đồng, ghi nguồn đề nghị, chuyển phiếu đến đầu mối A và theo dõi hạn | Nhập/sửa báo cáo, rà soát/chấp thuận hoặc tự cấp quyền |
| Người nhập B | Phản hồi thiếu phân công, cung cấp thông tin hành chính được phép | Nhập thay A khi chưa có phân công chéo hợp lệ |
| Đầu mối A | Nhận trách nhiệm xử lý bất đồng, xác minh hồ sơ được phép, đề nghị phân công đúng thẩm quyền | Kết luận thay nội dung chuyên môn hoặc tự coi bàn giao là hoàn thành rà soát |

Tiêu chí mẫu thứ nhất: **Given** người nhập B chưa có phân công A, **When** đề nghị nhập BC-TH-04/v1, **Then** không ghi thay, ghi nhận lý do thiếu quyền và tuyến nhận việc, không hợp thức hóa hồi tố. Tiêu chí thứ hai: **Given** đầu mối A nhận phiếu có phiên bản và vấn đề chưa giải quyết, **When** xác nhận bàn giao, **Then** cập nhật người chịu trách nhiệm và hạn phản hồi, giữ trạng thái chưa phân xử; không tự đánh dấu đã rà soát/chấp thuận. Nếu đã có thao tác sai, giữ danh tính và sự kiện thực tế để xử lý theo thẩm quyền, không xóa lịch sử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quyền xem không suy ra quyền rà soát hoặc phát hành?
2. Một người có hai vai trò có được tự chấp thuận phiên bản mình đã nhập trong chính sách mẫu không?
3. Tại sao phiếu rà soát phải chỉ phiên bản thay vì chỉ báo cáo logic?
4. Ủy nhiệm còn hiệu lực khi mở màn hình nhưng hết hiệu lực khi gửi quyết định thì xử lý thế nào?
5. Audit và nguồn gốc giúp trả lời những câu hỏi khác nhau nào?
6. Vì sao quản trị tài khoản không tự có quyền chấp thuận báo cáo?
7. Khi hiệu chỉnh một liên kết hành chính sau phát hành, cần giữ những gì?
8. Sự kiện chấp thuận kết quả có tự làm thay đổi bên chịu phí và tiền thu không?

<details>
<summary>Đáp án ngắn</summary>

1. Mỗi hành động có mục đích, đối tượng và căn cứ quyền riêng; có dữ liệu để xem không có nghĩa được quyết định hoặc cung cấp tiếp.
2. Không. Chính sách mẫu tách người nhập và người chấp thuận trên cùng phiên bản; chức danh hay hai vai trò không xóa ràng buộc này.
3. Vì nội dung và metadata có thể thay đổi giữa các phiên bản; cần biết chính xác căn cứ của quyết định.
4. Không nhận hành động mới theo ủy nhiệm đã hết; giữ công việc chờ người được giao hợp lệ, không lùi ngày.
5. Audit tập trung vào sự kiện và truy cập/hành động; nguồn gốc tập trung vào quá trình và các bên tạo nên một phiên bản.
6. Quản trị phân công/quyền là một nhiệm vụ khác với rà soát, chấp thuận và phát hành; cần phân công quyền nghiệp vụ riêng.
7. Bản cũ, người đã thao tác, quyết định cũ, lần phát hành/nhóm nhận, yêu cầu hiệu chỉnh, quan hệ phiên bản và quyết định mới khi có. Giữ các liên kết này để đối chiếu đúng bản đã cung cấp và biết trách nhiệm của từng thay đổi, không để v2 viết lại lịch sử v1.
8. Không. Nghĩa vụ phí, điều chỉnh, khoản đã thu và khoản hoàn cần căn cứ tài chính riêng.

</details>

## Checklist nghiệm thu đặc tả

- [ ] Phân biệt nhập, sửa nháp, rà soát, chấp thuận hành chính, phát hành và xem/tải.
- [ ] Mỗi ô quyền có bộ phận, đối tượng, phiên bản và khoảng hiệu lực.
- [ ] Có quy tắc tách người nhập và người chấp thuận trong chính sách đã chọn.
- [ ] Có người chịu trách nhiệm hiện tại cho công việc chờ và công việc bị trả lại.
- [ ] Nhập thay lưu người thao tác và nguồn riêng, không giả danh.
- [ ] Ủy nhiệm không tự mở sang hành động, bộ phận hoặc thời điểm khác.
- [ ] Quyết định gắn đúng phiên bản; không dùng nhãn “đã duyệt” mơ hồ.
- [ ] Sửa sau phát hành có chuỗi phiên bản và lần phát hành được bảo toàn.
- [ ] Phạm vi người nhận và quyền xem/tải được xét riêng với quyền phát hành.
- [ ] Có đường xử lý bất đồng, thiếu người, hết hạn, yêu cầu lặp và giao thất bại.
- [ ] Nhật ký ghi đủ căn cứ nhưng không sao chép thừa gói dữ liệu nhạy cảm.
- [ ] Nguồn gốc và audit được phân biệt, quyền xem nhật ký cũng được giới hạn.
- [ ] Phí và dòng tiền có hồ sơ, thẩm quyền, chứng từ riêng.
- [ ] Nội dung không chứa quy trình chuyên môn, giá trị/ngưỡng hoặc chỉ dẫn chẩn đoán/điều trị.

## Ghi nhớ

**Kết luận:** thiết kế tốt không hỏi chung “bộ phận nào được duyệt kết quả?”, mà hỏi “cá nhân nào được thực hiện hành động hành chính nào, trên bản nào, trong phạm vi nào, tại thời điểm nào và chịu trách nhiệm dựa trên căn cứ gì?”. Khi trả lời được những câu đó, việc bàn giao, hiệu chỉnh, kiểm tra và đối soát phí mới có thể tách bạch và truy vết.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở để đối chiếu khái niệm. Bài sử dụng bản FHIR R4 `4.0.1` làm mốc tham khảo ổn định, không tuyên bố đây là phiên bản mới nhất. Các ma trận, mã trạng thái, thời hạn, số tiền và quy tắc tách nhiệm vụ trong ví dụ là thiết kế giả lập, **không phải nghĩa vụ pháp lý được suy ra từ FHIR**.

1. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo mô hình báo cáo và các liên kết liên quan; không dùng để suy ai được duyệt trong một tổ chức cụ thể.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, hoạt động, các bên tham gia và việc chỉ rõ phiên bản đích.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo thông tin sự kiện và nhu cầu bảo vệ hồ sơ audit.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html): FHIR không phải giao thức bảo mật; giải pháp triển khai vẫn cần hệ thống quản lý danh tính, kiểm soát truy cập và chính sách áp dụng của riêng mình. Có mô hình trao đổi FHIR không đồng nghĩa đã có phân quyền đúng.
