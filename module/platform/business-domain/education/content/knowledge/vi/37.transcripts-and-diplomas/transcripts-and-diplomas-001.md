# Bảng điểm toàn khóa và nguồn kết quả chính thức

> **Trọng tâm bài học:** Lập bảng điểm từ kết quả có thẩm quyền, đúng chương trình áp dụng và đúng mốc dữ liệu, rồi giải thích được từng dòng cùng mọi tổng số. **Nguyên tắc cốt lõi:** Quyết định hiển thị, chọn để tính điểm và tích lũy tín chỉ phải tách riêng; bản đã cấp giữ nguyên nội dung lịch sử và chỉ được xử lý thay thế theo căn cứ hợp lệ.

## Mục tiêu học tập

- Phân biệt kết quả lần thi, kết quả học phần chính thức, công nhận tín chỉ và bản bảng điểm đã cấp.
- Thiết kế đường truy vết từ từng dòng bảng điểm về lần đăng ký hoặc quyết định công nhận có hiệu lực.
- Tính điểm trung bình và tín chỉ tích lũy khi có học lại, phúc khảo và công nhận không quy đổi điểm.
- Kiểm chứng việc chọn nguồn theo chương trình, khóa, phiên bản chính sách và mốc dữ liệu của bản cấp.
- Xử lý dữ liệu xung đột, nguồn đổi trước duyệt và điều chỉnh sau cấp mà không mất lịch sử hoặc lộ dữ liệu.

## 1. Bài toán nghiệp vụ

Bảng điểm toàn khóa không phải là bản xuất tất cả điểm đang có trong hệ thống. Đây là một cách trình bày có kiểm soát về kết quả học tập của một người học trong một chương trình, được lập từ các kết quả đã có thẩm quyền xác nhận và theo chính sách áp dụng cho đúng đối tượng.

Trong phân tích nghiệp vụ giáo dục, cần trả lời được bốn câu hỏi:

1. **Kết quả nào đủ căn cứ để sử dụng?**
2. **Kết quả nào được tính và kết quả nào chỉ được hiển thị?**
3. **Quy tắc của cơ sở đào tạo, chương trình và khóa nào được áp dụng?**
4. **Bản đã cấp phản ánh dữ liệu ở thời điểm nào, và điều gì xảy ra khi kết quả thay đổi?**

Bài này tập trung vào nguồn kết quả chính thức, cách tổng hợp bảng điểm toàn khóa, xử lý học lại, phúc khảo, công nhận tín chỉ và quản lý phiên bản đã cấp. Không đi lại các kỹ thuật BA cơ bản. Quy trình xét tốt nghiệp và cấp văn bằng là các nghiệp vụ liên quan, nhưng không đồng nhất với việc lập bảng điểm.

> Mọi mã cơ sở, chương trình, chính sách và số liệu dưới đây đều là dữ liệu học tập giả định. Không coi quy tắc minh họa là quy định chung cho các trường hoặc quy định pháp luật hiện hành.

## 2. Phân biệt những đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa trong bài toán bảng điểm | Không được suy diễn |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã, tên, số tín chỉ và phiên bản mô tả | Cùng tên không bảo đảm cùng học phần hoặc tương đương |
| Lớp học phần | Một lần tổ chức giảng dạy học phần cho nhóm người học | Hai lớp cùng học phần không phải hai học phần khác nhau |
| Kỳ học | Khoảng thời gian quản lý việc mở lớp, đăng ký và ghi nhận kết quả | Kết quả được duyệt muộn không tự chuyển sang kỳ học duyệt |
| Lần đăng ký | Việc một người học đăng ký một lớp học phần, có trạng thái và lịch sử riêng | Đăng ký lại không được ghi đè lần đăng ký cũ |
| Lần thi | Một lượt đánh giá thuộc lần đăng ký, ví dụ thi chính hoặc thi lại theo quy định | Một lần thi không mặc nhiên tương đương một lần học lại |
| Kết quả học phần chính thức | Kết quả có hiệu lực của một lần đăng ký, sau quá trình xác định và phê duyệt kết quả | Điểm mới nhập hoặc điểm một lần thi chưa chắc là điểm học phần |
| Quyết định công nhận tín chỉ | Căn cứ chấp nhận kết quả từ nguồn khác vào chương trình đang theo học | Bản sao bảng điểm từ nơi khác chưa đủ để tự cộng tín chỉ |
| Bảng điểm toàn khóa | Bản tổng hợp kết quả của một người học trong phạm vi chương trình được xác định | Không phải mọi điểm của người học ở mọi chương trình |
| Văn bằng | Kết quả của quy trình công nhận tốt nghiệp và cấp văn bằng | Có đủ điểm hiển thị không có nghĩa đã được cấp bằng |

Một người học có thể đồng thời theo hai chương trình, chuyển ngành, bảo lưu hoặc học chương trình thứ hai. Vì vậy, khóa tra cứu bảng điểm không nên chỉ là mã người học. Cần xác định tối thiểu **người học + cơ sở đào tạo + hồ sơ theo học chương trình**.

### Ví dụ về chuỗi truy vết

Người học SV025 có hai lần đăng ký học phần C12:

- DK101 thuộc lớp C12-A, kỳ HK1, có kết quả học phần chính thức không đạt.
- DK207 thuộc lớp C12-B, kỳ HK2, là lần học lại và có kết quả chính thức đạt.
- DK207 có thể có nhiều lần đánh giá hoặc lần thi; kết quả dùng trên bảng điểm phải do quy trình kết quả học phần xác định, không phải do báo cáo tự chọn điểm thi cao nhất.

Chuỗi truy vết cần giữ:

```text
Hồ sơ theo học chương trình
  -> Chương trình áp dụng cho khóa
  -> Yêu cầu/học phần trong chương trình
  -> Lần đăng ký -> Lớp học phần -> Kỳ học
  -> Các kết quả đánh giá/lần thi liên quan
  -> Kết quả học phần được duyệt và còn hiệu lực
  -> Quy tắc chọn kết quả để tính
  -> Dòng bảng điểm -> Phiên bản bảng điểm đã cấp
```

Nhánh công nhận tín chỉ có thể không có lớp học phần và lần đăng ký tại cơ sở hiện tại. Khi đó, đường truy vết đi qua hồ sơ nguồn và quyết định công nhận, không tạo một lớp hoặc một lần thi giả để lấp chỗ trống.

## 3. “Nguồn kết quả chính thức” nghĩa là gì?

Một nguồn đủ thẩm quyền không có nghĩa mọi bản ghi trong nguồn đó đều chính thức. Ví dụ, hệ thống quản lý điểm có cả điểm nháp, điểm đã công bố và điểm đã được duyệt. Tính chính thức là thuộc tính của **kết quả cùng căn cứ phê duyệt và hiệu lực**, không chỉ là tên hệ thống cung cấp dữ liệu.

### 3.1. Bốn điều kiện cần xác định

Một kết quả được đưa vào tập dữ liệu chính thức khi đáp ứng các điều kiện theo chính sách áp dụng:

- **Đúng đối tượng:** thuộc đúng người học, lần đăng ký hoặc quyết định công nhận và chương trình liên quan.
- **Đủ trạng thái:** đã đạt trạng thái được phép dùng cho loại bảng điểm đang lập.
- **Đúng thẩm quyền:** có căn cứ duyệt bởi vai trò hoặc quy trình được cơ sở đào tạo cho phép.
- **Còn hiệu lực:** chưa bị thay thế, hủy hoặc thu hồi tại mốc dữ liệu của bản tổng hợp.

Cần làm rõ trạng thái “công bố điểm” của từng cơ sở. Có nơi đây là kết quả chính thức; có nơi chỉ là bước trước phê duyệt. Không mã hóa mặc định “đã công bố = được đưa lên bảng điểm có xác thực”.

### 3.2. Nguồn có thẩm quyền theo loại dữ liệu

