# Mô tả luồng dữ liệu, nguồn, đích và điểm biến đổi

Biết hệ thống có những dữ liệu gì chưa đủ để hiểu nó hoạt động ra sao. BA còn cần làm rõ dữ liệu đến từ ai, đi đến đâu, được đọc hoặc lưu ở chỗ nào và đã trải qua phép kiểm tra hay biến đổi nào trước khi tạo kết quả.

Trong chương **Mô hình thông tin** của module Business Analysis, bài học này hướng dẫn mô tả các đường đi đó bằng sơ đồ luồng dữ liệu, bảng danh mục luồng và đặc tả điểm biến đổi. Ví dụ chính là tiếp nhận và định tuyến phiếu đề nghị; ví dụ API giao hàng giúp nhận ra vì sao phải giữ nguồn, nhận diện sự kiện và thời điểm tiếp nhận.

## 1. Mục tiêu và phạm vi mô hình

Sau bài học, bạn có thể:

- Phân biệt tác nhân nguồn/đích, tiến trình xử lý, kho dữ liệu và luồng dữ liệu.
- Chọn ranh giới mô hình và mô tả các trao đổi qua ranh giới đó.
- Phân rã một xử lý thành các phần nhỏ mà vẫn giữ đủ đầu vào, đầu ra của phạm vi cha.
- Viết rõ dữ liệu và quy tắc tại điểm kiểm tra, chuẩn hóa, chọn cấp hoặc tổng hợp.
- Phát hiện đầu ra thiếu căn cứ, luồng mất dấu và bản gửi trùng gây thêm tác động.
- Nối sơ đồ với ca nghiệm thu và dữ liệu đối soát.

Trong bài, mô hình chính bao gồm gửi phiếu, kiểm tra điều kiện, chọn cấp, tạo hàng chờ, ghi nhận bắt đầu xử lý và cung cấp báo cáo. Kết quả phê duyệt cuối cùng, thanh toán và quản trị cơ cấu tổ chức nằm ngoài phạm vi. Đây là phạm vi đề xuất cho bài học, cần điều chỉnh nếu nhu cầu dự án khác.

## 2. Luồng dữ liệu khác luồng điều khiển