| Dữ liệu cần dùng | Nguồn có thẩm quyền cần thống nhất | Căn cứ cần truy vết |
|---|---|---|
| Nhân thân, mã người học, thông tin chương trình theo học | Hồ sơ người học và hồ sơ theo học đã được xác nhận | Mã hồ sơ, lịch sử sửa, thời điểm có hiệu lực |
| Chương trình áp dụng cho khóa | Hồ sơ chương trình và quyết định áp dụng | Phiên bản chương trình, khóa áp dụng, quyết định chuyển đổi nếu có |
| Mã, tên, tín chỉ học phần | Danh mục học phần và phiên bản áp dụng cho kết quả | Phiên bản học phần, căn cứ thay thế hoặc tương đương |
| Kỳ học, lớp và lần đăng ký | Hồ sơ tổ chức đào tạo và đăng ký | Mã lần đăng ký, trạng thái được tiếp nhận, kỳ học gốc |
| Điểm học phần chính thức | Sổ kết quả hoặc tập kết quả được duyệt | Mã kết quả, phiên bản, quyết định/đợt duyệt, hiệu lực |
| Kết quả sau phúc khảo | Kết quả điều chỉnh đã được duyệt | Liên kết kết quả bị thay thế, căn cứ phúc khảo, ngày duyệt |
| Tín chỉ được công nhận | Quyết định công nhận tín chỉ đã được duyệt | Hồ sơ nguồn, học phần đích, số tín chỉ, cách tính điểm |
| Điểm trung bình, tín chỉ tích lũy | Dữ liệu suy ra từ các nguồn trên | Tập kết quả đầu vào và phiên bản quy tắc tính |
| Tình trạng tốt nghiệp | Quyết định công nhận tốt nghiệp theo quy trình riêng | Số quyết định, phạm vi, hiệu lực |
| Thông tin văn bằng | Hồ sơ cấp văn bằng | Mã văn bằng và trạng thái cấp, thay thế hoặc thu hồi |

Không tự lấy giá trị “mới nhất” từ hai hệ thống để hòa trộn. Nếu sổ kết quả chính thức ghi 2,5 nhưng cổng sinh viên hiển thị 3,0 do đang cập nhật phúc khảo, cần tìm căn cứ duyệt và phiên bản có hiệu lực. Thời gian đồng bộ muộn hơn không chứng minh dữ liệu đúng hơn.

### 3.3. Nguồn tính toán và nguồn trình bày

Bảng dữ liệu phục vụ báo cáo có thể được sao chép từ nhiều hệ thống để tra cứu nhanh. Bảng đó là **nguồn đọc phục vụ tổng hợp**, không tự trở thành nơi có quyền sửa kết quả học tập.

Nguyên tắc nghiệp vụ:

- Sửa điểm tại quy trình kết quả, sau đó tổng hợp lại.
- Sửa nhân thân tại hồ sơ có thẩm quyền, sau đó cấp lại theo quy trình.
- Sửa công nhận tín chỉ tại quyết định và quan hệ công nhận.
- Không sửa trực tiếp một dòng PDF hoặc ô dữ liệu báo cáo rồi coi đó là kết quả chính thức mới.

Nếu trường phải chuyển dữ liệu lịch sử từ hệ thống cũ, cần có cơ chế xác nhận dữ liệu chuyển đổi: nguồn hồ sơ gốc, người đối chiếu, quyết định chấp nhận và phạm vi còn thiếu. “Được nhập bằng tệp” không đồng nghĩa “đã được xác nhận”.

## 4. Vòng đời kết quả và vòng đời bảng điểm là hai việc khác nhau

### 4.1. Vòng đời kết quả học phần

Một mô hình trạng thái minh họa:

```text
NHÁP -> CHỜ_DUYỆT -> CHÍNH_THỨC
                         |
                         +-> BỊ_THAY_THẾ bởi kết quả điều chỉnh
                         +-> BỊ_HỦY theo quyết định có thẩm quyền
```

Điểm đang phúc khảo không nhất thiết làm kết quả chính thức hiện hành mất hiệu lực. Cơ sở đào tạo phải quy định rõ:

- Giữ kết quả cũ đến khi có quyết định điều chỉnh; hay
- Tạm dừng sử dụng kết quả trong một số nghiệp vụ cụ thể.

Không để người lập báo cáo tự chọn một trong hai cách. Cũng không tự dùng điểm phúc khảo đang nháp.

Nếu kết quả cũ đã bị hủy mà chưa có kết quả thay thế, không tự phục hồi nó chỉ vì cần đủ dữ liệu tính điểm trung bình. Phải biểu diễn tình trạng thiếu kết quả có hiệu lực và xử lý theo quy trình ngoại lệ.

### 4.2. Vòng đời bảng điểm

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và quyền nhận bảng điểm"] --> B["Xác định hồ sơ chương trình, chính sách và mốc chốt"]
    B --> C["Thu thập kết quả và quyết định có thẩm quyền"]
    C --> D{"Nguồn đủ căn cứ và không xung đột?"}
    D -->|Chưa đủ| E["Đối soát, giữ vấn đề và chủ xử lý"]
    E -->|Đã xác minh| C
    D -->|Đã đủ| F["Chọn riêng dòng hiển thị, điểm tính và tín chỉ"]
    F --> G["Tính tổng, đối chiếu và cố định bản dữ liệu"]
    G --> H["Phê duyệt đúng bản cố định"]
    H --> I{"Nguồn và phạm vi vẫn đúng bản đã duyệt?"}
    I -->|Đã đổi| G
    I -->|Còn đúng| J["Cấp bảng điểm, ghi mã cấp và bản dữ liệu"]
    J --> K["Theo dõi điều chỉnh và các bản đã cấp bị ảnh hưởng"]
    K -->|Có căn cứ xử lý| L["Lập bản mới hoặc hồ sơ thay thế theo thẩm quyền"]
    L --> B