Sơ đồ luồng dữ liệu, thường viết DFD, thể hiện thông tin đi qua tác nhân, tiến trình và nơi lưu giữ trong một hệ thống hoặc quy trình. Một DFD logic tập trung vào dữ liệu và hoạt động cần cho nghiệp vụ; mô hình vật lý bổ sung cách thực hiện bằng công nghệ, phương tiện hoặc thủ tục cụ thể. Xem [IBM: Data Flow Diagram](https://www.ibm.com/think/topics/data-flow-diagram).

Hãy đọc một mũi tên là “thông tin này được chuyển từ nguồn sang đích”, không mặc nhiên đọc thành “sau bước này luôn thực hiện bước kia”. DFD không dùng thay lưu đồ, BPMN hoặc mô hình trạng thái để mô tả đầy đủ nhánh điều kiện, vòng lặp hay thứ tự thực thi. Cách phân biệt này cũng được nêu trong [hướng dẫn DFD của Visual Paradigm](https://www.visual-paradigm.com/products/features/data-flow-diagram-dfd-tool-in-visual-paradigm-desktop/).

| Câu hỏi | Mô hình/tài liệu phù hợp để bổ sung |
|---|---|
| Ai cung cấp thông tin và thông tin được gửi đi đâu? | DFD và danh mục luồng |
| Kiểm tra nào phải thực hiện trước? | Đặc tả xử lý, BPMN hoặc lưu đồ |
| Tập điều kiện nào chọn trưởng bộ phận hoặc giám đốc? | Bảng quyết định/quy tắc |
| Phiếu được chuyển từ trạng thái nào sang trạng thái nào? | Mô hình trạng thái |
| Một phiếu có bao nhiêu lần gửi, bao nhiêu lượt chờ? | Mô hình miền và quan hệ |
| Trường số tiền có nghĩa gì, đơn vị và miền giá trị nào? | Từ điển dữ liệu |

Ví dụ: luồng “phiếu đủ điều kiện” từ tiến trình kiểm tra sang tiến trình chọn cấp phải có định nghĩa rõ. Một sơ đồ vẽ đúng đường đi nhưng cho phép phiếu thiếu chứng từ lọt vào luồng đó vẫn không đáp ứng nghiệp vụ.

## 3. Bốn thành phần và cách đặt tên

DFD thường có bốn loại thành phần: tác nhân bên ngoài, tiến trình, kho dữ liệu và luồng. Tác nhân cung cấp hoặc nhận thông tin, tiến trình biến đổi thông tin, kho giữ thông tin để dùng về sau và luồng biểu diễn dữ liệu di chuyển. Xem [các thành phần DFD của IBM](https://www.ibm.com/think/topics/data-flow-diagram#components-of-data-flow-diagrams).

| Thành phần | Câu hỏi cần trả lời | Tên gợi ý trong bài |
|---|---|---|
| Tác nhân bên ngoài | Ai hoặc hệ thống nào ở ngoài ranh giới đang trao đổi dữ liệu? | Người gửi, người duyệt, người xem báo cáo |
| Tiến trình | Dữ liệu được thu nhận, kiểm tra, tính toán hoặc tạo kết quả thế nào? | Kiểm tra điều kiện phiếu; chọn cấp duyệt |
| Kho dữ liệu | Thông tin nào được giữ để xử lý hoặc tra cứu sau? | Hồ sơ và lịch sử xử lý; lượt chờ duyệt |
| Luồng dữ liệu | Thông tin cụ thể nào đi từ đâu đến đâu? | Nội dung phiếu; kết quả tiếp nhận; dữ liệu lượt chờ |

### 3.1. Nguồn/đích phụ thuộc ranh giới

“Bên ngoài” là bên ngoài **phạm vi được mô hình hóa**, không nhất thiết ngoài doanh nghiệp. Nếu ranh giới là ứng dụng tiếp nhận phiếu, nhân viên cùng công ty vẫn có thể là tác nhân bên ngoài ứng dụng. Nếu ranh giới là toàn bộ quy trình có cả thao tác thủ công, cách phân loại có thể thay đổi.

Đừng vẽ một phòng ban là tiến trình chỉ vì phòng ban đó chịu trách nhiệm. Tên tiến trình cần diễn tả việc xử lý thông tin; trách nhiệm thực hiện được ghi trong đặc tả hoặc mô hình phối hợp.

### 3.2. Mũi tên phải có nội dung, không chỉ có đích

Tên như “dữ liệu”, “xử lý tiếp” hoặc “OK” khó giúp người đọc kiểm tra đầu vào/đầu ra. Dùng cụm danh từ mô tả nội dung, chẳng hạn “phiếu đủ điều kiện kèm căn cứ kiểm tra” hoặc “kết quả không tiếp nhận và lý do”.

Tách mũi tên đi và về khi nội dung khác nhau. “Yêu cầu xem hàng chờ” khác “danh sách phiếu đang chờ”; một đường hai chiều không nhãn dễ làm mất sự khác biệt đó.

Một luồng có thể mang bản ghi, bộ hồ sơ, yêu cầu tra cứu hoặc một kết quả, không nhất thiết là bản sao toàn bộ đối tượng. Cần biết tập trường nào đi qua đường đó và tập trường nào ở lại kho nguồn.

### 3.3. Kho logic chưa phải một bảng hay một dịch vụ

Kho “Hồ sơ và lịch sử xử lý” có thể được triển khai bằng nhiều cấu trúc. Trong bài, tên kho diễn tả nhóm thông tin nghiệp vụ cần giữ, chưa quyết định tên bảng, cơ sở dữ liệu hay nhà cung cấp.

Ngược lại, một thư mục dùng chung hoặc một sổ theo dõi thủ công cũng có thể là kho khi mô hình hóa hiện trạng. Đừng bỏ một điểm lưu dữ liệu chỉ vì nó nằm ngoài phần mềm đang được xây.

## 4. Bắt đầu bằng sơ đồ ngữ cảnh

### 4.1. Xác định các luồng qua ranh giới

Với ranh giới **ứng dụng tiếp nhận và định tuyến phiếu**, đề xuất các trao đổi:

| Mã | Nguồn | Đích | Nội dung qua ranh giới |
|---|---|---|---|
| F01 | Người gửi | Ứng dụng | Lần gửi phiếu, số tiền và chứng từ liên quan |
| F02 | Ứng dụng | Người gửi | Kết quả tiếp nhận, yêu cầu sửa/bổ sung hoặc kết quả vào hàng chờ |
| F03 | Người duyệt | Ứng dụng | Yêu cầu xem hàng chờ hoặc yêu cầu bắt đầu xử lý |
| F04 | Ứng dụng | Người duyệt | Danh sách chờ được phép xem hoặc kết quả thao tác |
| F05 | Người xem báo cáo | Ứng dụng | Yêu cầu báo cáo, kỳ và phạm vi đo |
| F06 | Ứng dụng | Người xem báo cáo | Báo cáo thời gian chờ, sai cấp và chất lượng dữ liệu liên quan |

F03–F06 là các trao đổi được bài học bổ sung để minh họa nhu cầu đo và quan sát hàng chờ. Quyền xem, cách phân công người cụ thể và lịch báo cáo chưa được cung cấp; cần xác nhận nếu dùng trong dự án.

```mermaid
flowchart LR
    E1[Người gửi]
    E2[Người duyệt]
    E3[Người xem báo cáo]
    P0([Ứng dụng tiếp nhận và định tuyến phiếu])
    E1 -->|F01: Lần gửi phiếu và chứng từ| P0
    P0 -->|F02: Kết quả tiếp nhận hoặc vào hàng| E1
    E2 -->|F03: Yêu cầu xem hàng hoặc bắt đầu xử lý| P0
    P0 -->|F04: Danh sách chờ hoặc kết quả thao tác| E2
    E3 -->|F05: Phạm vi và yêu cầu báo cáo| P0
    P0 -->|F06: Báo cáo| E3
```

Sơ đồ dùng hình Mermaid để minh họa các vai trò logic, không tuyên bố dùng trọn bộ ký pháp Yourdon–DeMarco hay Gane–Sarson. Trong các sơ đồ tiếp theo, hình chữ nhật là tác nhân, hình bo tròn là tiến trình và hình trụ mang tiền tố D là kho logic. Nhãn mũi tên là dữ liệu, không phải điều kiện điều khiển.

### 4.2. Giữ phạm vi cha khi phân rã

Khi phân rã một tiến trình, đầu vào/đầu ra qua ranh giới của tiến trình cha phải được giải thích ở sơ đồ con. Có thể tách một gói thông tin thành các luồng chi tiết nếu có ánh xạ rõ nội dung; không âm thầm thêm một trao đổi ngoài phạm vi. Đây là nguyên tắc cân bằng luồng được mô tả trong [hướng dẫn phân rã DFD của Visual Paradigm](https://www.visual-paradigm.com/products/features/data-flow-diagram-dfd-tool-in-visual-paradigm-desktop/).

Cách gọi số mức của DFD có thể khác giữa tài liệu. Bài dùng “ngữ cảnh” cho một tiến trình đại diện toàn phạm vi, “phân rã chính” cho sơ đồ các tiến trình bên trong và “đặc tả chi tiết” cho một điểm xử lý. Tên mức không thay thế việc kiểm tra cân bằng đầu vào/đầu ra.

## 5. Phân rã luồng tiếp nhận và định tuyến phiếu

### 5.1. Quy tắc bắt buộc và giả định minh họa

Dữ kiện nghiệp vụ của tình huống:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên, số tiền phải là số nguyên dương |
| R2 | Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ, đủ chứng từ: dưới 20 triệu đồng chọn trưởng bộ phận; từ 20 triệu đồng chọn giám đốc |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

Các giả định sau do bài học đề xuất để có mô hình cụ thể, cần xác nhận trước khi áp dụng:

- Mỗi lần gửi nghiệp vụ có nhận diện riêng, giữ được nội dung và căn cứ kiểm tra; cách nhận diện bản truyền lại chưa được đề phiếu quy định chi tiết.
- Trong ví dụ, tình trạng chứng từ dùng để quyết định đã được xác định là đủ hoặc thiếu. Cách xác minh đủ chứng từ trong hệ thống thật là câu hỏi khai thác, không đồng nhất với tải tệp thành công.
- Một lần định tuyến đủ điều kiện tạo một lượt chờ; lúc người đúng cấp bắt đầu xử lý có mốc riêng. Các quy tắc sửa, thu hồi hoặc chuyển cấp đang chờ chưa nằm trong phạm vi.
- Quy tắc có hiệu lực được xem là dữ liệu tham chiếu đã có. Hoạt động quản trị và thay đổi bộ quy tắc được mô tả ở phạm vi khác, không thể hiện trong sơ đồ vận hành này.

### 5.2. Danh mục tiến trình và kho logic

| Mã | Tên | Trách nhiệm trong mô hình đề xuất |
|---|---|---|
| P1 | Kiểm tra điều kiện phiếu | Đánh giá R1 rồi R2; tạo kết quả trả lại hoặc phiếu đủ điều kiện |
| P2 | Chọn cấp duyệt | Dùng phiếu đủ điều kiện và quy tắc có hiệu lực để tạo quyết định cấp |
| P3 | Quản lý lượt chờ | Tạo lượt, cung cấp danh sách và ghi nhận bắt đầu xử lý đúng điều kiện |
| P4 | Tổng hợp chỉ số | Đọc lịch sử và lượt chờ trong phạm vi báo cáo, tính chỉ số và nêu dữ liệu chưa đánh giá được |
| D1 | Hồ sơ và lịch sử tiếp nhận, định tuyến | Nội dung từng lần gửi, kết quả kiểm tra, cấp thực tế được chọn, căn cứ và thời điểm |
| D2 | Lượt chờ duyệt | Nhận diện lượt, liên kết quyết định cấp, mốc vào hàng và mốc bắt đầu xử lý nếu có |
| D3 | Quy tắc có hiệu lực | Quy tắc kiểm tra, chọn cấp và thông tin phiên bản/hiệu lực cần đối chiếu |

D1 và D2 là hai nhóm thông tin logic; chưa yêu cầu tách thành hai cơ sở dữ liệu. D3 được đọc trong phạm vi này. Không có mũi tên cập nhật D3 ở hình dưới vì việc quản trị quy tắc không nằm trong lát cắt vận hành đang mô tả; cần liên kết tài liệu phạm vi đó nếu bàn giao mô hình dự án.

### 5.3. Hai góc nhìn của cùng một phân rã

Luồng xử lý phiếu và hàng chờ:

```mermaid
flowchart TB
    E1[Người gửi]
    E2[Người duyệt]
    P1([P1: Kiểm tra điều kiện phiếu])
    P2([P2: Chọn cấp duyệt])
    P3([P3: Quản lý lượt chờ])
    D1[(D1: Hồ sơ và lịch sử)]
    D2[(D2: Lượt chờ duyệt)]
    D3[(D3: Quy tắc có hiệu lực)]

    E1 -->|F01: Lần gửi phiếu và chứng từ| P1
    D3 -->|Quy tắc kiểm tra và phiên bản| P1
    P1 -->|Nội dung và kết quả kiểm tra| D1
    P1 -->|F02a: Kết quả cần sửa hoặc bổ sung| E1
    P1 -->|F07: Phiếu đủ điều kiện và căn cứ| P2
    D3 -->|Ngưỡng chọn cấp và phiên bản| P2
    P2 -->|Quyết định cấp thực tế| D1
    P2 -->|F08: Phiếu đã chọn cấp| P3
    P3 -->|Lượt mới hoặc mốc bắt đầu xử lý| D2
    D2 -->|Lượt hiện hành và mốc đã ghi| P3
    D1 -->|Nội dung phiếu và căn cứ định tuyến| P3
    P3 -->|F02b: Kết quả đã vào hàng chờ| E1
    E2 -->|F03: Yêu cầu xem hàng hoặc bắt đầu| P3
    P3 -->|F04: Danh sách chờ hoặc kết quả thao tác| E2
```

Luồng báo cáo được vẽ riêng để hình không quá dày. D1, D2, D3 là chính các kho đã nêu, không phải bản sao mới:

```mermaid
flowchart LR
    E3[Người xem báo cáo]
    D1[(D1: Hồ sơ và lịch sử)]
    D2[(D2: Lượt chờ duyệt)]
    D3[(D3: Quy tắc có hiệu lực)]
    P4([P4: Tổng hợp chỉ số])
    E3 -->|F05: Kỳ và phạm vi đo| P4
    D1 -->|Lần gửi, kết quả và định tuyến| P4
    D2 -->|Các lượt chờ và mốc thời gian| P4
    D3 -->|Căn cứ quy tắc để đối chiếu| P4
    P4 -->|F06: Báo cáo và dữ liệu chưa đánh giá được| E3
```

Các số P1–P4 là mã tham chiếu, không tự có nghĩa thực hiện tuần tự cả bốn cho mỗi lần gửi. P4 có thể phục vụ một yêu cầu báo cáo riêng. Một phiếu không hợp lệ không đi tới P2 hay P3; điều đó được xác định bằng đặc tả P1 và định nghĩa F07, không chỉ bằng việc các hộp nằm nối tiếp trên hình.

F02 ở sơ đồ ngữ cảnh được giải thích bằng F02a và F02b: kết quả trả lại hoặc kết quả vào hàng. F03, F04 có các biến thể tương ứng xem danh sách và bắt đầu xử lý. Khi triển khai đặc tả chi tiết, cần nêu rõ cấu trúc mỗi biến thể và lỗi thao tác có thể trả về.

## 6. Đặc tả điểm biến đổi, không chỉ vẽ đường nối

### 6.1. Mẫu mô tả một tiến trình

```text
Mã, tên và mục tiêu:
Đầu vào: nguồn, nội dung, nhận diện, điều kiện đầu vào.
Dữ liệu tham chiếu: nguồn quy tắc, phiên bản, hiệu lực.
Phép biến đổi: kiểm tra/tính toán/chọn lọc/ghép nhóm/tổng hợp.
Đầu ra: nội dung, đích, điều kiện tạo từng loại kết quả.
Dữ liệu được lưu: căn cứ, kết quả và dấu vết cần đối chiếu.
Ngoại lệ/chưa rõ: lỗi dữ liệu, trùng, xung đột, thiếu căn cứ.
Bằng chứng nghiệm thu: ca vào–ra và dữ liệu phải kiểm tra.
```

Một điểm biến đổi có thể đổi hình thức dữ liệu, bổ sung kết quả kiểm tra hoặc tạo thông tin suy ra. Không phải mọi biến đổi đều có phép cộng trừ. Việc chọn cấp từ số tiền hợp lệ là biến đổi từ dữ kiện sang quyết định theo quy tắc.

### 6.2. P1 — Kiểm tra điều kiện phiếu

**Đầu vào:** mã phiếu, nhận diện lần gửi, số tiền, nội dung/chứng từ liên quan và dữ liệu cần để xác định đủ hay thiếu chứng từ. **Đầu ra:** kết quả cần sửa tiền; kết quả cần bổ sung; hoặc F07 đủ điều kiện kèm căn cứ. Cả lần gửi và kết quả được lưu để giải thích lịch sử.

Đặc tả thứ tự theo quy tắc bắt buộc:

```text
1. Kiểm tra số tiền là số nguyên dương.
   Nếu không hợp lệ:
       Ghi kết quả cần sửa tiền; chưa chọn cấp và chưa tạo lượt chờ.
       Trả kết quả cho người gửi.
2. Chỉ khi số tiền hợp lệ, xét tình trạng chứng từ.
   Nếu thiếu:
       Ghi kết quả cần bổ sung; chưa chọn cấp và chưa tạo lượt chờ.
       Trả kết quả cho người gửi.
3. Chỉ khi số tiền hợp lệ và chứng từ đủ:
       Tạo F07 với nội dung đã kiểm tra, nhận diện lần gửi và căn cứ.
       Chuyển sang P2 để chọn cấp.
```

Nếu chưa xác định tình trạng chứng từ, chưa có căn cứ đưa vào F07. BA cần hỏi phải chờ xác minh, yêu cầu bổ sung hay có đường xử lý nào khác; không dùng nhánh mặc định để coi “chưa biết” là “đủ”. Hình hiện tại chỉ bao phủ miền đủ/thiếu đã được xác định theo giả định của bài.

Với định dạng số tiền, phải thống nhất kiểu đầu vào và quy tắc diễn giải dấu phân cách. Chuẩn hóa cách trình bày không được âm thầm làm tròn phần thập phân để biến dữ liệu sai thành số nguyên hợp lệ. Giữ được giá trị đã nhận và kết quả kiểm tra khi cần đối soát.

### 6.3. P2 — Chọn cấp duyệt

**Đầu vào nghiệp vụ:** F07 có căn cứ đủ điều kiện, số tiền và liên kết đúng lần gửi. **Tham chiếu:** ngưỡng/cấp có hiệu lực. **Đầu ra:** F08 có cấp thực tế được chọn, nhận diện lần định tuyến, căn cứ và phiên bản quy tắc.

| Miền đầu vào đã đủ điều kiện | Cấp đúng theo quy tắc |
|---|---|
| Số tiền dưới 20.000.000 đồng | Trưởng bộ phận |
| Số tiền từ 20.000.000 đồng | Giám đốc |

Tại đúng 20 triệu đồng, cấp đúng là giám đốc. Không chỉ đặt tên F07 là “hợp lệ” rồi để thành phần chọn cấp chấp nhận bất kỳ dữ liệu nào mà không có cách kiểm chứng điều kiện đầu vào. Đặc tả giao tiếp giữa các phần xử lý phải giữ được nhận diện và căn cứ cần thiết.

Cấp đúng dùng để đối chiếu và cấp thực tế đã chọn là hai thông tin cần phân biệt. Nếu chỉ lưu giá trị tính lại đúng ở hiện tại, không thể chứng minh một lần chọn sai trong quá khứ. Sửa cấp sau đó không được làm mất dấu lần định tuyến đầu khi cần đo chỉ số đó.

### 6.4. P3 — Quản lý lượt chờ

Có ít nhất ba loại đầu vào cần mô tả riêng:

| Đầu vào | Biến đổi | Đầu ra và dữ liệu giữ |
|---|---|---|
| F08: phiếu đã chọn cấp | Tạo lượt chờ gắn đúng quyết định | Mã lượt, cấp được giao, mốc vào hàng và kết quả vào hàng cho người gửi |
| F03: yêu cầu xem hàng | Lọc dữ liệu theo phạm vi/quyền đã xác nhận | F04: danh sách chờ được phép xem |
| F03: yêu cầu bắt đầu xử lý | Kiểm tra lượt hiện hành và người đúng cấp theo quy tắc phân công | F04: kết quả thao tác; mốc bắt đầu của lượt khi chấp nhận |

Các quy tắc phân công người cụ thể chưa được đề cung cấp. Không suy ra “đúng cấp” chỉ bằng tên hiển thị của người thao tác. Cần khai thác căn cứ vai trò và hiệu lực nếu yêu cầu này được hiện thực hóa.

Thông báo “đã vào hàng chờ” phải phản ánh lượt đã được ghi nhận, không chỉ việc đã tính ra cấp dự kiến. Nếu truyền phản hồi bị mất, chưa đủ kết luận tạo hàng thất bại. Cách nhận diện bản gửi lại và tra cứu kết quả cần được xác nhận để tránh tạo thêm lượt hoặc đặt lại mốc thời gian ngoài ý muốn.

### 6.5. Bảng ánh xạ một luồng quan trọng

Ví dụ F08 do bài học đề xuất:

| Thông tin đầu ra | Nguồn/căn cứ | Phép biến đổi hoặc điều kiện |
|---|---|---|
| Mã phiếu, mã lần gửi | F07 | Giữ liên kết, không tạo lại định danh phiếu |
| Số tiền dùng định tuyến | Nội dung đã kiểm tra của F07 | Giữ đúng giá trị và đơn vị đồng |
| Cấp thực tế được chọn | Số tiền và bộ quy tắc | Áp dụng ngưỡng sau khi đủ điều kiện |
| Căn cứ đủ điều kiện | Kết quả P1 | Tham chiếu đúng lần kiểm tra và chứng từ liên quan |
| Phiên bản quy tắc | D3 | Gắn bộ quy tắc có hiệu lực khi chọn cấp |
| Nhận diện/thời điểm định tuyến | P2 ghi nhận | Sinh và ghi theo quy ước đã xác nhận để truy vết |

Không điền một trường bằng dữ liệu hiện tại của phiếu nếu mục tiêu là giải thích quyết định tại lần gửi cũ. Khi nội dung phiếu được sửa, căn cứ lịch sử vẫn phải chỉ được dữ liệu nào đã dùng.

## 7. P4 — Tổng hợp chỉ số có nguồn gốc rõ

R4 yêu cầu đo nhưng chưa quy định công thức. Hai định nghĩa dưới đây là **đề xuất cần xác nhận**, kèm dữ liệu cần có ở đầu vào P4.

### 7.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Nguồn hai mốc là D2 và phải thuộc cùng một lượt. Ví dụ giả lập: vào hàng lúc 09:10, bắt đầu xử lý đúng cấp lúc 09:40 cùng ngày thì chờ 30 phút theo thời gian liên tục.

Thời điểm gửi phiếu chưa chắc là thời điểm vào hàng, nhất là phiếu từng bị trả lại. Thời điểm phê duyệt cuối cùng cũng không thay mốc bắt đầu xử lý. Cần chốt thời gian liên tục hay giờ làm việc, múi giờ, cách tạo lượt mới và cách xử lý lượt rời hàng vì lý do khác.

Lượt chưa bắt đầu có thể được báo tuổi chờ tại thời điểm chốt theo định nghĩa đã chọn, không tự ghi bằng 0. Mốc thiếu hoặc đảo ngược là dữ liệu cần xử lý; không âm thầm tính như một thời gian hợp lệ.

### 7.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

P4 cần dữ liệu từ D1 để xác định lần đầu, nội dung và điều kiện khi đó, cấp thực tế được chọn; cần căn cứ quy tắc tương ứng từ lịch sử hoặc D3 để đối chiếu. Không dùng cấp hiện tại sau sửa thay cho cấp lần đầu.

Ví dụ giả lập: 4 phiếu đủ điều kiện được định tuyến lần đầu, 1 phiếu sai cấp thì tỷ lệ là 25%. Nếu có thêm 1 phiếu thiếu chứng từ vẫn bị đưa vào hàng, báo riêng là vi phạm điều kiện tiếp nhận; không thêm vào mẫu số 4 theo định nghĩa trên. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá tỷ lệ, không mặc nhiên là 0%.

Đầu ra F06 nên giữ kỳ đo, tập dữ liệu đủ điều kiện, tử số/mẫu số, kết quả và các nhóm chưa đánh giá được. Chỉ gửi một con số phần trăm sẽ làm người đọc khó biết nó được tính từ đâu.

## 8. Kiểm tra tính đầy đủ của sơ đồ

### 8.1. Đầu vào có giải thích được đầu ra không?

Với mỗi tiến trình, đọc theo câu: “Từ những đầu vào và dữ liệu tham chiếu này, có thể tạo ra các đầu ra đã vẽ bằng quy tắc đã biết không?”

Những lỗi thường gặp gồm tiến trình nhận dữ liệu mà không có đầu ra, tạo đầu ra không có nguồn, hoặc có đầu vào nhưng không đủ căn cứ cho kết quả. Quy ước DFD cũng đặt tiến trình giữa tác nhân và kho hoặc giữa hai kho, thay vì cho dữ liệu đi trực tiếp không qua hoạt động xử lý. Xem [Visual Paradigm: quy tắc và lỗi DFD](https://www.visual-paradigm.com/guide/data-flow-diagram/what-is-data-flow-diagram/).

| Dấu hiệu trong sơ đồ | Vấn đề | Cách làm rõ |
|---|---|---|
| P2 chỉ nhận số tiền nhưng tạo kết luận đủ chứng từ | Không có nguồn cho kết luận | Nhận căn cứ từ P1 hoặc bổ sung nguồn đánh giá phù hợp |
| P4 tạo thời gian chờ nhưng không đọc mốc vào hàng | Thiếu đầu vào để tính | Bổ sung dữ liệu lượt chờ và liên kết đúng lượt |
| Người gửi nối thẳng vào D1 | Thiếu hoạt động tiếp nhận/kiểm tra | Thể hiện tiến trình chịu trách nhiệm và dữ liệu lưu |
| D1 nối thẳng D2 | Không rõ việc gì biến lịch sử phiếu thành lượt chờ | Thể hiện tiến trình tạo lượt và điều kiện đầu vào |
| P1 nhận mọi phiếu, chỉ vẽ đầu ra đủ điều kiện | Không có đường giải thích phiếu sai | Bổ sung kết quả trả lại và dấu vết tương ứng |
| Một mũi tên “thành công” đi tới người gửi | Không biết thành công ở bước nào | Nêu đã nhận, đã kiểm tra hay đã vào hàng; kiểm tra bằng chứng |

Đầu ra không nhất thiết gửi cho một người dùng: ghi kết quả vào kho cũng là một luồng ra. Không vẽ thêm một thông báo không cần thiết chỉ để hình có mũi tên.

### 8.2. Cân bằng luồng cha–con

Đối chiếu mô hình chính:

| Luồng ngữ cảnh | Vị trí ở phần phân rã | Kết luận cần giữ |
|---|---|---|
| F01 | Người gửi → P1 | Nội dung lần gửi không mất các phần cần kiểm tra |
| F02 | P1 → người gửi qua F02a; P3 → người gửi qua F02b | Hai nhóm kết quả giải thích đầu ra ngữ cảnh |
| F03 | Người duyệt → P3 | Các yêu cầu xem/bắt đầu có biến thể rõ |
| F04 | P3 → người duyệt | Danh sách và kết quả thao tác phù hợp yêu cầu |
| F05 | Người xem báo cáo → P4 | Kỳ và phạm vi đo đi vào phép tổng hợp |
| F06 | P4 → người xem báo cáo | Báo cáo có số liệu và giới hạn dữ liệu |

F07, F08 và các luồng đọc/ghi kho là nội bộ nên không cần xuất hiện như trao đổi bên ngoài ở sơ đồ ngữ cảnh. Nếu sơ đồ con thêm luồng “gửi yêu cầu thanh toán tới ngân hàng”, đó là trao đổi mới ngoài phạm vi cha đang có: phải xác nhận mở phạm vi và cập nhật cha, hoặc đưa sang mô hình khác.

Cân bằng không có nghĩa số mũi tên ở hai mức phải bằng nhau. Một gói đầu ra có thể được tách thành các biến thể hoặc phần dữ liệu, miễn có ánh xạ nội dung đầy đủ và không làm thay đổi nghĩa nghiệp vụ.

### 8.3. Giữ nhận diện xuyên suốt

Một kết quả kiểm tra, quyết định cấp, lượt chờ và dòng báo cáo cần nối lại được với mã phiếu/lần gửi phù hợp. Nếu định danh bị mất ở một điểm biến đổi, có thể không đối soát được kết quả dù mỗi phần riêng lẻ trông đúng.

Khi một hệ thống đổi mã, cần nêu nguồn ánh xạ và cách xử lý không tìm thấy hoặc trùng mã. Không ghép hai phiếu hoặc hai người chỉ vì cùng tên hoặc cùng số tiền.

## 9. Ví dụ độc lập: luồng sự kiện API giao hàng

Tình huống được cung cấp yêu cầu đối soát sự kiện API giao hàng đến sai thứ tự, gửi trùng hoặc thất lạc theo **mã vận đơn và mã sự kiện**. Đây là phạm vi khác với phiếu duyệt; không đưa ngưỡng 20 triệu vào luồng giao hàng.

### 9.1. Tách nhận thông điệp và cập nhật nghiệp vụ

Một phân rã đề xuất:

| Điểm xử lý | Đầu vào và nguồn | Đầu ra/đích | Câu hỏi cần làm rõ |
|---|---|---|---|
| G1: Ghi nhận lần tiếp nhận | Thông điệp từ đối tác, thời điểm hệ thống nhận | Dấu vết thông điệp và kết quả đọc dữ liệu | Thiếu mã hoặc sai định dạng được phản hồi thế nào? |
| G2: Nhận diện sự kiện | Mã vận đơn, mã sự kiện, nội dung và lịch sử đã nhận | Sự kiện mới, bản trùng cùng nội dung hoặc xung đột | Phạm vi duy nhất của mã; so sánh nội dung nào? |
| G3: Dựng trạng thái vận đơn | Sự kiện có căn cứ, lịch sử và quy tắc vòng đời | Trạng thái hiện tại, lịch sử, kết quả có/không có tác động | Căn cứ thứ tự và sự kiện điều chỉnh được quy định ra sao? |
| G4: Đối soát thiếu sự kiện | Lịch sử nhận, dữ liệu từ nguồn và kỳ vọng đã thống nhất | Danh sách chênh lệch/cần kiểm tra | Sự kiện nào phải có và khi nào đủ điều kiện kết luận thiếu? |

Nhận thêm một bản trùng có thể tạo thêm dấu vết tiếp nhận nhưng không được tự tạo lại tác động nghiệp vụ, chẳng hạn thông báo giao hàng lần hai. Lưu thông điệp gốc hoặc bằng chứng thích hợp giúp kiểm tra việc ánh xạ và xử lý sau này; cách lưu và thời hạn là quyết định cần thống nhất.

### 9.2. Điểm biến đổi phải giữ nghĩa của dữ liệu

Ví dụ ánh xạ giả lập, chưa phải hợp đồng của một đối tác cụ thể:

| Thông tin nhận | Xử lý đề xuất | Điều cần giữ |
|---|---|---|
| Mã vận đơn | Giữ là định danh theo hợp đồng, có thể kèm nguồn | Không tự bỏ số 0 đầu bằng chuyển thành số |
| Mã sự kiện | Ghép với mã vận đơn để đối soát theo đề bài | Không dùng riêng trạng thái hoặc số tiền làm khóa |
| Mã trạng thái của đối tác | Ánh xạ qua bảng nghĩa đã xác nhận | Mã chưa biết không mặc nhiên là đã giao |
| Thời điểm phát sinh | Diễn giải theo múi giờ/định dạng nguồn đã thống nhất | Phân biệt với thời điểm tiếp nhận |
| Bản gửi lại | So nhận diện và nội dung với kết quả đã có | Không ghi đè bản cũ bằng nội dung khác mà không xử lý xung đột |

Nếu nhiều đối tác có thể dùng cùng mã, cần khai thác thêm phạm vi nhận diện và nguồn trước khi áp dụng cặp mã trên toàn hệ thống. Đề bài yêu cầu đối soát theo mã vận đơn và mã sự kiện; nó không tự bảo đảm hai trường đó duy nhất trên mọi đối tác.

### 9.3. Một chuỗi đến sai thứ tự và gửi trùng

Dữ liệu dưới đây là ví dụ bổ sung. Giả sử đối tác đã xác nhận tuyến đơn giản “đang vận chuyển → đã giao” và các mốc phát sinh có ý nghĩa đáng tin cậy theo hợp đồng:

| Lần nhận | Vận đơn | Sự kiện | Nội dung | Phát sinh | Nhận tại hệ thống |
|---|---|---|---|---|---|
| 1 | VD-01 | E-02 | Đã giao | 10:00 | 10:01 |
| 2 | VD-01 | E-01 | Đang vận chuyển | 09:00 | 10:03 |
| 3 | VD-01 | E-02 | Cùng nội dung đã giao của lần 1 | 10:00 | 10:05 |

Có ba lần tiếp nhận nhưng hai cặp mã sự kiện phân biệt. Lần 2 bổ sung thông tin xảy ra trước; không tự làm lùi trạng thái hiện tại chỉ vì nhận sau. Lần 3 không gây tác động nghiệp vụ mới của E-02.

Trong hệ thống thật, thời điểm phát sinh chưa chắc là căn cứ duy nhất hoặc đủ để sắp thứ tự. Cần chốt số thứ tự/phiên bản nếu có, độ tin cậy của nguồn, quy tắc điều chỉnh và trạng thái được phép. Không tự xếp mọi trạng thái theo một thang tăng mãi, vì có thể có giao thất bại, giao lại hoặc hoàn hàng.

Không thể kết luận E-03 thất lạc chỉ vì đang có E-01 và E-02. Cần có căn cứ sự kiện phải được gửi từ nguồn nào và đã qua điều kiện chờ/đối soát đã thỏa thuận. Nếu nguồn có API lịch sử hoặc tệp đối soát, phải thêm trao đổi đó vào đúng ranh giới và đặc tả; không vẽ G4 tạo danh sách “mất sự kiện” mà không có nguồn kỳ vọng.

## 10. Bài tập thực hành

Làm các nhiệm vụ dưới đây trước khi đọc phần tự đối chiếu. Không yêu cầu viết chương trình hoặc chạy truy vấn.

### Bài 1. Xác định ranh giới và thành phần

Chọn ranh giới ứng dụng tiếp nhận phiếu. Phân loại người gửi, kho lịch sử phiếu, “chọn cấp duyệt”, “phiếu đủ điều kiện” và người xem báo cáo vào bốn nhóm thành phần. Giải thích vì sao một nhân viên trong cùng công ty vẫn có thể là tác nhân bên ngoài ranh giới này.

### Bài 2. Viết danh mục luồng

Đặc tả F07 và F08 theo mẫu: nguồn, đích, tập thông tin, nhận diện xuyên suốt, điều kiện được tạo và bằng chứng nghiệm thu. Chỉ ra trường nào có nguồn từ đầu vào, trường nào được suy ra và trường nào cần dữ liệu tham chiếu.

### Bài 3. Theo dữ liệu qua các điểm biến đổi

Các phiếu sau được gửi độc lập; tình trạng chứng từ đã xác định:

| Phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| A | 0 | Thiếu |
| B | 19.999.999 | Thiếu |
| C | 19.999.999 | Đủ |
| D | 20.000.000 | Đủ |
| E | 20.000.000,5 | Đủ |

E là số có phần thập phân. Với từng phiếu, nêu đầu ra P1, có đi vào F07/F08 không và có lượt chờ không. Không làm tròn giá trị.

### Bài 4. Tìm lỗi mô hình

Một nhóm vẽ người gửi nối trực tiếp vào D1; D1 nối thẳng D2; P2 chỉ nhận số tiền rồi trả “đủ chứng từ, đã vào hàng”. Một sơ đồ con khác thêm ngân hàng nhận yêu cầu thanh toán dù ngữ cảnh chỉ có F01–F06.

Nêu lỗi của từng điểm và cách sửa. Có thể dùng số thứ tự P1, P2 để thay đặc tả thứ tự kiểm tra không?

### Bài 5. Đối soát API

Dùng ba dòng VD-01 ở mục 9. Nêu số lần tiếp nhận và số sự kiện khác nhau theo cặp mã. Chỉ ra kết quả lần 2, lần 3 và dữ liệu cần có để kết luận thiếu sự kiện. Nếu cùng cặp mã E-02 nhưng nội dung thay đổi, có thể coi là bản trùng giống hệt không?

### Bài 6. Đầu vào cho báo cáo

Một lượt vào hàng 09:10, bắt đầu xử lý 09:40 cùng ngày. Có 4 phiếu đủ điều kiện định tuyến lần đầu, 1 phiếu sai cấp đã được sửa; có thêm 1 phiếu thiếu chứng từ vẫn vào hàng.

Tính thời gian chờ liên tục và tỷ lệ sai cấp theo định nghĩa mục 7. Nêu cách báo phiếu thiếu chứng từ. Chỉ giữ cấp hiện tại và thời điểm duyệt cuối cùng có đủ để tái tạo hai phép đo không?

## 11. Tự đối chiếu

### Bài 1

Người gửi và người xem báo cáo là tác nhân nguồn/đích. Kho lịch sử phiếu là kho dữ liệu. Chọn cấp duyệt là tiến trình. Phiếu đủ điều kiện là tên luồng, còn tập thông tin và điều kiện của nó cần được định nghĩa.

Tác nhân được xác định theo ranh giới ứng dụng, không theo quan hệ nhân sự với doanh nghiệp. Nếu mở rộng phạm vi tới quy trình thủ công của bộ phận, cần xem lại cách phân loại và mô hình tương ứng.

### Bài 2

F07 đi từ P1 tới P2, giữ mã phiếu/lần gửi, số tiền đã kiểm tra, căn cứ chứng từ đủ và kết quả điều kiện. Chỉ được tạo khi qua R1 rồi R2. F08 đi từ P2 tới P3, bổ sung cấp thực tế được chọn, nhận diện/thời điểm định tuyến và phiên bản quy tắc để tạo lượt chờ.

Mã phiếu, lần gửi và số tiền đến từ nội dung liên quan; căn cứ đủ điều kiện do P1 tạo/ghi nhận theo quy trình kiểm tra; cấp do P2 suy ra từ số tiền và quy tắc tham chiếu. Cần ca số tiền sai, thiếu chứng từ, dưới ngưỡng và đúng ngưỡng để chứng minh điều kiện tạo luồng. Chỉ xem hai mũi tên trên sơ đồ chưa đủ nghiệm thu.

### Bài 3

| Phiếu | Kết quả P1 | F07/F08 | Lượt chờ |
|---|---|---|---|
| A | Cần sửa số tiền | Không có | Không có |
| B | Cần bổ sung chứng từ | Không có | Không có |
| C | Đủ điều kiện | F07 có căn cứ; F08 chọn trưởng bộ phận | Có sau khi tạo hàng thành công |
| D | Đủ điều kiện | F07 có căn cứ; F08 chọn giám đốc | Có sau khi tạo hàng thành công |
| E | Cần sửa số tiền vì không nguyên | Không có | Không có |

A dừng ở điều kiện số tiền, không được chọn trưởng bộ phận vì “dưới 20 triệu”. B chưa được chọn cấp dù số tiền hợp lệ. D tại đúng 20 triệu thuộc giám đốc. Mô tả kết quả cho người gửi phải khớp bằng chứng lưu và tình trạng tạo hàng thực tế.

### Bài 4

Người gửi phải qua tiến trình tiếp nhận thay vì nối trực tiếp vào kho trong DFD đang dùng. Việc từ lịch sử phiếu tạo lượt chờ cần tiến trình có trách nhiệm và điều kiện rõ. P2 thiếu căn cứ chứng từ và thiếu bằng chứng tạo hàng, nên không thể tự tạo kết luận “đủ chứng từ, đã vào hàng” từ số tiền.

Trao đổi với ngân hàng là mở rộng qua ranh giới: cần xác nhận và cập nhật mô hình cha hoặc chuyển sang phạm vi khác. Mã tiến trình không thay thứ tự nghiệp vụ; thứ tự số tiền → chứng từ → cấp duyệt vẫn phải có trong đặc tả xử lý hoặc mô hình điều khiển phù hợp.

### Bài 5

Có ba lần tiếp nhận, hai cặp mã sự kiện. Lần 2 là thông tin phát sinh trước đến muộn trong giả định của ví dụ; lưu lịch sử và dựng trạng thái theo quy tắc đã thống nhất, không tự lùi vì thời điểm nhận mới hơn. Lần 3 liên kết sự kiện E-02 đã có, không có tác động nghiệp vụ mới.

Muốn kết luận thiếu phải có nguồn kỳ vọng, sự kiện bắt buộc và điều kiện chờ/đối soát đã xác nhận. Cùng cặp mã nhưng khác nội dung là xung đột cần xử lý theo hợp đồng, không phải bản trùng giống hệt.

### Bài 6

Thời gian chờ là 30 phút. Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`, dù lỗi đã sửa. Phiếu thiếu chứng từ vẫn vào hàng là vi phạm điều kiện tiếp nhận, báo riêng và không thêm vào mẫu số 4.

Cấp hiện tại không cho biết cấp chọn sai lần đầu. Thời điểm duyệt cuối cùng không phải mốc bắt đầu xử lý. Cần lịch sử định tuyến và hai mốc của đúng lượt chờ, cùng điều kiện/phạm vi đo để tính lại.

## 12. Bàn giao mô hình để người khác kiểm tra lại được

Bộ bàn giao có thể gồm câu phạm vi, sơ đồ ngữ cảnh, các sơ đồ phân rã có ánh xạ cân bằng, danh mục luồng, đặc tả điểm biến đổi và ca vào–ra. Ghi rõ dữ kiện bắt buộc, giả định và câu hỏi chưa có đáp án.

Khi rà soát cùng nghiệp vụ và nhóm phát triển, chọn một mã phiếu hoặc một cặp mã sự kiện rồi đi theo từng luồng: thông tin đã nhận là gì, quy tắc nào áp dụng, đầu ra được tạo từ đâu, lưu bằng chứng ở đâu và người nhận hiểu kết quả thế nào. Nếu không nối được một kết quả tới nguồn và phép biến đổi, đó là chỗ cần làm rõ trước khi dùng mô hình để nghiệm thu hoặc thiết kế tích hợp.