```

Tùy cơ sở, một số bước có thể gộp hoặc được thực hiện tự động. Tuy nhiên, cần phân biệt:

- **Bản xem trên cổng:** có thể cập nhật theo kết quả mới, phải ghi rõ tính chất.
- **Bảng điểm có xác thực đã cấp:** gắn với một bản dữ liệu cố định, thông tin cấp và cơ chế kiểm tra tính hợp lệ.
- **Bản phục vụ xét tốt nghiệp:** có thể thêm thông tin kiểm tra điều kiện, nhưng không tự thay cho bảng điểm cấp cho người học.

Khi dữ liệu thay đổi sau lúc cấp, bảng điểm cũ không nên bị thay nội dung âm thầm. Cần quyết định có phải cấp phiên bản thay thế hay không và lưu quan hệ giữa các bản. Trạng thái bản cũ là “đã được thay thế” hay “bị thu hồi” phải theo căn cứ thực tế, không dùng hai khái niệm này thay nhau.

Một bản sao bổ sung của cùng bảng điểm không nhất thiết là một phiên bản kết quả mới. Cần phân biệt **phiên bản dữ liệu học tập**, **lần cấp** và **bản sao được giao cho người nhận**.

## 5. Dữ liệu phải giữ để giải thích được bảng điểm

### 5.1. Kết quả nguồn

| Nhóm dữ liệu | Các trường hoặc quan hệ cần có |
|---|---|
| Định danh | Mã kết quả, mã người học, hồ sơ theo học chương trình, cơ sở đào tạo |
| Hoạt động học | Mã học phần và phiên bản, lần đăng ký, lớp học phần, kỳ học |
| Giá trị kết quả | Điểm gốc, thang điểm, điểm quy đổi, trạng thái đạt/không đạt/chưa hoàn tất |
| Căn cứ | Đợt/quyết định duyệt, người hoặc vai trò duyệt, thời điểm duyệt |
| Hiệu lực | Phiên bản kết quả, kết quả bị thay thế, trạng thái hiệu lực |
| Thời gian | Kỳ học phát sinh, ngày kết quả có hiệu lực, thời điểm hệ thống ghi nhận |
| Công nhận | Mã quyết định, nguồn ngoài trường, học phần đích, số tín chỉ được công nhận |
| Quy tắc | Chính sách áp dụng và căn cứ ngoại lệ nếu có |

Ngày học, ngày duyệt, ngày hiệu lực và ngày hệ thống tiếp nhận có thể khác nhau. Giữ tách các mốc này để giải thích được trường hợp một kết quả của kỳ cũ được xác nhận sau ngày lập bảng điểm.

Không dùng tên học phần hoặc tên người học làm khóa nối dữ liệu. Tên có thể thay đổi hoặc trùng; mã và phiên bản mới là căn cứ liên kết.

### 5.2. Mỗi dòng bảng điểm cần hai quyết định riêng

1. **Có hiển thị không?**
2. **Có tham gia phép tính nào không?**

Ví dụ, lần học không đạt có thể vẫn hiển thị để phản ánh lịch sử, nhưng không được chọn vào công thức điểm trung bình theo chính sách minh họa của bài. Tín chỉ được công nhận có thể tham gia tổng tín chỉ tích lũy nhưng không tham gia điểm trung bình.

Nên lưu căn cứ lựa chọn, thay vì chỉ lưu một cờ chung “được tính”:

- Được tính vào điểm trung bình toàn khóa.
- Được tính vào tín chỉ tích lũy.
- Được phân bổ vào nhóm yêu cầu nào của chương trình.
- Được hiển thị dưới hình thức nào.
- Không được tính vì bị thay thế, trùng tín chỉ, chưa đủ trạng thái hoặc ngoài phạm vi.

### 5.3. Bản dữ liệu cố định khi cấp

Mỗi phiên bản bảng điểm cần truy lại được:

- Người học và hồ sơ theo học nào.
- Phiên bản chương trình áp dụng cho khóa.
- Phiên bản chính sách bảng điểm, cách tính và làm tròn.
- Mốc chốt dữ liệu và các mã/phiên bản kết quả thực tế đã sử dụng.
- Danh sách kết quả bị loại khỏi phép tính và lý do.
- Tên học phần, tín chỉ, điểm và tổng hợp đã hiển thị.
- Người/quy trình phê duyệt cấp, thời điểm cấp và trạng thái hiệu lực của bản cấp.

Chỉ lưu ngày chốt là chưa đủ. Nếu dữ liệu nguồn được sửa sau đó mà không lưu các phiên bản đầu vào, việc chạy lại theo cùng một ngày có thể cho kết quả khác. Hệ thống cần lưu bản dữ liệu đã dùng hoặc tập tham chiếu phiên bản bất biến đủ để tái hiện bản đã cấp.

## 6. Chính sách phải có phạm vi và phiên bản rõ ràng

Bộ quy tắc cần được gắn với cơ sở đào tạo và xác định cách áp dụng cho từng hồ sơ theo học. Không chỉ có một cấu hình “GPA của hệ thống”.

| Câu hỏi nghiệp vụ | Nội dung phải chốt |
|---|---|
| Phạm vi chương trình | Khóa nào theo phiên bản chương trình nào? Chuyển ngành hoặc chuyển khóa xử lý ra sao? |
| Phạm vi học phần | Học phần ngoài chương trình có hiển thị hoặc tham gia điểm trung bình không? |
| Học lại/cải thiện | Chọn lần đầu, lần gần nhất, lần cao nhất hay quy tắc khác? Những lần nào đủ điều kiện so sánh? |
| Thi lại | Kết quả thi lại được hợp nhất thành kết quả lần đăng ký theo quy tắc nào? |
| Phúc khảo | Khi đang chờ xử lý, dùng kết quả hiện hành hay tạm dừng nghiệp vụ nào? |
| Công nhận tín chỉ | Có quy đổi điểm không? Tính tín chỉ, điểm trung bình và nhóm yêu cầu thế nào? |
| Chưa hoàn tất/rút học | Hiển thị ký hiệu nào? Có tham gia mẫu số điểm trung bình không? |
| Tương đương/thay thế | Điều kiện nào cho phép đáp ứng yêu cầu của chương trình? Chống cộng trùng thế nào? |
| Làm tròn | Làm tròn ở khâu nào, bao nhiêu chữ số và theo phương pháp nào? |
| Nội dung bản cấp | Hiển thị tất cả lần học hay chỉ một số lần? Có giải thích ký hiệu không? |
| Điều chỉnh hồi tố | Chính sách mới tác động đến kết quả cũ hay chỉ hồ sơ/phát sinh mới? |

Khi nhiều quy định cùng liên quan, cần một cơ chế xác định bộ quy tắc thực sự áp dụng, bao gồm điều khoản chuyển tiếp và quyết định cá biệt. Không suy luận rằng văn bản có ngày ban hành mới hơn luôn được áp dụng cho mọi khóa.

Thay đổi chương trình không được tự xóa lịch sử học. Phải có căn cứ chuyển đổi từ yêu cầu của chương trình cũ sang yêu cầu của chương trình mới và giữ được liên kết đó khi tổng hợp.

## 7. Sản phẩm mẫu: chốt bảng điểm cho một hồ sơ theo học

### 7.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo **CS-GD01** đang lập bảng điểm cho **SV025**, hồ sơ theo học **HS-CNTT-025**, khóa **K2025**.

- Chương trình áp dụng: **CT-CNTT-2025, phiên bản 2**.
- Chính sách tổng hợp: **CS-GD01/BD-2025.1, phiên bản 1**, được giả định áp dụng cho hồ sơ này.
- Mốc chốt C1: **30/06/2026 lúc 17:00, UTC+07:00**.
- Chỉ dùng kết quả chính thức đã được duyệt và được hệ thống ghi nhận trước hoặc tại C1.
- Với một học phần được học lại, chính sách chọn **kết quả chính thức có điểm hệ 4 cao nhất trong các lần đủ điều kiện** để tính điểm trung bình. Nếu bằng điểm, chọn lần được xác định theo thứ tự kỳ học của cơ sở; vẫn chỉ tính một lần.
- Hiển thị tất cả lần đăng ký đã có kết quả chính thức, có đánh dấu lần được chọn để tính.
- Tín chỉ đạt của cùng học phần chỉ được tích lũy một lần.
- Tín chỉ được công nhận chỉ cộng vào tín chỉ tích lũy, không tham gia điểm trung bình.
- Trong ví dụ, điểm chính thức từ 1,0/4 trở lên được coi là đạt.
- Không làm tròn tích trung gian; kết quả điểm trung bình cuối cùng làm tròn nửa lên đến hai chữ số thập phân.
- Hồ sơ phúc khảo đang mở không làm mất hiệu lực của kết quả đã duyệt trước đó.
- Tổng yêu cầu của chương trình minh họa là 16 tín chỉ, đồng thời phải thỏa các nhóm yêu cầu được quy định; không chỉ kiểm tra tổng số.

Đây là quy tắc phục vụ bài học, không phải mặc định cho mọi cơ sở đào tạo.

### 7.2. Dữ liệu tại C1

| Học phần | Tín chỉ | Nguồn/lần đăng ký | Kỳ | Kết quả hệ 4 | Trạng thái tại C1 |
|---|---:|---|---|---:|---|
| C11 | 3 | DK100 | HK1 | 3,0 | Chính thức, đạt |
| C12 | 2 | DK101 | HK1 | 0,0 | Chính thức, không đạt |
| C12 | 2 | DK207 | HK2 | 2,5 | Chính thức, đạt; lần học lại |
| C13 | 3 | DK208 | HK2 | 2,0 | Chính thức, đạt; đang có yêu cầu phúc khảo |
| C14 | 4 | QD-CN-09 | Công nhận | Không quy đổi điểm | Công nhận chính thức, ánh xạ vào yêu cầu C14 |
| C15 | 3 | DK209 | HK2 | 3,5 | Điểm nháp, chưa được duyệt |
| C16 | 1 | Chưa đăng ký | Chưa phát sinh | Chưa có | Chưa có kết quả |

Giả định các bản ghi chính thức trong bảng đã có đầy đủ căn cứ duyệt trước C1, không có quyết định hủy hoặc thay thế khác.

### 7.3. Kết quả tổng hợp tại C1

Các kết quả được chọn vào điểm trung bình:

- C11: 3 × 3,0 = 9,0.
- C12: chọn DK207; 2 × 2,5 = 5,0.
- C13: dùng kết quả chính thức 2,0; 3 × 2,0 = 6,0.

```text
Tổng điểm có trọng số = 9,0 + 5,0 + 6,0 = 20,0
Tổng tín chỉ tham gia điểm trung bình = 3 + 2 + 3 = 8
Điểm trung bình = 20,0 / 8 = 2,50

Tín chỉ tích lũy = C11(3) + C12(2) + C13(3) + C14(4) = 12
```

Các điểm cần giải thích:

- DK101 vẫn hiển thị theo chính sách, nhưng không được chọn vào phép tính điểm trung bình và không làm tăng tín chỉ tích lũy.
- QD-CN-09 làm tăng tín chỉ tích lũy, không làm tăng mẫu số điểm trung bình.
- C15 chưa được đưa vào tập kết quả chính thức, dù điểm nháp có vẻ hợp lệ.
- C13 không dùng điểm phúc khảo dự kiến. Đang có yêu cầu phúc khảo không phải đã có kết quả điều chỉnh.
- Không kết luận đủ điều kiện tốt nghiệp: hồ sơ mới tích lũy 12/16 tín chỉ và còn phải kiểm tra các nhóm yêu cầu cùng các điều kiện khác của chương trình.

Nếu bảng điểm có cột tín chỉ cho tất cả các lần học, cộng thẳng cột đó có thể cho số khác 12. Cần ghi nhãn rõ tổng tín chỉ tích lũy và giải thích cách chọn lần học, không làm cho người đọc hiểu rằng mọi dòng đều được cộng.

### 7.4. Phúc khảo được duyệt sau C1

Giả sử ngày 03/07/2026, quyết định PK-07 thay thế kết quả C13 từ 2,0 thành 3,0; quyết định không yêu cầu áp dụng hiệu lực lùi trước C1.

Khi lập bản dữ liệu mới sau quyết định:

```text
Tổng điểm có trọng số mới = 9,0 + 5,0 + (3 × 3,0) = 23,0
Mẫu số vẫn là 8 tín chỉ
Điểm trung bình mới = 23,0 / 8 = 2,875 -> 2,88
Tín chỉ tích lũy vẫn là 12
```

Bản đã cấp theo C1 phải tái hiện được 2,50. Nếu cơ sở quyết định cấp bảng điểm thay thế, bản mới phản ánh 2,88 và liên kết đến bản trước. Không cập nhật âm thầm tệp đã cấp.

Nếu một quyết định thực tế có hiệu lực hồi tố, đó là nhánh xử lý khác: cần ghi nhận căn cứ hồi tố, đánh giá ảnh hưởng đến các bản đã cấp và quyết định có thẩm quyền về việc thay thế. Không dùng ví dụ trên để bỏ qua trường hợp đó.

### 7.5. Sản phẩm đầu ra và lý do thiết kế

Để kiểm chứng đầu-cuối, giả định yêu cầu YCB-025-C1 xin bản có xác thực cho chính SV025 đã được kiểm tra quyền nhận, dữ liệu tại C1 đã được đối soát và người có thẩm quyền duyệt cấp. Bộ phận cấp dùng bản dữ liệu cố định SNAP-C1 để lập B1; không đọc lại điểm mới khi xuất tệp. Các mã bản dưới đây phục vụ tình huống học tập, không phải số văn bản thật.

**Phần định danh và tổng hợp của B1:**

| Thành phần | Nội dung phải có trong đầu ra |
|---|---|
| Phạm vi | CS-GD01; SV025; HS-CNTT-025; K2025; CT-CNTT-2025 phiên bản 2 |
| Chính sách và mốc | CS-GD01/BD-2025.1 phiên bản 1; C1 = 30/06/2026 17:00 UTC+07:00 |
| Bản nguồn và cấp | YCB-025-C1; SNAP-C1; mã bản B1; căn cứ duyệt và thời điểm cấp thực tế được lưu theo lần cấp |
| Điểm trung bình | 20,0 / 8 = 2,50 theo thang hệ 4 và quy tắc làm tròn đã cho |
| Tín chỉ tích lũy | 12; gồm 8 tín chỉ kết quả tại cơ sở và 4 tín chỉ công nhận không quy đổi điểm |
| Chú giải | “Được chọn GPA” chỉ việc tham gia điểm trung bình; “CN” là công nhận không quy đổi điểm; các lần học không được chọn vẫn phản ánh lịch sử theo chính sách |
| Phạm vi kết luận | Phản ánh kết quả đến C1; chưa đủ 16 tín chỉ của bộ minh họa, không phải quyết định công nhận tốt nghiệp |

**Danh sách dòng và căn cứ tính của B1:**

| Học phần / nguồn | Tín chỉ của dòng | Điểm / ký hiệu | Được chọn GPA | Đóng góp tín chỉ tích lũy | Căn cứ |
|---|---:|---|---|---:|---|
| C11 / DK100 / HK1 | 3 | 3,0 | Có | 3 | Kết quả chính thức của DK100 tại SNAP-C1 |
| C12 / DK101 / HK1 | 2 | 0,0 | Không | 0 | Lần không đạt, vẫn hiển thị; DK207 được chọn |
| C12 / DK207 / HK2 | 2 | 2,5 | Có | 2 | Lần học lại chính thức có điểm cao hơn, tính một lần |
| C13 / DK208 / HK2 | 3 | 2,0 | Có | 3 | Kết quả hiện hành; phúc khảo chưa thay thế tại C1 |
| C14 / QD-CN-09 | 4 | CN | Không | 4 | Quyết định công nhận còn hiệu lực, ánh xạ đúng C14 |

C15 không có dòng kết quả chính thức vì còn nháp; C16 chưa phát sinh kết quả nên không tạo điểm 0 giả. Danh sách nguồn và lý do loại C15/C16 được giữ trong hồ sơ đối soát, không đưa toàn bộ hồ sơ phúc khảo nội bộ vào bản giao người nhận. Tổng các ô “tín chỉ của dòng” là 14 do có lịch sử học lại; con số đó không được gắn nhãn tín chỉ tích lũy 12.

**Ba lựa chọn thiết kế có chủ đích:**

1. **Giữ từng lần học khi hiển thị nhưng chọn riêng phép tính.** B1 giải thích được DK101 và DK207 cùng xuất hiện mà C12 chỉ đóng góp một lần; xóa DK101 để làm tổng cột bằng 12 sẽ làm mất lịch sử.
2. **Tách công nhận tín chỉ khỏi mẫu số GPA.** QD-CN-09 đóng góp 4 vào tích lũy nhưng không có điểm quy đổi, nên mẫu số vẫn là 8. Quyết định này ngăn phép tính sai 20/12.
3. **Cấp theo SNAP-C1 đã được duyệt.** Có thể tái hiện B1 sau PK-07 mà không hỏi dữ liệu đang hiển thị trên cổng. Bản cấp mới cần căn cứ và quan hệ với B1, không được làm B1 âm thầm đổi thành 2,88.

**Nhánh ngoại lệ.** Nếu PK-07 xuất hiện trước khi hoàn tất cấp nhưng sau lần duyệt SNAP-C1, bộ phận cấp áp dụng đúng lựa chọn đã quy định: vẫn cấp theo SNAP-C1 nếu được phép, hoặc dừng để tổng hợp và duyệt bản mới; không ghép điểm 3,0 vào bản đã duyệt 2,0. Nếu PK-07 đến sau B1 như mục 7.4, lập bản sau điều chỉnh với tổng 23,0, mẫu số 8, GPA 2,88 và tích lũy 12; thẩm quyền quyết định việc thay thế, còn nội dung B1 tại C1 vẫn giữ nguyên.

## 8. Kiểm chứng kết quả bằng chương trình áp dụng cho từng khóa

Bảng điểm nằm ở cuối nhiều luồng nghiệp vụ. Phân tích nguồn kết quả cần truy lại được các điều kiện phát sinh, nhưng không biến báo cáo thành một hệ thống tự ý xét lại mọi quyết định học vụ.

Dùng chương trình **CT-CNTT-2025 phiên bản 2** của hồ sơ HS-CNTT-025 để đặt các câu hỏi sau:

| Tình huống | Kiểm chứng cần có | Ảnh hưởng đến nguồn bảng điểm |
|---|---|---|
| Điều kiện tiên quyết | Tại thời điểm đăng ký, kết quả hoặc quyết định miễn điều kiện nào cho phép SV025 đăng ký? | Giữ căn cứ hợp lệ của lần đăng ký; không dùng điểm có sau để giả lập rằng điều kiện đã đạt trước |
| Trùng lịch | Lớp học phần có xung đột lịch theo quy tắc của CS-GD01 không? Có ngoại lệ đã duyệt không? | Truy vết quyết định tiếp nhận; không tự hủy điểm chính thức chỉ bằng một cảnh báo lịch hiện tại |
| Tranh suất cuối | Với hai yêu cầu tranh cùng một suất, lần đăng ký nào thực sự được tiếp nhận? | Kết quả phải gắn với lần đăng ký được chấp nhận hoặc căn cứ hợp lệ khác, không gắn với yêu cầu thất bại |
| Danh sách chờ | Người học mới ở danh sách chờ hay đã được chuyển thành đăng ký chính thức? | Không sinh dòng kết quả chỉ từ trạng thái chờ; cần lịch sử chuyển và mã lần đăng ký thực |
| Học lại | Hai lần đăng ký có cùng học phần hay thuộc quan hệ tương đương được phép? | Chọn kết quả theo chính sách; chống tính tín chỉ hai lần |
| Phúc khảo | Có quyết định kết quả mới hay chỉ có yêu cầu đang xử lý? | Chỉ thay nguồn tính khi kết quả điều chỉnh có đủ hiệu lực theo chính sách |
| Công nhận tín chỉ | Quyết định công nhận ánh xạ vào yêu cầu nào của phiên bản chương trình áp dụng? | Không chỉ cộng tín chỉ nguồn; phải xét số được chấp nhận và quan hệ với yêu cầu đích |

Ví dụ, nếu DK207 từng ở danh sách chờ, việc chuyển sang trạng thái được tiếp nhận phải có căn cứ. Một lỗi đồng bộ khiến trạng thái hiện tại quay về “chờ” không phải lý do đủ để âm thầm xóa kết quả chính thức đã được duyệt. Cần mở ngoại lệ đối soát giữa đăng ký và kết quả, xác minh nguồn có thẩm quyền rồi xử lý tại đúng quy trình.

Đối với công nhận tín chỉ, nếu SV025 đã học C14 tại CS-GD01 và đồng thời có QD-CN-09 cho cùng yêu cầu C14, phải xác định cách xử lý chồng lấn. Không được cộng cả hai nguồn vào tích lũy chỉ vì hai bản ghi có mã khác nhau. Cũng không mặc định một học phần nguồn được dùng cho hai yêu cầu đích; cần căn cứ cho cách phân bổ trong chương trình áp dụng.

## 9. Quy trình lập và cấp bảng điểm

### Bước 1: Xác định phạm vi yêu cầu

Làm rõ:

- Người học và hồ sơ theo học chương trình.
- Toàn bộ thời gian theo học đến mốc nào.
- Loại bản: xem tham khảo, bản có xác thực, bản dịch hoặc bản phục vụ nội bộ.
- Ngôn ngữ, thang điểm và phần giải thích ký hiệu cần thể hiện.
- Chủ thể yêu cầu và quyền nhận dữ liệu.

“Bảng điểm toàn khóa” không được hiểu là chỉ dành cho người đã tốt nghiệp nếu cơ sở cho phép cấp cho người đang học. Cần ghi rõ bản phản ánh kết quả đến mốc chốt nào và tình trạng theo học tương ứng.

### Bước 2: Xác định chương trình và chính sách

Lấy chương trình áp dụng cho khóa cùng các quyết định chuyển chương trình hoặc ngoại lệ có liên quan. Chốt bộ chính sách dùng để chọn kết quả, quy đổi, cộng tín chỉ và làm tròn.

Không tự đổi sang chương trình mới nhất trong danh mục.

### Bước 3: Thu thập nguồn và đối soát

Tạo tập kết quả đủ điều kiện theo mốc chốt. Kiểm tra:

- Định danh và phạm vi hồ sơ theo học.
- Hiệu lực kết quả, quyết định công nhận và quyết định điều chỉnh.
- Bản ghi thiếu, trùng hoặc xung đột giữa các nguồn.
- Tín chỉ và thang điểm phù hợp phiên bản áp dụng.
- Quan hệ giữa học phần cũ, học phần thay thế và yêu cầu chương trình.

Bản ghi không rõ nguồn không được tự nâng thành chính thức. Ngoại lệ phải có người hoặc quy trình chịu trách nhiệm xử lý.

### Bước 4: Chọn kết quả và tính tổng hợp

Thực hiện riêng:

1. Xác định các dòng được hiển thị.
2. Chọn các kết quả tham gia điểm trung bình.
3. Tính tín chỉ tích lũy không trùng.
4. Phân bổ kết quả vào yêu cầu của chương trình.
5. Tính và làm tròn các chỉ số theo đúng chính sách.

Giữ các tổng riêng biệt: tín chỉ đã đăng ký, tín chỉ tham gia điểm trung bình, tín chỉ tích lũy và tín chỉ đáp ứng yêu cầu. Chúng có thể khác nhau.

### Bước 5: Chốt dữ liệu, duyệt và cấp

Bản cần được duyệt phải là đúng bản đã tổng hợp. Nếu dữ liệu nguồn thay đổi giữa bước tính và bước duyệt, hệ thống phải:

- Tiếp tục dùng bản dữ liệu cố định đã chốt, nếu quy trình cho phép; hoặc
- Yêu cầu tổng hợp và duyệt lại.

Không để người duyệt nhìn một bản nhưng hệ thống xuất tệp từ dữ liệu mới khác.

Cơ chế cấp phải tránh tạo hai mã cấp do bấm lại hoặc gửi lại cùng yêu cầu. Cần phân biệt một yêu cầu bị gửi lặp với một yêu cầu cấp thêm có chủ đích.

### Bước 6: Theo dõi thay đổi sau cấp

Kết quả điều chỉnh, thu hồi công nhận tín chỉ hoặc sửa nhân thân có thể ảnh hưởng bảng điểm đã cấp. Hệ thống nên xác định các bản liên quan để người có thẩm quyền quyết định xử lý.

Việc thông báo hay gửi bản thay thế đến người nhận bên ngoài phải theo phạm vi được phép và quy trình của cơ sở; phát hiện thay đổi không đồng nghĩa được quyền tự gửi toàn bộ dữ liệu học tập cho mọi nơi từng nhận bản cũ.

## 10. Các ngoại lệ phải đưa vào yêu cầu nghiệp vụ

| Ngoại lệ | Hành vi cần quy định |
|---|---|
| Có điểm nhưng thiếu căn cứ duyệt | Không đưa vào tập kết quả chính thức; chuyển đối soát |
| Kết quả chính thức thiếu mã lần đăng ký | Xác định đây là dữ liệu lịch sử hợp lệ hay lỗi liên kết; không bịa mã đăng ký |
| Kết quả bị hủy, chưa có bản thay thế | Biểu diễn đúng tình trạng thiếu kết quả; không tự quay về bản đã hết hiệu lực |
| Điểm không có cùng thang đo | Chỉ quy đổi khi có bảng quy đổi và phiên bản được phép |
| Kỳ học nguồn đã đóng | Kết quả điều chỉnh vẫn gắn kỳ học gốc, giữ riêng ngày điều chỉnh |
| Học phần đổi tên hoặc đổi tín chỉ | Dùng phiên bản và căn cứ áp dụng; không thay hàng loạt lịch sử theo danh mục hiện tại |
| Một kết quả bị gửi lặp từ nguồn | Nhận diện theo mã kết quả và phiên bản; không sinh hai dòng hoặc cộng hai lần |
| Hai kết quả điều chỉnh cùng nhắm một bản cũ | Phát hiện xung đột hiệu lực; không tự chọn theo thời gian nhận cuối |
| Kết quả ngoài chương trình | Xác định hiển thị và tham gia phép tính theo chính sách riêng |
| Không có tín chỉ nào tham gia điểm trung bình | Hiển thị “chưa có dữ liệu tính” hoặc ký hiệu được quy định; không chia cho 0 và không tự ghi 0,00 |
| Công nhận một phần tín chỉ nguồn | Dùng số tín chỉ được quyết định chấp nhận, không sao nguyên số của nơi cấp |
| Thay đổi người học do ghép nhầm hồ sơ | Sửa quan hệ nguồn theo quy trình, đánh giá mọi bản đã cấp bị ảnh hưởng |
| Chuyển ngành hoặc chuyển chương trình | Giữ kết quả gốc, bổ sung ánh xạ được duyệt vào chương trình đích |
| Nợ học phí hoặc có hạn chế hành chính | Tách điều kiện được cấp bản khỏi nội dung kết quả; không tự sửa hoặc giấu điểm để biểu diễn hạn chế |

Các hạn chế hành chính, thời hạn lưu trữ, hình thức xác thực và quyền nhận bảng điểm phải được xác định cho từng cơ sở theo chính sách và nghĩa vụ áp dụng. Bài học không đặt một quy tắc chung như “nợ phí thì không được nhận bảng điểm”.

## 11. Đối soát, bảo mật và kiểm tra bản đã cấp

### 11.1. Đối soát nghiệp vụ

Một bộ đối soát tối thiểu nên trả lời:

- Mỗi dòng chính thức có truy về được kết quả hoặc quyết định công nhận không?
- Kết quả bị thay thế có còn bị chọn vào công thức không?
- Số tín chỉ tích lũy có cộng trùng giữa học lại và công nhận không?
- Mọi dòng được dùng để tính có cùng bộ quy tắc áp dụng hợp lệ không?
- Tính lại từ tập đầu vào cố định có khớp tổng đã hiển thị không?
- Các ký hiệu như chưa hoàn tất, công nhận, học lại có chú giải đúng không?
- Bản xuất, bản được duyệt và bản được lưu có cùng nội dung không?

Đối soát giúp phát hiện vấn đề, không thay thế thẩm quyền phê duyệt kết quả nguồn.

### 11.2. Phân quyền theo trách nhiệm

Cần tách quyền phù hợp với tổ chức:

- Nhập và sửa kết quả nháp.
- Duyệt kết quả chính thức hoặc điều chỉnh.
- Quản lý chương trình, quy đổi và công nhận.
- Lập, đối soát và phê duyệt cấp bảng điểm.
- Xem lịch sử và kiểm tra bản đã cấp.

Việc có quyền xuất báo cáo không mặc nhiên có quyền sửa điểm. Một yêu cầu sửa lỗi tệp xuất cũng không cho phép thay đổi kết quả nguồn.

Nhật ký cần ghi ai làm gì, trên hồ sơ nào, căn cứ nào và thay đổi trước/sau ra sao. Nội dung phục vụ kiểm tra nội bộ như hồ sơ phúc khảo chi tiết, nhận xét nội bộ hoặc tài liệu nhạy cảm không được mặc định đưa vào bảng điểm gửi bên ngoài.

### 11.3. Xác thực bản cấp mà không làm lộ dữ liệu

Nếu có mã tra cứu hoặc mã QR, cần xác định người tra cứu được thấy gì. Có thể chỉ xác nhận:

- Bản có được cơ sở phát hành không.
- Mã cấp, ngày cấp và trạng thái hiện tại.
- Cách nhận biết bản đã được thay thế hoặc thu hồi.

Việc xem toàn bộ điểm cần cơ chế cho phép phù hợp, không chỉ dựa vào biết một mã dễ đoán. Không công khai kết quả học tập của cả người học chỉ để xác minh một tệp là thật.

## 12. Tiêu chí chấp nhận tiêu biểu

Các tiêu chí dưới đây dùng dữ kiện CS-GD01 của mục 7, trừ khi nêu khác.

### TC01: Phân biệt điểm nháp và kết quả chính thức

**Cho trước:** C15 có điểm nháp 3,5 nhưng chưa được duyệt tại C1.  
**Khi:** Lập bảng điểm có xác thực theo C1.  
**Thì:** C15 không tham gia tập kết quả chính thức và không làm tăng tín chỉ tích lũy hoặc điểm trung bình; kết quả vẫn là 12 tín chỉ và 2,50.

### TC02: Học lại không được cộng trùng

**Cho trước:** C12 có DK101 = 0,0 (không đạt) và DK207 = 2,5 (đạt) theo hai trạng thái kết quả đã mô tả.  
**Khi:** Tổng hợp theo chính sách chọn điểm cao nhất của ví dụ.  
**Thì:** Hiển thị hai lần chính thức; chỉ DK207 tham gia phép tính, C12 đóng góp đúng 2 tín chỉ tích lũy.

### TC03: Yêu cầu phúc khảo không phải kết quả thay thế

**Cho trước:** C13 có kết quả chính thức 2,0 và yêu cầu phúc khảo đang mở tại C1.  
**Khi:** Chốt dữ liệu C1.  
**Thì:** Dùng 2,0 theo chính sách đã nêu, không dùng điểm dự kiến hoặc bỏ C13 khỏi phép tính.

### TC04: Bản cấp cũ tái hiện được sau điều chỉnh

**Cho trước:** Bản B1 đã cấp theo C1 với 2,50; PK-07 được duyệt sau C1 làm C13 thành 3,0.  
**Khi:** Tra cứu nội dung bản B1 và lập bản mới sau PK-07.  
**Thì:** Nội dung B1 vẫn tái hiện 2,50; bản mới tính 2,88, giữ căn cứ PK-07 và quan hệ thay thế nếu được cấp thay thế.

### TC05: Công nhận tín chỉ không làm thay đổi mẫu số sai cách

**Cho trước:** C14 có 4 tín chỉ được công nhận, không quy đổi điểm.  
**Khi:** Tổng hợp C1.  
**Thì:** Tổng tích lũy bao gồm 4 tín chỉ này; mẫu số điểm trung bình vẫn là 8, không phải 12.

### TC06: Đúng chương trình của khóa

**Cho trước:** Danh mục có CT-CNTT-2026 với yêu cầu mới, nhưng HS-CNTT-025 vẫn áp dụng CT-CNTT-2025 phiên bản 2.  
**Khi:** Lập bảng điểm và đối chiếu yêu cầu chương trình.  
**Thì:** Không tự chuyển sang CT-CNTT-2026; bản dữ liệu giữ đúng mã và phiên bản đã áp dụng cho hồ sơ.

### TC07: Trạng thái chờ không tạo kết quả học tập

**Cho trước:** SV025 chỉ nằm trong danh sách chờ của một lớp khác, chưa có lần đăng ký được tiếp nhận.  
**Khi:** Thu thập kết quả.  
**Thì:** Không tạo một dòng đã học hoặc đã đạt từ danh sách chờ; dữ liệu điểm lạc nguồn, nếu có, được chuyển đối soát.

### TC08: Phát hiện thay đổi giữa duyệt và xuất

**Cho trước:** Người duyệt đã xem bản dữ liệu S1; kết quả nguồn sau đó xuất hiện phiên bản S2.  
**Khi:** Cấp bảng điểm đã được duyệt theo S1.  
**Thì:** Không âm thầm xuất theo S2. Hệ thống dùng đúng bản S1 hoặc yêu cầu duyệt lại theo quy trình đã chọn.

### TC09: Không chọn lại kết quả đã hết hiệu lực

**Cho trước:** Một kết quả bị hủy trước mốc chốt và chưa có kết quả thay thế hợp lệ.  
**Khi:** Tổng hợp kết quả chính thức.  
**Thì:** Kết quả bị hủy không được sử dụng; ngoại lệ và ảnh hưởng đến khả năng cấp được xử lý theo chính sách, không tự khôi phục dữ liệu cũ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy điểm mới nhất trên cổng thay nguồn chính thức | Bản sao hoặc phúc khảo nháp được nâng thành kết quả có hiệu lực | Kiểm căn cứ duyệt và phiên bản kết quả tại mốc chốt; ghi chênh lệch để đối soát, không tự sửa điểm |
| Cộng tín chỉ của mọi dòng đang hiển thị | Học lại làm C12 được tích lũy hai lần dù chỉ hoàn thành cùng một yêu cầu | Chọn riêng lần dùng trong từng phép tính, giữ lịch sử hiển thị và lý do lần không được chọn |
| Chia tổng điểm cho cả tín chỉ công nhận không có điểm quy đổi | Dùng mẫu số 12 thay 8 làm GPA C1 giảm sai | Chỉ đưa tín chỉ có kết quả được chọn vào mẫu số; xuất riêng tổng tín chỉ tích lũy và tổng tín chỉ tính GPA |
| Bỏ kết quả C13 chỉ vì có yêu cầu phúc khảo | Tự coi hồ sơ đang xử lý là quyết định hủy kết quả, trái chính sách ví dụ | Giữ kết quả hiện hành theo CS-GD01/BD-2025.1 cho đến khi có thay thế hợp lệ; cơ sở khác phải xác nhận chính sách riêng |
| Đổi mọi tên, tín chỉ và nhóm theo danh mục mới nhất | Bản lịch sử bị áp chương trình khóa mới, không tái dựng được căn cứ | Giữ phiên bản áp dụng cho hồ sơ và kết quả nguồn; chuyển chương trình cần ánh xạ có thẩm quyền |
| Xuất từ dữ liệu sống sau khi người duyệt xem bản cố định | Người nhận nhận một nội dung chưa được duyệt; B1 có thể đổi khi nguồn đổi | Gắn lần cấp với đúng bản dữ liệu được duyệt; nguồn đổi thì giữ bản cũ hoặc duyệt lại theo quy trình đã chọn |
| Công khai toàn bộ điểm khi ai đó biết mã tra cứu | Nhầm xác thực bản cấp với quyền xem kết quả cá nhân | Chỉ công khai mức xác thực được phép; quyền nhận nội dung và chứng cứ nội bộ được kiểm riêng, lưu dấu vết truy cập |

## Bài thực hành

Mỗi bài là một bộ dữ kiện độc lập. Chỉ Bài 1 dùng C1 của SV025; không cộng dồn thay đổi giữa các bài.

### Bài 1. Ba nhánh điều chỉnh độc lập sau C1

Dùng trạng thái gốc tại C1: điểm trung bình 2,50, tổng điểm có trọng số 20,0, mẫu số 8 và 12 tín chỉ tích lũy.

**Ba nhánh sau độc lập, không cộng dồn với nhau và không cộng thêm thay đổi phúc khảo ở mục 7.4.**

1. **Nhánh A:** Sau C1, C15 được duyệt chính thức với điểm 3,5, đạt 3 tín chỉ. Mọi điều kiện khác giữ nguyên. Khi lập bản dữ liệu mới, điểm trung bình và tín chỉ tích lũy là bao nhiêu?
2. **Nhánh B:** Quyết định QD-CN-09 bị thu hồi trước mốc chốt của bản dữ liệu mới, không có kết quả thay thế. Điểm trung bình và tín chỉ tích lũy thay đổi thế nào?
3. **Nhánh C:** Cổng sinh viên hiển thị C13 là 3,0 do dữ liệu phúc khảo nháp, nhưng nguồn kết quả chính thức vẫn là 2,0. Bản có xác thực dùng điểm nào và cần lưu vấn đề gì?
4. Với mỗi nhánh, nêu dữ liệu nguồn phải truy vết và lý do không sửa trực tiếp bảng điểm B1 đã cấp theo C1.

### Bài 2. Lịch sử học lại và nguồn đến lặp

Hồ sơ GD-A02 dùng CT-A-v1 và BD-A-v2 tại CS-GD01. Chính sách của bài: hiển thị tất cả lần học chính thức, chọn điểm hệ 4 cao nhất trong các lần đủ hiệu lực để tính GPA; tích lũy một lần cho mỗi học phần đạt từ 1,0 trở lên; công nhận không quy đổi điểm không tính GPA; làm tròn nửa lên ở kết quả cuối.

Tại mốc chốt A2 có: X11, 3 tín chỉ, DK-A11 đạt 2,0; X12, 2 tín chỉ, DK-A12 đạt 1,0 và lần học lại DK-A22 đạt 3,0; quyết định CN-A13 công nhận 4 tín chỉ X13 không quy đổi điểm. Nguồn gửi lại nguyên vẹn kết quả DK-A22 cùng mã và phiên bản lần thứ hai.

Yêu cầu: xuất các dòng được hiển thị, đánh dấu lần chọn, tính tổng trọng số, mẫu số GPA và tích lũy; giải thích thao tác nhận lặp được phép và điều không được phát sinh.

### Bài 3. Chỉ có công nhận tín chỉ tại mốc chốt

Hồ sơ GD-A03 tại CS-GD01 áp dụng CT-B-v1 và BD-B-v1: chỉ các kết quả có điểm được chọn mới tham gia GPA; công nhận không quy đổi điểm chỉ tham gia tích lũy. Hai quyết định hợp lệ CN-B01 và CN-B02 công nhận lần lượt 3 và 5 tín chỉ cho hai yêu cầu khác nhau, không chồng lấn. Chưa có kết quả có điểm nào; điểm học phần Y03 còn nháp, không có phúc khảo. Ký hiệu được cơ sở quy định cho GPA chưa có dữ liệu tính là “KCT”.

Yêu cầu: lập phần tổng hợp và chú giải của bảng điểm, nêu mẫu số, tín chỉ tích lũy và lý do không ghi GPA bằng 0,00. Nếu người lập báo cáo đề nghị đưa điểm nháp vào để có mẫu số, chỉ rõ bước phải chặn.

### Bài 4. Nguồn đổi giữa duyệt, cấp và xác thực

Đây là hồ sơ GD-A04 độc lập; không lấy các con số C1. Yêu cầu YC-A04 xin bản có xác thực cho chính người học. Quy trình BD-C-v3 buộc cấp đúng bản được duyệt; nếu nguồn liên quan thay đổi trước cấp thì phải tổng hợp và duyệt lại. Bản S1 đã duyệt có tổng trọng số 18, mẫu số 6, tích lũy 10. Trước cấp, kết quả điều chỉnh hợp lệ S2 làm tổng trọng số thành 21, mẫu số và tích lũy không đổi; nguồn và phép tính đã được đối soát.

Sau khi S2 được duyệt và cấp B-A04, YC-A04 được gửi lại nguyên vẹn. Một người bên ngoài chỉ có mã tra cứu B-A04; quy trình cho người đó xác thực mã, ngày cấp và tình trạng bản, không cho xem điểm. Yêu cầu: viết ít nhất bốn tiêu chí Given–When–Then cho thay đổi trước cấp, cấp sau duyệt lại, nhận lặp và xác thực; nêu giá trị GPA tương ứng, lịch sử và quyền dữ liệu phải giữ.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đối chiếu ba nhánh độc lập A–C và yêu cầu truy vết:

- **A:** Tổng điểm có trọng số là 20,0 + 3 × 3,5 = 30,5; mẫu số là 11. Điểm trung bình là 30,5/11, làm tròn thành **2,77**. Tín chỉ tích lũy là **15**. Không tự kết luận tốt nghiệp vì vẫn phải xét yêu cầu chương trình và các điều kiện liên quan.
- **B:** C14 không tham gia điểm trung bình ngay từ đầu, nên điểm trung bình vẫn là **2,50**. Tín chỉ tích lũy còn **8**. Cần lưu quyết định thu hồi, hiệu lực và các bản cấp bị ảnh hưởng.
- **C:** Theo chính sách giả định, dùng **2,0** cho C13 và giữ kết quả tổng hợp gốc. Ghi nhận chênh lệch giữa nguồn hiển thị và nguồn chính thức để đối soát; không nâng điểm nháp thành kết quả đã duyệt.
- Với cả ba nhánh, B1 là bằng chứng của nội dung đã cấp ở C1. Thay đổi nguồn được xử lý qua bản dữ liệu mới và quy trình cấp/thay thế phù hợp, không sửa âm thầm bản cũ.

**Bài 2.** Hiển thị X11/DK-A11 = 2,0, X12/DK-A12 = 1,0, X12/DK-A22 = 3,0 và X13/CN-A13 = CN; đánh dấu X11/DK-A11 cùng X12/DK-A22 được chọn GPA. Tổng trọng số 3 × 2,0 + 2 × 3,0 = 12; mẫu số 5; GPA = 2,40. Tích lũy = 3 + 2 + 4 = 9. Giữ dấu vết lần nhận lặp nhưng không tạo dòng kết quả, lần học hay khoản tín chỉ mới; cùng mã/phiên bản là cùng nguồn nghiệp vụ.

**Bài 3.** Hai dòng CN-B01 và CN-B02 đủ căn cứ đóng góp 8 tín chỉ tích lũy; tổng trọng số 0, mẫu số GPA 0. Hiển thị GPA “KCT” kèm giải thích chưa có kết quả tham gia phép tính, không tính 0/0 và không tự ghi 0,00 như một kết quả đánh giá. Y03 còn nháp bị loại khỏi tập chính thức; phải chặn việc lấy nó vào mẫu số và chuyển vấn đề nguồn cho đúng người xử lý nếu cần.

**Bài 4.** Các tiêu chí mẫu:

1. **Given** S1 đã duyệt nhưng S2 hợp lệ xuất hiện trước cấp, **When** thực hiện YC-A04, **Then** chưa cấp theo nội dung tự ghép; tổng hợp S2 và yêu cầu duyệt lại theo BD-C-v3. S1 giữ phép tính 18/6 = 3,00 và lịch sử phê duyệt.
2. **Given** S2 đã được đối soát và duyệt, **When** cấp B-A04, **Then** nội dung dùng đúng S2 với 21/6 = 3,50, tích lũy 10 và căn cứ cấp liên kết bản đó; không sửa S1 thành như đã duyệt S2 ngay từ đầu.
3. **Given** B-A04 đã cấp cho YC-A04, **When** nhận nguyên yêu cầu YC-A04 lần nữa, **Then** đối chiếu và trả lại trạng thái của cùng yêu cầu, không tạo thêm mã cấp do nhận lặp; yêu cầu cấp thêm có chủ đích phải được phân biệt.
4. **Given** người ngoài chỉ có mã tra cứu và quyền xác thực hạn chế, **When** xác thực B-A04, **Then** chỉ thấy mã, ngày và tình trạng được phép; không thấy GPA, từng điểm hoặc hồ sơ điều chỉnh nội bộ. Quyền xem đầy đủ phải được cấp qua cơ chế riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên một hệ thống “quản lý điểm” chưa đủ chứng minh mọi bản ghi trong đó là chính thức?
2. Một dòng hiển thị trên bảng điểm có luôn phải tham gia GPA và tín chỉ tích lũy không?
3. Vì sao tín chỉ công nhận có thể làm hai tổng tín chỉ tham gia GPA và tích lũy khác nhau?
4. Chỉ lưu ngày chốt mà không giữ phiên bản nguồn có tái hiện chắc chắn bản đã cấp không? Vì sao?
5. Khi có quyết định phúc khảo mới, có được sửa điểm trực tiếp trong PDF bảng điểm cũ không?
6. Quyền xác thực một bảng điểm có khác quyền xem toàn bộ nội dung học tập không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nguồn có thể chứa cả nháp, chờ duyệt, bị thay thế và dữ liệu chính thức. Cần kiểm đúng đối tượng, trạng thái, thẩm quyền và hiệu lực của từng kết quả tại mốc dùng.
2. Không. Bản có thể giữ lịch sử lần không được chọn hoặc công nhận không có điểm quy đổi; mỗi phép tính phải có quyết định và lý do riêng theo chính sách.
3. Công nhận có thể đáp ứng yêu cầu và đóng góp số tích lũy nhưng không có điểm đủ điều kiện quy đổi. Đưa số đó vào mẫu số sẽ làm sai GPA; phải dựa vào chính sách đã xác định, không đoán từ chữ “đạt”.
4. Không. Nguồn có thể được sửa hoặc được ghi nhận muộn, nên cùng ngày lọc vẫn trả về phiên bản khác. Cần bản cố định hoặc tập tham chiếu bất biến đủ tái dựng cả dòng lẫn phép tính.
5. Không. Xử lý ở nguồn có thẩm quyền, đánh giá ảnh hưởng rồi lập bản mới hoặc thay thế theo quy trình. Bản cũ là dấu vết nội dung đã cấp, không tự đổi cùng dữ liệu đang sống.
6. Có. Xác thực có thể chỉ kiểm mã phát hành và tình trạng; nội dung điểm cá nhân và hồ sơ nội bộ cần quyền nhận riêng. Biết mã tra cứu không mặc nhiên cho phép xem hết dữ liệu.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định đúng người học, cơ sở, hồ sơ chương trình, khóa và bản chương trình áp dụng.
- [ ] Chốt chính sách về chọn lần học, hiển thị, công nhận, quy đổi và làm tròn cho đúng hồ sơ.
- [ ] Mỗi kết quả được dùng có căn cứ duyệt, trạng thái và hiệu lực hợp lệ tại mốc dữ liệu.
- [ ] Truy vết dòng về lần đăng ký/lớp/kỳ hoặc quyết định công nhận; không tạo lần thi giả để lấp thiếu.
- [ ] Tách dòng hiển thị khỏi các phép tính; học lại không tích lũy hai lần cho cùng yêu cầu.
- [ ] Công nhận không quy đổi điểm được loại khỏi mẫu số GPA nhưng tính tích lũy đúng số được chấp nhận.
- [ ] Trường hợp mẫu số bằng 0 có ký hiệu và giải thích được quy định, không chia cho 0 hay tự ghi GPA 0,00.
- [ ] Không dùng điểm nháp, nguồn công bố lệch hoặc kết quả đã hết hiệu lực để bù phần thiếu.
- [ ] Phép tính trên SNAP-C1 cho đúng 20/8 = 2,50 và tích lũy 12; nhánh PK-07 giữ mẫu số 8, tích lũy 12.
- [ ] Bản xuất, bản duyệt và bản đã cấp dùng cùng tập nguồn; thay đổi trước cấp được xử lý đúng quy trình.
- [ ] Nhận lặp không tạo thêm dòng hoặc mã cấp; bản thay thế giữ quan hệ và nội dung lịch sử.
- [ ] Người nhận và người tra cứu chỉ được xem phần dữ liệu đúng quyền; không kèm hồ sơ nội bộ không cần thiết.

## 14. Điểm cần ghi nhớ

Một bảng điểm toàn khóa đáng tin cậy cần có ba lớp nhất quán:

1. **Kết quả nguồn có thẩm quyền và còn hiệu lực.**
2. **Quy tắc chọn, quy đổi và tổng hợp đúng cơ sở, chương trình, khóa và phiên bản chính sách.**
3. **Bản đã cấp có mốc dữ liệu, căn cứ phê duyệt và lịch sử thay đổi truy vết được.**

Không nhầm kết quả một lần thi với kết quả học phần, không nhầm hiển thị với được tính, không cộng tín chỉ hai lần và không coi bảng điểm là quyết định tốt nghiệp. Khi phát hiện sai, sửa tại nguồn có thẩm quyền rồi xử lý ảnh hưởng đến các bản đã cấp.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra khung đào tạo và cách trình bày kết quả minh bạch, không xác lập CS-GD01/BD-2025.1 là quy định thật. Khi áp dụng, cần kiểm tra hiệu lực, sửa đổi, chuyển tiếp và quy chế của cơ sở cho đúng khóa cùng thời điểm xét. Không quy đổi trực tiếp tín chỉ trong ví dụ sang ECTS và không coi Diploma Supplement là tên gọi thay thế mọi bảng điểm.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đánh giá, công nhận kết quả và trách nhiệm cụ thể hóa quy chế trước khi chọn nguồn và quy tắc tính của từng hồ sơ. [Hồ sơ văn bản chính thức trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nội dung minh bạch hóa kết quả, tích lũy và công nhận tín chỉ để phân biệt kết quả đã có với phần được chương trình đích chấp nhận; dùng tham khảo mô hình chứ không thay quy tắc GPA của cơ sở Việt Nam. [Trang hướng dẫn chính thức của European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **European Commission, Europass, The Diploma Supplement.** Tra thông tin về chương trình, nội dung và kết quả học tập đi kèm văn bằng để phân tích cách giải thích thang điểm, phạm vi và bối cảnh của một hồ sơ kết quả. [Tài liệu chính thức Europass](https://europass.europa.eu/en/learn-europe/diploma-supplement).
