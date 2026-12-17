# Theo dõi khoản chưa được xác nhận bên chi trả

> **Trọng tâm bài học:** “Chưa xác định bên chịu” là một ngăn phân bổ nội bộ, không phải người trả tiền, không phải khoản nợ của người bệnh và không phải khoản nợ của một tổ chức dự kiến. **Nguyên tắc cốt lõi:** Chỉ chuyển phần tiền khỏi `UNDETERMINED` bằng quyết định có hiệu lực, đúng phiên bản và đúng quyền; theo dõi tiền chưa áp dụng ở ngăn riêng để không làm sai số dư đã xác nhận.

## Mục tiêu học tập

- Phân biệt phần phí chưa phân định `U`, số dư đã xác nhận `D` và tiền chưa áp dụng `C` trên cùng một lượt khám giả lập.
- Tính và kiểm chứng `N = A + U`, `A = S + D` trong trạng thái không áp dụng vượt và không còn khoản chờ xử lý ngược.
- Thiết kế sổ theo dõi có liên kết dòng phí, phiên bản, đề xuất và quyết định mà không tạo bên chịu giả cho `UNDETERMINED`.
- Đặc tả nhánh phê duyệt một phần, thay đổi phiên bản và thông điệp lặp với kết quả số tiền kiểm thử được.
- Kiểm tra quyền truy cập và dấu vết khi gộp hồ sơ, hủy dịch vụ đã thu tiền hoặc điều chỉnh phiên bản kết quả mà không tự đổi trách nhiệm chi trả.

## 1. Bài toán nghiệp vụ và giới hạn

Trong vận hành viện phí, một khoản dịch vụ đã có giá trị không đồng nghĩa đã xác định được ai chịu khoản đó. Một lượt khám có thể còn chờ đối chiếu hồ sơ, chờ quyết định phân bổ nội bộ hoặc có hai đề xuất trái nhau. Nếu hệ thống mặc định phần chưa rõ thuộc về người bệnh, báo cáo sẽ biến một vấn đề **chưa phân định trách nhiệm** thành một khoản **đã có bên chịu nhưng chưa thanh toán**.

Bài học này dùng một mô hình phân bổ giả lập để phân tích ba câu hỏi:

1. Hiện còn bao nhiêu tiền chưa được xác nhận bên chi trả?
2. Đã có bên nào được xác nhận chịu tiền nhưng còn số dư chưa thanh toán?
3. Chứng cứ và quyết định nào đã làm một khoản chuyển từ nhóm thứ nhất sang nhóm thứ hai?

Các mã và số tiền dưới đây hoàn toàn giả lập. Quy tắc phê duyệt là giả định của bài tập, không phải điều khoản bảo hiểm, quy định thanh toán, hướng dẫn thu tiền, tư vấn tài chính hay pháp lý. Bài chỉ phân tích dữ liệu và quy trình vận hành, không hướng dẫn chẩn đoán hoặc điều trị.

Kiến thức BA cơ bản đã có trong BUSINESS_ANALYSIS. Ở đây chỉ tập trung vào việc nhận diện đối tượng y tế, phân bổ viện phí, đối chiếu số dư, xử lý ngoại lệ và truy vết thay đổi.

## 2. Đặt đúng khoản tiền vào đúng đối tượng

Không dùng một mã “hồ sơ” chung cho mọi hoạt động:

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `HS-DEM-01` | Nhận diện người bệnh giả lập | Cùng người bệnh không có nghĩa mọi khoản đều cùng bên chịu |
| Lịch hẹn `LH-DEM-01` | Dự kiến thời gian và nguồn lực | Hai lịch hẹn không tự tạo hai lượt dịch vụ có tính phí |
| Lượt khám `LK-DEM-01` | Một lần tiếp nhận/vận hành cụ thể | Đóng lượt không chứng minh đã phân định hết viện phí |
| Chỉ định `CD-DEM-01` | Yêu cầu thực hiện dịch vụ | Có chỉ định không tự chứng minh dịch vụ đã thực hiện hay khoản phí hợp lệ |
| Kết quả `KQ-DEM-01/v1` | Đầu ra của dịch vụ trong phạm vi quản lý | Có kết quả không xác nhận trách nhiệm chi trả |
| Dòng phí `DP-DEM-01` | Giá trị cần theo dõi cho một dịch vụ | Trạng thái phân bổ không thay thế trạng thái thực hiện dịch vụ |
| Phân bổ `PB-DEM-01/v1` | Một phần số tiền được gắn vào bên chịu hoặc ngăn chưa phân định | Một đề xuất chưa duyệt không phải trách nhiệm đã xác nhận |
| Giao dịch tiền `GT-DEM-01` | Sự kiện tiền đã được hệ thống xác nhận và liên kết | Tiền có trong hệ thống không mặc nhiên đã được phân bổ vào khoản đang xét |

Một dòng phí có thể có nhiều phần phân bổ. Chẳng hạn, giá trị 1.000.000 đồng có thể gồm người bệnh đã được xác nhận chịu 300.000 đồng, tổ chức mô phỏng A đã được xác nhận chịu 400.000 đồng và 300.000 đồng còn ở ngăn chưa phân định.

Không dùng tỷ lệ hay cơ chế quyền lợi bảo hiểm thực tế để suy ra các phần này. Giá trị phân bổ trong bài là dữ kiện mô phỏng đã được cấp có thẩm quyền của mô hình chấp thuận.

## 3. Bốn trục trạng thái phải tách rời

### 3.1. Tính hiệu lực của dòng phí

Theo dõi dòng phí đang hiệu lực, đã hủy hoặc đã có điều chỉnh. Mỗi điều chỉnh phải liên kết về dòng gốc và phiên bản liên quan.

Một khoản đang được xem xét bên chịu vẫn có thể bị hủy vì dịch vụ không còn trong phạm vi tính phí của tình huống giả lập. Khi đó phải cập nhật giá trị nền trước khi tính lại phần phân bổ.

### 3.2. Tình trạng phân định trách nhiệm

Trong mô hình này, mỗi phần giá trị hiện hành thuộc đúng một trong hai ngăn:

- **Đã xác nhận:** Có bên chịu cụ thể, số tiền, quyết định được duyệt và phiên bản có hiệu lực.
- **Chưa phân định:** Chưa có quyết định đủ điều kiện để gắn trách nhiệm cho một bên cụ thể.

Với phần chưa phân định, dùng mã ngăn nội bộ `UNDETERMINED`. Trường `confirmed_payer_id` phải rỗng. Có thể lưu danh sách bên được đề xuất trong dữ liệu xử lý hồ sơ, nhưng không đưa họ vào cột “bên chịu đã xác nhận”.

`UNDETERMINED` không được tạo thành một khách hàng, một tổ chức bảo lãnh hoặc một đối tượng có số dư nợ. Nó chỉ giúp bảo toàn tổng phân bổ và hiển thị phần trách nhiệm chưa được quyết định.

### 3.3. Tình trạng tiền của phần đã xác nhận

Đối với phần đã có bên chịu, theo dõi số tiền hiệu lực, số tiền đã được áp vào khoản và số dư chưa thanh toán. “Chưa thanh toán” chưa đồng nghĩa “quá hạn”: muốn xác định quá hạn còn cần dữ kiện hạn tương ứng, nằm ngoài tình huống này.

Nếu có tiền chưa gắn với phân bổ hợp lệ, nó nằm ở ngăn **tiền chưa áp dụng**, không tự giảm số dư của một bên được dự kiến.

### 3.4. Tiến độ xử lý phần chưa phân định

Các nhãn dưới đây phục vụ điều phối công việc, không thay đổi bản chất khoản tiền:

| Nhãn xử lý | Ý nghĩa |
|---|---|
| Mới ghi nhận | Đã nhận diện phần chưa phân định |
| Chờ dữ kiện | Thiếu dữ kiện cụ thể để đưa ra đề xuất |
| Đang đối chiếu | Người xử lý đang kiểm tra các liên kết và phiên bản |
| Có đề xuất | Có phương án nhưng chưa được duyệt |
| Chờ phê duyệt | Đã gửi bộ dữ kiện và phương án cho người có quyền |
| Cần làm rõ xung đột | Có nguồn dữ kiện hoặc đề xuất không thống nhất |
| Đã giải quyết | Một phần hoặc toàn bộ giá trị đã được chuyển bằng quyết định hiệu lực |

Một hồ sơ xử lý có thể “đã giải quyết một phần” nhưng vẫn còn số tiền chưa phân định. Không dùng nhãn đóng phiếu để thay cho điều kiện số dư.

## 4. Quy tắc phân bổ và đối chiếu

### 4.1. Các đại lượng

Trong một phạm vi và cùng một thời điểm chốt:

- `N`: Tổng phí thuần đang có hiệu lực sau các điều chỉnh hợp lệ.
- `A`: Tổng giá trị đã xác nhận bên chịu.
- `U`: Tổng giá trị còn trong ngăn chưa phân định.
- `S`: Tổng tiền đã áp dụng ròng cho các phân bổ đã xác nhận, sau phần hoàn hoặc đảo áp dụng liên quan.
- `D`: Số dư chưa thanh toán của các phân bổ đã xác nhận.
- `C`: Tiền hiện chưa áp dụng vào phân bổ nào.
- `R`: Khoản đang chờ hoàn hoặc xử lý ngược, nếu có, được theo dõi riêng.

Trong trạng thái không có phân bổ vượt và không có khoản chờ xử lý ngược:

```text
N = A + U
A = S + D
N = S + D + U
```

Các đẳng thức không có nghĩa `U` là nợ. Chúng chỉ giải thích vì sao tổng phí chưa được bao phủ hết bởi phần tiền đã áp dụng và số dư của các bên đã xác nhận.

Nếu `C > 0`, không dùng `N - (S + C)` để kết luận số nợ. Khoản tiền chưa áp dụng chưa có liên kết đủ điều kiện với bên chịu hoặc dòng phí cụ thể.

### 4.2. Các chốt kiểm soát

1. Mỗi phần giá trị chỉ được tính một lần ở phiên bản hiện hành.
2. Tổng phân bổ hiện hành của một dòng phí bằng giá trị thuần hiện hành của dòng đó.
3. Một phần không đồng thời vừa là `CONFIRMED` vừa là `UNDETERMINED`.
4. Phân bổ đã xác nhận bắt buộc có mã bên chịu và quyết định hiệu lực; ngăn chưa phân định không có bên chịu đã xác nhận.
5. Một đề xuất 500.000 đồng không làm `U` giảm cho đến khi quyết định được duyệt và ghi nhận thành công.
6. Sự kiện phê duyệt lặp lại không được tạo hai phân bổ.
7. Khi nguồn phí hoặc phiên bản căn cứ thay đổi, đề xuất cũ phải được kiểm tra lại trước khi có hiệu lực.
8. Không bù trừ khoản chưa phân định với tiền của lượt khác chỉ vì cùng hồ sơ người bệnh.
9. Không lấy tổng tuổi xử lý khoản chưa phân định làm tuổi nợ của người bệnh.
10. Chênh lệch âm hoặc áp dụng vượt không được ép về 0 để làm đẹp báo cáo. Phải đưa vào danh sách sai lệch cần kiểm tra.

Nếu có `R`, khoản tiền chờ hoàn và trạng thái giao dịch phải hiện rõ. Không áp dụng máy móc công thức đối chiếu tiền của một trạng thái đã hoàn tất cho trạng thái còn đang chuyển tiếp.

## 5. Dữ liệu tối thiểu của sổ theo dõi

Có thể biểu diễn thành ba nhóm dữ liệu liên kết.

### 5.1. Phần phân bổ

| Trường | Mục đích |
|---|---|
| `allocation_part_id` | Nhận diện ổn định phần tiền đang theo dõi |
| `charge_line_id`, `charge_version` | Dòng phí và phiên bản làm căn cứ |
| `encounter_id` | Phạm vi lượt khám cụ thể |
| `allocation_version` | Phân biệt lịch sử với bản đang hiệu lực |
| `allocation_kind` | `CONFIRMED` hoặc `UNDETERMINED` |
| `confirmed_payer_id` | Chỉ có khi đã xác nhận bên chịu |
| `amount`, `currency` | Số tiền và đơn vị, trong bài dùng đồng nguyên |
| `effective_from`, `superseded_by` | Thời điểm hiệu lực và liên kết bản thay thế |
| `decision_id` | Quyết định làm căn cứ nếu đã xác nhận |

### 5.2. Phiếu xử lý

Lưu mã phiếu, phần phân bổ liên quan, lý do chưa phân định, dữ kiện còn thiếu, người chịu trách nhiệm xử lý, nhóm phối hợp, mốc xử lý nội bộ và thời điểm có tiến triển thực chất gần nhất.

Lý do nên đủ cụ thể, chẳng hạn:

- Chưa đối chiếu được liên kết dịch vụ với lượt khám đúng.
- Hai phiên bản đề xuất có số tiền khác nhau.
- Dòng phí đã điều chỉnh nhưng bộ đề xuất vẫn trỏ phiên bản cũ.
- Cần người có quyền xác nhận việc chuyển trách nhiệm.
- Liên kết hồ sơ trùng đang chờ quyết định của người có thẩm quyền.

Trường “người xử lý” là trách nhiệm công việc, không phải người có nghĩa vụ chịu tiền. Không gộp hai ý nghĩa vào một cột “người chịu trách nhiệm”.

### 5.3. Dấu vết quyết định

Mỗi lần chuyển ngăn phải lưu:

- Phần tiền trước và sau thay đổi.
- Dòng phí, lượt và phiên bản căn cứ.
- Đề xuất, lý do, mã chứng cứ tham chiếu.
- Người đề xuất, người phê duyệt và phạm vi quyền.
- Thời điểm ghi nhận, thời điểm hiệu lực.
- Khóa chống ghi lặp và quan hệ với quyết định bị thay thế, nếu có.

Chỉ lưu dữ kiện cần thiết cho công việc. Bảng theo dõi viện phí không cần chép nội dung chuyên môn của kết quả hoặc dữ liệu nhận diện ngoài nhu cầu phân quyền của người xem.

## 6. Luồng xử lý một phần chưa phân định

```mermaid
flowchart TD
    A[Phát hiện phần phí chưa rõ bên chịu] --> B[Kiểm tra dòng phí và phiên bản hiệu lực]
    B --> C{Dữ kiện nhất quán?}
    C -->|Không| D[Giữ ở ngăn chưa phân định và ghi rõ vướng mắc]
    C -->|Có| E[Lập đề xuất phân bổ]
    E --> F{Đủ quyền duyệt và đúng phiên bản?}
    F -->|Không| D
    F -->|Có| G[Phê duyệt quyết định]
    G --> H[Ghi phiên bản phân bổ mới trong một lần cập nhật nhất quán]
    H --> I[Đối chiếu tổng tiền và lưu dấu vết]
    I --> J{Còn số tiền chưa phân định?}
    J -->|Có| K[Tiếp tục theo dõi phần còn lại]
    J -->|Không| L[Đóng phiếu khi đủ điều kiện]
```

### Bước 1: Ghi nhận đúng phạm vi

Tạo phần `UNDETERMINED` ở cấp dòng phí hoặc phần dòng phí, liên kết với lượt cụ thể. Không ghi một tổng tiền vô chủ chỉ gắn với tên người bệnh.

### Bước 2: Kiểm tra căn cứ

Đối chiếu trạng thái dịch vụ, giá trị dòng phí, liên kết chỉ định, lịch sử điều chỉnh và quyết định phân bổ đang hiệu lực. Nếu hệ thống phát hiện lịch hẹn trùng, không coi đó là lý do để cộng thêm hoặc xóa bớt phí khi chưa kiểm tra dịch vụ thực tế trong tình huống.

### Bước 3: Đưa ra đề xuất, chưa thay số dư chính thức

Đề xuất có thể chia một phần cho nhiều bên hoặc chỉ giải quyết một phần số tiền. Mỗi phương án phải chỉ rõ số tiền và căn cứ. Người lập đề xuất không được tự làm dữ liệu “đã xác nhận” thay cho bước phê duyệt được giả định trong bài.

### Bước 4: Ghi nhận quyết định có kiểm soát

Tại thời điểm có hiệu lực, hệ thống kiểm tra phiên bản phí và phân bổ vẫn như lúc lập phương án. Nếu đã thay đổi, đưa về đối chiếu lại.

Việc giảm `U` và tăng các phần `A` phải được ghi nhận nhất quán. Không để một báo cáo thấy `U` đã giảm nhưng chưa có phần nhận tương ứng; cũng không để bản cũ và bản mới cùng được tính vào tổng hiện hành.

### Bước 5: Kiểm tra sau chuyển ngăn

Đối chiếu lại `N = A + U`; kiểm tra từng bên đã xác nhận và mọi liên kết tiền đang áp dụng. Nếu không có sự kiện tiền mới, chuyển phân bổ không được tự tạo giao dịch tiền.

Đóng phiếu chỉ khi số tiền chưa phân định của phạm vi phiếu bằng 0, các quyết định đã ghi nhận thành công và không còn lỗi đối chiếu chưa xử lý. Nếu phiếu được đóng vì hủy dòng phí, lý do phải là hủy/điều chỉnh hợp lệ, không ghi thành “đã xác nhận bên chịu”.

## 7. Ví dụ hoàn chỉnh: phần chưa rõ không phải khoản nợ

### 7.1. Dữ kiện sau khi một dịch vụ bị hủy

Lượt giả lập `LK-DEM-01` ban đầu có tổng phí 2.400.000 đồng. Dòng `DP-C` trị giá 400.000 đồng đã bị hủy bằng một điều chỉnh được duyệt. Khoản 400.000 đồng từng áp dụng vào dòng này đã có sự kiện hoàn tất hoàn tương ứng trong dữ liệu mô phỏng.

Tại mốc T1, sau khi việc hủy và hoàn đã hoàn tất:

| Dòng phí hiệu lực | Người bệnh giả lập NB-01 đã xác nhận | Tổ chức mô phỏng A đã xác nhận | Chưa phân định | Tổng |
|---|---:|---:|---:|---:|
| DP-A | 600.000 | 900.000 | 0 | 1.500.000 |
| DP-B | 0 | 0 | 500.000 | 500.000 |
| Tổng | 600.000 | 900.000 | 500.000 | 2.000.000 |

Tổ chức A là bên giả lập trong bài, không đại diện cho chính sách hay quyền lợi bảo hiểm thực tế.

Dữ kiện tiền tại T1:

- NB-01 từng có 1.000.000 đồng được áp dụng, gồm 600.000 đồng cho DP-A và 400.000 đồng cho DP-C.
- Phần 400.000 đồng liên quan DP-C đã hoàn tất hoàn; tiền áp dụng ròng của NB-01 còn 600.000 đồng.
- Tổ chức A có 300.000 đồng đã áp dụng vào DP-A.
- Có thêm 200.000 đồng tiền chưa áp dụng, được ghi nhận riêng. Bài không giả định khoản này thuộc DP-B hay thuộc bên nào trong các phân bổ.
- Không còn khoản đang chờ hoàn tại T1.

### 7.2. Kết quả đối chiếu đúng

```text
Phí thuần N                    = 2.000.000
Đã xác nhận A                  =   600.000 + 900.000 = 1.500.000
Chưa phân định U               =   500.000
Tiền đã áp dụng ròng S         =   600.000 + 300.000 =   900.000
Số dư chưa thanh toán D        =         0 + 600.000 =   600.000
Tiền chưa áp dụng C            =   200.000

N = A + U                      = 1.500.000 + 500.000
A = S + D                      =   900.000 + 600.000
N = S + D + U                  =   900.000 + 600.000 + 500.000
```

Kết luận:

- NB-01 không còn số dư chưa thanh toán trong phần đã được xác nhận.
- Tổ chức A còn số dư chưa thanh toán 600.000 đồng trong phần trách nhiệm đã được xác nhận.
- DP-B có 500.000 đồng chưa phân định; không được ghi là NB-01 nợ hoặc tổ chức A nợ.
- 200.000 đồng tiền chưa áp dụng không tự làm 500.000 đồng chưa phân định còn 300.000 đồng.
- Không có dữ kiện hạn thanh toán nên không kết luận khoản nào quá hạn.

Đối chiếu tiền toàn phạm vi, khi mọi sự kiện nêu trên đã hoàn tất:

```text
Tiền ròng được ghi nhận = 1.000.000 + 300.000 + 200.000 - 400.000
                       = 1.100.000
                       = tiền áp dụng ròng 900.000 + tiền chưa áp dụng 200.000
```

Đây là hai góc nhìn khác nhau: đối chiếu tiền không thay thế đối chiếu trách nhiệm chi trả.

### 7.3. Có đề xuất nhưng chưa được duyệt

Tại T2, một phương án đề xuất DP-B gồm NB-01 chịu 200.000 đồng và tổ chức A chịu 300.000 đồng. Phương án đang chờ duyệt.

Số chính thức vẫn giữ:

```text
A = 1.500.000; U = 500.000; S = 900.000; D = 600.000; C = 200.000
```

Bảng điều phối có thể hiển thị đề xuất 200.000/300.000, nhưng phải gắn rõ “chưa duyệt”. Báo cáo số dư không được dùng phương án đó như dữ kiện đã xác nhận.

### 7.4. Quyết định có hiệu lực, chưa có sự kiện tiền mới

Tại T3, phương án được duyệt đúng phiên bản và ghi nhận thành công. Không phát sinh áp dụng tiền hoặc giao dịch tiền mới:

| Bên/ngăn | Giá trị phân bổ hiện hành | Tiền đã áp dụng ròng | Số dư chưa thanh toán |
|---|---:|---:|---:|
| NB-01 đã xác nhận | 800.000 | 600.000 | 200.000 |
| Tổ chức A đã xác nhận | 1.200.000 | 300.000 | 900.000 |
| Chưa phân định | 0 | Không áp dụng | Không phải khoản nợ |

Khi đó `A = 2.000.000`, `U = 0`, `S = 900.000`, `D = 1.100.000`, `C = 200.000`.

Tổng số dư đã xác nhận tăng 500.000 đồng vì trách nhiệm vừa được xác định, không phải vì phát sinh dịch vụ mới hoặc tiền bị mất. Tiền chưa áp dụng vẫn ở ngăn riêng, không được tự động phân bổ theo sự trùng khớp số tiền 200.000 đồng.

### 7.5. Sản phẩm mẫu bàn giao và lý do thiết kế

Bộ đặc tả cho lượt `LK-DEM-01` gồm bảng chốt số dưới đây, bộ quy tắc quyết định và AC-01 đến AC-10 ở mục 11. T1 là đầu vào sau hủy/hoàn đã hoàn tất; T2 chỉ thêm đề xuất; T3 là đầu ra sau quyết định hiệu lực. Tại cả ba mốc, `R = 0` và không có áp dụng vượt.

| Mốc | N | A | U | S | D | C | Trạng thái phiếu DP-B |
|---|---:|---:|---:|---:|---:|---:|---|
| T1 | 2.000.000 | 1.500.000 | 500.000 | 900.000 | 600.000 | 200.000 | Chờ dữ kiện/đối chiếu |
| T2 | 2.000.000 | 1.500.000 | 500.000 | 900.000 | 600.000 | 200.000 | Chờ phê duyệt đề xuất 200.000/300.000 |
| T3 | 2.000.000 | 2.000.000 | 0 | 900.000 | 1.100.000 | 200.000 | Đóng sau kiểm tra quyết định và đối chiếu |

Bộ quy tắc dùng để kiểm thử trước khi cập nhật số chính thức:

| Điều kiện tại thời điểm ghi nhận | Kết quả phải quan sát được |
|---|---|
| Chưa có quyết định được duyệt | Giữ bảng số hiện hành T1; đề xuất ở vùng dữ liệu riêng |
| Quyết định mới đúng quyền, đúng phiên bản, chia đủ 500.000 | Ghi các phần NB-01 200.000 và tổ chức A 300.000; bản `UNDETERMINED` 500.000 hết hiệu lực trong cùng lần ghi; xuất bảng T3 |
| Chỉ duyệt 300.000 cho tổ chức A | Xuất nhánh riêng ở mục 8.1: `A = 1.800.000`, `U = 200.000`, `D = 900.000`; phiếu tiếp tục mở |
| Phiên bản DP-B không còn khớp | Không ghi quyết định dựa trên bản cũ; trả về đối chiếu và giữ dấu vết đề xuất |
| Khóa quyết định đã ghi thành công | Trả lại kết quả đã ghi, không sinh phiên bản hiệu lực hoặc phân bổ trùng |

Ví dụ dấu vết tối thiểu của nhánh T3: quyết định giả lập `QD-DEM-B1` tham chiếu `DP-B/v1`, bản phân bổ nguồn `PB-DEM-B/v1` có `UNDETERMINED = 500.000` và không có bên chịu. Hai phần đầu ra có tổng 500.000, cùng tham chiếu `QD-DEM-B1`; lịch sử giữ bản nguồn đã hết hiệu lực. Dấu vết còn ghi mã người đề xuất, mã người phê duyệt khác nhau, thời điểm hiệu lực, thời điểm ghi nhận và khóa chống lặp. Nếu khâu ghi chưa thành công trọn vẹn, vẫn giữ ảnh chụp số cũ, không công bố một nửa kết quả.

Bốn điểm phân tích thiết kế:

1. **Tách đề xuất khỏi phân bổ hiệu lực:** người xem không hiểu nhầm phương án T2 thành trách nhiệm đã xác nhận. Vì vậy số chính thức T1 và T2 bằng nhau.
2. **Chốt theo dòng phí và phiên bản:** quyết định không thể lặng lẽ áp vào một dòng phí đã đổi giá trị; nhánh lệch phiên bản được chặn trước khi đổi tổng.
3. **Ghi chuyển ngăn nhất quán và chống lặp:** bảo toàn `N = A + U` ngay ở mỗi ảnh chụp đã công bố, đồng thời tránh cộng 500.000 lần hai khi nhận lại thông điệp.
4. **Tách trách nhiệm khỏi tiền:** quyết định T3 chỉ tăng `A` và `D`, không đổi `S` hoặc `C`; việc có 200.000 tiền chưa áp dụng không chứng minh nó thuộc phần NB-01 vừa được xác nhận.

Quy tắc `UNDETERMINED` và các ký hiệu trong bài là thiết kế nội bộ của tình huống, không phải mã hoặc thuật toán do HL7 quy định. [HL7 FHIR R5 Account](https://hl7.org/fhir/R5/account.html) nêu bối cảnh theo dõi viện phí và để việc tính số dư, phân bổ trách nhiệm bên trong hệ thống viện phí; [HL7 FHIR R5 ChargeItem](https://hl7.org/fhir/R5/chargeitem.html) phân biệt dữ liệu nguồn phục vụ tính phí với giao dịch tiền. Hai nguồn giúp xác định ranh giới đối tượng, không xác nhận thay các quyết định giả lập ở trên.

## 8. Các nhánh ngoại lệ cần có trong đặc tả

### 8.1. Chỉ giải quyết một phần

Nếu chỉ 300.000 đồng của DP-B được duyệt cho tổ chức A, thì:

```text
A mới = 1.800.000
U mới =   200.000
S mới =   900.000
D mới =   900.000
```

Phần 200.000 đồng còn lại giữ nguyên ngăn chưa phân định. Phiếu không được đóng như đã xử lý hết. Nhánh này là phương án thay thế T3, không cộng tiếp vào T3.

### 8.2. Dòng phí thay đổi khi đề xuất đang chờ

Nếu DP-B được điều chỉnh từ 500.000 xuống 450.000 đồng trước khi phê duyệt, đề xuất 200.000 + 300.000 không còn khớp. Hệ thống phải đánh dấu phương án cần lập lại, bảo toàn bản cũ để truy vết và đối chiếu phân bổ với phí mới.

Không tự cắt 50.000 đồng từ phần của một bên, vì đó là một quyết định trách nhiệm khác chưa được chấp thuận.

### 8.3. Hủy dịch vụ khi còn chưa phân định

Với phần phí bị hủy hợp lệ và chưa có tiền áp dụng, giảm đồng thời giá trị phí hiệu lực và phần chưa phân định tương ứng. Ghi lý do “hủy/điều chỉnh phí”, không ghi “đã trả hết”.

Với dịch vụ đã có tiền áp dụng, trạng thái hủy, phân bổ hiệu lực và trạng thái hoàn là các dữ kiện riêng. Khi hoàn chưa hoàn tất, khoản chờ hoàn phải được nhìn thấy; không giả định tiền đã ra khỏi hệ thống chỉ vì có quyết định hủy. Bài chỉ yêu cầu theo dõi và đối chiếu các sự kiện được ghi nhận, không hướng dẫn thao tác thu hoặc hoàn tiền.

### 8.4. Hồ sơ người bệnh trùng

Hai hồ sơ nghi trùng phải đi qua bước xem xét và phê duyệt của con người trong mô hình. Việc gộp định danh không tự gộp hai lượt, xóa một dòng phí hoặc chuyển trách nhiệm chi trả.

Sau quyết định gộp, cần giữ liên kết hồ sơ nguồn, lịch sử các lượt, các phần phân bổ và quyết định đã có. Nếu có nghi vấn tính phí trùng, mở việc đối chiếu riêng thay vì xóa dấu vết để làm tổng tiền khớp.

### 8.5. Lịch hẹn trùng

Hai lịch hẹn có thể dẫn đến một lượt được thực hiện và một lịch bị hủy. Không dùng số lượng lịch hẹn làm số lượng dòng phí. Ngăn chưa phân định không phải nơi che khoản phí bị tạo trùng; cần xác minh trước khoản phí đó có thuộc tổng phí hiệu lực hay không.

### 8.6. Kết quả được điều chỉnh

Kết quả `KQ-DEM-01/v2` thay thế v1 phải giữ quan hệ phiên bản. Sự kiện sửa kết quả không tự đổi bên chịu hoặc số tiền.

Nếu một quyết định phân bổ đang tham chiếu chứng cứ đã bị thay thế, hệ thống có thể tạo nhiệm vụ rà soát liên kết. Bản phân bổ hiện hành chỉ thay đổi bằng quyết định vận hành được duyệt, không dựa trên việc suy diễn nội dung chuyên môn của kết quả.

### 8.7. Nhận thông điệp trùng hoặc không đúng thứ tự

Cùng một quyết định có thể được nhận lại; khóa chống lặp phải giữ tổng tiền không đổi. Nếu nhận thông báo áp dụng tiền trước khi phân bổ tương ứng có hiệu lực, không tự tạo trách nhiệm từ thông báo đó; ghi nhận trạng thái chờ đối chiếu theo mô hình tích hợp đã định.

### 8.8. Bên được đề xuất không chấp thuận

Việc một bên không chấp thuận phương án chỉ là dữ kiện xử lý. Nó không chứng minh người bệnh mặc nhiên phải chịu phần còn lại. Khoản đó vẫn chưa phân định cho đến khi có một quyết định khác đủ điều kiện.

Nếu một trách nhiệm đã xác nhận cần bị thu hồi, phải lưu quyết định thay thế và kiểm tra các liên kết tiền cũ. Không chỉ xóa mã bên chịu trong bản ghi đang có tiền áp dụng.

## 9. Quyền truy cập và phân tách công việc

Bảng dưới là thiết kế mô phỏng, cần được cụ thể hóa theo tổ chức triển khai:

| Vai trò | Quyền trong mô hình | Giới hạn quan trọng |
|---|---|---|
| Nhân viên theo dõi viện phí | Xem dòng phí và lập phiếu, đề xuất phân bổ trong phạm vi được giao | Không tự phê duyệt phương án của mình |
| Người đối chiếu | Kiểm tra liên kết, phiên bản và số tổng | Không sửa kết quả chuyên môn hoặc gộp hồ sơ định danh |
| Người phê duyệt phân bổ | Chấp thuận hoặc trả lại đề xuất trong phạm vi quyền | Không phê duyệt trên phiên bản căn cứ đã cũ |
| Bộ phận xử lý định danh | Xử lý hồ sơ nghi trùng theo quyền riêng | Quyết định gộp hồ sơ không thay quyết định phân bổ viện phí |
| Người xem báo cáo | Xem số tổng và chi tiết được cấp quyền | Không mặc nhiên có quyền đọc toàn bộ hồ sơ người bệnh |
| Người kiểm tra dấu vết | Đọc lịch sử quyết định và phiên bản cần thiết | Không sửa hoặc xóa lịch sử để khớp báo cáo |

Cần kiểm soát quyền ở cả màn hình, báo cáo xuất và giao diện tích hợp. Một người không có quyền xác nhận bên chịu không được đạt kết quả tương tự bằng cách sửa trực tiếp `confirmed_payer_id`.

Khi trao đổi giữa các nhóm, ưu tiên mã phiếu, mã lượt và tham chiếu dữ kiện đủ dùng. Không đưa dữ liệu nhận diện hoặc nội dung kết quả vào bảng viện phí chỉ vì thuận tiện.

## 10. Màn hình và báo cáo phải nói đúng nghĩa

### 10.1. Ba khối số tách biệt

1. **Chưa phân định:** Tổng `U`, số phần tiền, lý do, tuổi xử lý và người đang xử lý.
2. **Đã xác nhận nhưng chưa thanh toán:** Tổng `D`, tách theo bên đã được xác nhận, không cộng `U`.
3. **Tiền chưa áp dụng và khoản chờ xử lý ngược:** Hiển thị `C`, `R` cùng trạng thái đối chiếu, không trộn vào số dư của bên dự kiến.

Có thể cung cấp góc nhìn tổng quát “phí chưa được bao phủ bằng tiền áp dụng” bằng `D + U`, nhưng phải thể hiện rõ hai thành phần và không đặt nhãn “tổng công nợ” cho phép cộng này.

### 10.2. Bộ lọc có ý nghĩa vận hành

Lọc theo cơ sở, lượt, dòng phí, lý do chưa phân định, người xử lý, mốc dữ kiện gần nhất, nhóm tuổi xử lý và trạng thái quyết định.

Tuổi xử lý nên tính từ thời điểm phần chưa phân định được ghi nhận; đồng thời giữ riêng thời điểm tiến triển thực chất gần nhất. Sửa một ghi chú không được xóa tuổi của khoản đang tồn đọng.

Khi tách một phần tiền sang phiếu khác, giữ liên hệ nguồn để không làm khoản cũ trông như vừa mới phát sinh.

### 10.3. Một số chỉ số nội bộ

- Số tiền chưa phân định tại thời điểm chốt.
- Tỷ trọng chưa phân định: `U / N` trong cùng phạm vi có `N > 0`.
- Số phần tiền đang chờ dữ kiện hoặc chờ phê duyệt.
- Số tiền chưa phân định được giải quyết bằng xác nhận trách nhiệm.
- Số tiền giảm khỏi ngăn chưa phân định do hủy/điều chỉnh phí.
- Số trường hợp phải mở lại vì quyết định bị thay thế hoặc nguồn phí thay đổi.

Không gộp “đã xác nhận trách nhiệm” với “đã hủy phí” thành một chỉ số thành công duy nhất. Cùng làm giảm `U` nhưng hai kết quả có ý nghĩa khác nhau. Với phạm vi có phí thuần bằng 0 hoặc âm do điều chỉnh, không tính tỷ trọng bằng cách chia thông thường; trình bày số tiền và lý do riêng.

Báo cáo lịch sử phải chỉ rõ xem theo thời điểm hiệu lực hay thời điểm ghi nhận. Nếu có quyết định nhập muộn, hai cách xem có thể khác nhau; không được âm thầm thay số đã chốt mà mất dấu vết.

## 11. Tiêu chí nghiệm thu minh họa

| Mã | Dữ kiện và sự kiện | Kết quả mong đợi |
|---|---|---|
| AC-01 | DP-B có 500.000 đồng chưa phân định | Không có bên chịu đã xác nhận; báo cáo nợ của NB-01 không chứa khoản này |
| AC-02 | Đề xuất chia 200.000/300.000 đang chờ duyệt | `U` vẫn 500.000; chỉ bảng đề xuất thể hiện phương án |
| AC-03 | Quyết định chia được duyệt và ghi nhận đúng phiên bản | `U` giảm 500.000, `A` tăng đúng 500.000; tổng phí không đổi |
| AC-04 | Không có sự kiện tiền mới tại T3 | `S` giữ 900.000; `C` giữ 200.000; không sinh giao dịch tiền |
| AC-05 | Cùng quyết định T3 được gửi lại | Tổng phân bổ và số dư không đổi so với lần ghi thành công đầu tiên |
| AC-06 | DP-B đã đổi giá trị trước khi duyệt | Không áp dụng đề xuất trên bản cũ; chỉ rõ cần đối chiếu lại |
| AC-07 | Chỉ xác nhận được 300.000 trong nhánh giải quyết một phần | Còn 200.000 chưa phân định; không đóng phiếu như đã giải quyết hết |
| AC-08 | Hai hồ sơ người bệnh được gộp có phê duyệt | Lịch sử định danh được nối; không tự xóa phí hay đổi bên chịu |
| AC-09 | Hủy dịch vụ đã có tiền, hoàn còn đang chờ | Khoản chờ hoàn hiện rõ; không báo như tiền đã hoàn tất |
| AC-10 | Người không có quyền gửi cập nhật bên chịu | Không làm thay đổi phân bổ; hành vi bị từ chối có dấu vết phù hợp |

Đặc tả cần mô tả thêm phản hồi cho người dùng khi một cập nhật thất bại. “Lưu không thành công” không đủ nếu người xử lý cần biết phiên bản đã thay đổi và phải lấy lại dữ kiện nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gán mặc định phần chưa rõ cho NB-01 hoặc tạo bên chịu tên `UNDETERMINED` | Cột bên chịu bị dùng thay cho ngăn phân bổ; báo cáo tăng số dư của một bên khi chưa có quyết định | Tách `allocation_kind` và `confirmed_payer_id`. Sai: `CONFIRMED, NB-01, 500.000` vì thiếu bên khác → Đúng: `UNDETERMINED, rỗng, 500.000` cho DP-B tại T1 |
| Trừ toàn bộ tiền đang có khỏi phí rồi gọi kết quả là nợ | Trộn tiền chưa áp dụng `C` với tiền đã áp dụng `S`, đồng thời biến `U` thành nợ | Hiển thị `D`, `U`, `C` riêng. Tại T1, báo `D = 600.000`, `U = 500.000`, `C = 200.000`, không gọi `N - S - C = 900.000` là nợ |
| Dùng đề xuất chờ duyệt hoặc duyệt trên phí đã đổi phiên bản | Hệ thống chỉ kiểm tra phép cộng lúc lập đề xuất; trách nhiệm có thể vượt phí hiện hành | Lưu phiên bản căn cứ và kiểm tra lại ngay khi ghi. Với DP-B đổi thành 450.000, trả đề xuất 500.000 về đối chiếu, không tự cắt phần một bên |
| Nhận lại quyết định thì thêm một bộ phân bổ mới | Không giữ khóa chống lặp; `A` tăng hai lần dù chỉ một quyết định có hiệu lực | Tra khóa quyết định đã ghi và trả lại kết quả cũ. Sau lần ghi T3, gửi lại `QD-DEM-B1` phải giữ `A = 2.000.000`, không thành 2.500.000 |
| Gộp hồ sơ hoặc hủy lịch hẹn thì xóa dòng phí cho khớp tổng | Nhầm định danh/lịch dự kiến với lượt và dịch vụ; có thể xóa phí đúng cùng dấu vết tiền | Gộp định danh qua phê duyệt của con người, giữ liên kết nguồn; đối chiếu riêng dòng phí với lượt, chỉ định và trạng thái dịch vụ trước điều chỉnh |
| Quyết định hủy được ghi là đã hoàn tất hoàn tiền | Dùng một trạng thái cho nghiệp vụ và tiền; báo cáo che khoản còn chờ hoàn | Tách trạng thái hủy, hiệu lực phí/phân bổ và sự kiện hoàn. Sai: hủy là tiền đã ra → Đúng: khoản chờ hoàn hiện rõ cho đến khi có sự kiện hoàn tất được ghi nhận |
| Sửa ghi chú hoặc chuyển phiếu làm tuổi xử lý về 0 | Dùng thời điểm sửa bản ghi làm thời điểm phát sinh; khoản tồn đọng trông như mới và bị nhầm thành tuổi nợ | Giữ thời điểm ghi nhận phần chưa phân định cùng liên hệ phiếu nguồn; hiển thị mốc tiến triển gần nhất riêng và không suy ra quá hạn khi thiếu hạn hợp lệ |

## Bài thực hành

### Bài 1: Phân loại đúng trước khi cộng tiền

Một lượt độc lập có phí thuần 1.800.000 đồng, gồm người bệnh giả lập đã xác nhận 500.000 đồng, tổ chức B đã xác nhận 900.000 đồng và 400.000 đồng chưa phân định. Tiền đã áp dụng lần lượt là 500.000 đồng và 300.000 đồng. Có 100.000 đồng chưa áp dụng, không có khoản chờ hoàn.

Hãy tính `A, U, S, D, C`; xác định bên nào có số dư chưa thanh toán và giải thích vì sao không ghi 400.000 đồng vào nợ của người bệnh.

### Bài 2: Phê duyệt một phần

Một lượt độc lập có phí thuần 1.800.000 đồng, NB-X đã xác nhận 500.000 đồng và đã áp dụng đủ 500.000; tổ chức B đã xác nhận 900.000 đồng và đã áp dụng 300.000; phần chưa phân định là 400.000. Tiền chưa áp dụng 100.000 đồng, không có khoản chờ hoàn. Một quyết định hiệu lực chuyển 250.000 đồng từ ngăn chưa phân định sang tổ chức B. Không có sự kiện tiền mới. Đây là ca độc lập, không cộng với Bài 1.

Hãy lập số trước và sau, tính số dư mới của B, số tiền chưa phân định còn lại và điều kiện để đóng phiếu. Không giả định 100.000 đồng chưa áp dụng được tự phân bổ.

### Bài 3: Phát hiện thiết kế sai

Màn hình có cột “Bên trả tiền” với các giá trị NB-01, tổ chức A và “Chưa xác định”; cuối màn hình ghi “Tổng nợ = tất cả phí - tất cả tiền trong lượt”.

Hãy nêu ít nhất ba rủi ro và thiết kế lại tên cột, nhóm số tổng và cách thể hiện tiền chưa áp dụng. Chỉ ra dữ kiện nào còn thiếu để xác định quá hạn.

### Bài 4: Đặc tả chuỗi thay đổi và thông điệp lặp

Một lượt giả lập độc lập `LK-X4` có hai dòng: DP-N trị giá 300.000 đồng đã xác nhận toàn bộ cho NB-X4, tiền áp dụng 100.000; DP-X/v1 trị giá 700.000 đồng hoàn toàn chưa phân định, chưa có tiền áp dụng. Ngoài ra có 80.000 đồng tiền chưa áp dụng, không có khoản chờ hoàn hoặc áp dụng vượt. Xét đúng thứ tự sự kiện:

1. Điều chỉnh hợp lệ thay DP-X/v1 bằng DP-X/v2 trị giá 650.000 đồng; phần chưa phân định của DP-X giảm tương ứng.
2. Quyết định `QD-X4-OLD` tới sau điều chỉnh nhưng vẫn trỏ DP-X/v1, đề xuất NB-X4 chịu 300.000 và tổ chức B-X4 chịu 400.000.
3. Quyết định mới `QD-X4-NEW` đúng quyền và đúng DP-X/v2, chỉ chuyển 400.000 từ phần chưa phân định sang tổ chức B-X4; không có sự kiện tiền mới.
4. Hệ thống nhận lại đúng `QD-X4-NEW` với cùng khóa chống lặp.

Hãy lập bảng `N, A, U, S, D, C` ban đầu và sau mỗi sự kiện; nêu trạng thái phiếu DP-X cuối cùng. Viết ba tiêu chí Given–When–Then cho phiên bản cũ, ghi lặp và truy cập trái quyền của người chỉ được lập đề xuất. Mỗi tiêu chí phải nêu số tiền hoặc trạng thái không được đổi và dấu vết cần giữ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `A = 1.400.000`, `U = 400.000`, `S = 800.000`, `D = 600.000`, `C = 100.000`. Số dư đã xác nhận 600.000 thuộc tổ chức B (`900.000 - 300.000`); người bệnh đã bao phủ hết phần được xác nhận. `N = 1.400.000 + 400.000` và `A = 800.000 + 600.000`. Khoản 400.000 chưa có quyết định bên chịu nên không thể thêm vào nợ người bệnh; 100.000 chưa áp dụng không làm đổi kết luận đó.

**Bài 2.** Trước quyết định: `N = 1.800.000`, `A = 1.400.000`, `U = 400.000`, `S = 800.000`, `D = 600.000`, `C = 100.000`. Sau quyết định: `N = 1.800.000`, `A = 1.650.000`, `U = 150.000`, `S = 800.000`, `D = 850.000`, `C = 100.000`. Tổ chức B có phân bổ 1.150.000 và số dư 850.000 đồng; NB-X vẫn có số dư 0. Phiếu chưa giải quyết hết vì còn 150.000 chưa phân định. Chỉ đóng như đã xử lý hết khi phần chưa phân định trong phạm vi phiếu bằng 0, quyết định đã ghi thành công và đối chiếu sạch; không dùng tiền chưa áp dụng để lách điều kiện này.

**Bài 3.** Ba rủi ro chính: tạo bên chịu giả cho phần chưa rõ; lấy tiền chưa áp dụng bù trừ khi chưa biết liên kết; nhãn “tổng nợ” bao gồm cả phần chưa xác nhận. Cần tách cột **Loại phân bổ** và **Bên chịu đã xác nhận**, tách khối `D` khỏi `U`, trình bày `C` độc lập và `R` nếu có. Chỉ cộng `D + U` dưới nhãn mô tả phí chưa được bao phủ, không gọi là nợ đã xác nhận. Muốn đánh giá quá hạn phải có mốc hạn hợp lệ và quy tắc đánh giá tương ứng; đề bài chưa cung cấp, nên không gắn nhãn quá hạn.

**Bài 4.** Các số trong bảng là đồng nguyên, mỗi hàng là ảnh chụp sau khi xử lý xong sự kiện:

| Mốc | N | A | U | S | D | C |
|---|---:|---:|---:|---:|---:|---:|
| Ban đầu | 1.000.000 | 300.000 | 700.000 | 100.000 | 200.000 | 80.000 |
| Sau sự kiện 1 | 950.000 | 300.000 | 650.000 | 100.000 | 200.000 | 80.000 |
| Sau sự kiện 2 bị từ chối | 950.000 | 300.000 | 650.000 | 100.000 | 200.000 | 80.000 |
| Sau sự kiện 3 | 950.000 | 700.000 | 250.000 | 100.000 | 600.000 | 80.000 |
| Sau sự kiện 4 | 950.000 | 700.000 | 250.000 | 100.000 | 600.000 | 80.000 |

Phiếu DP-X còn mở vì `U = 250.000`. Số dư cuối của NB-X4 là 200.000; tổ chức B-X4 là 400.000. Chuyển ngăn không tạo tiền nên `S` và `C` không đổi; điều chỉnh phí ở sự kiện 1 giảm `N` và `U` cùng 50.000.

- **Phiên bản cũ:** Given DP-X/v2 đã hiệu lực và `U = 650.000`; When nhận `QD-X4-OLD` trỏ v1; Then không áp dụng quyết định, `A = 300.000`, `U = 650.000`; lưu lý do lệch phiên bản, mã quyết định và tham chiếu bản căn cứ, trả lại để đối chiếu.
- **Ghi lặp:** Given `QD-X4-NEW` đã ghi thành công; When nhận lại cùng khóa; Then giữ `A = 700.000`, `U = 250.000`, không tạo phân bổ hiệu lực trùng; liên kết lần nhận lại với kết quả đầu tiên.
- **Trái quyền:** Given người chỉ có quyền lập đề xuất và ảnh chụp cuối bảng; When gửi thao tác phê duyệt qua giao diện tích hợp; Then từ chối, toàn bộ sáu số không đổi; ghi mã người thao tác, hành động, thời điểm, phạm vi và kết quả từ chối theo quyền đọc dấu vết, không sao chép hồ sơ người bệnh vào thông báo lỗi.

</details>

## Câu hỏi tự kiểm tra

1. `UNDETERMINED` có thể là một đối tượng có mã bên chịu và số dư riêng như tổ chức A không? Vì sao?
2. Một bên được đề xuất không chấp thuận thì có đủ căn cứ chuyển phần đó sang người bệnh không?
3. Kết quả dịch vụ có v2 thay v1 có tự làm đổi phần trách nhiệm đã xác nhận không? Dữ kiện liên kết nào cần rà soát?
4. Vì sao tuổi xử lý phần chưa phân định không phải tuổi nợ, và việc sửa ghi chú không nên làm tuổi xử lý về 0?
5. Nếu màn hình chặn phê duyệt nhưng giao diện tích hợp cho sửa `confirmed_payer_id` tự do thì kiểm soát quyền đã đạt chưa?
6. Vì sao báo cáo theo thời điểm hiệu lực và theo thời điểm ghi nhận có thể khác nhau khi có quyết định nhập muộn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Đây là loại phân bổ còn chưa quyết định bên chịu, không phải một bên nhận trách nhiệm; `confirmed_payer_id` phải rỗng để không tạo nợ giả.
2. Chưa đủ. Việc không chấp thuận chỉ là dữ kiện xử lý; phần tiền giữ ở ngăn chưa phân định đến khi có quyết định khác đủ quyền, đúng căn cứ và hiệu lực.
3. Không. Cần giữ quan hệ thay thế v1–v2, kiểm tra quyết định nào đang tham chiếu chứng cứ cũ và tạo việc rà soát nếu cần. Chỉ quyết định vận hành được duyệt mới đổi phân bổ, không suy diễn nội dung chuyên môn thành nghĩa vụ chịu tiền.
4. Tuổi xử lý tính từ lúc ghi nhận phần còn chưa phân định. Tuổi nợ phải gắn với trách nhiệm đã xác nhận và mốc tính tuổi được đặc tả; đánh giá quá hạn còn cần hạn tương ứng. Sửa ghi chú không phải giải quyết phần tiền, nên chỉ cập nhật mốc hoạt động, không làm mất tuổi tồn đọng gốc.
5. Chưa. Có thể đi vòng qua màn hình để thay đổi kết quả tương đương phê duyệt. Phải kiểm tra quyền và các điều kiện phân bổ tại mọi đường ghi, từ chối thao tác vượt quyền và lưu dấu vết cần thiết.
6. Quyết định có thể hiệu lực trước thời điểm hệ thống nhận. Báo cáo theo hai trục thời gian dùng tiêu chuẩn đưa sự kiện vào khác nhau; phải ghi rõ góc nhìn và giữ phiên bản để giải thích số đã chốt, không âm thầm sửa lịch sử.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được mã hồ sơ, lịch hẹn, lượt, chỉ định, kết quả và dòng phí; không tạo phí chỉ vì có lịch hẹn trùng.
- [ ] Mỗi phần tiền chỉ thuộc một bản hiện hành; `UNDETERMINED` không có bên chịu đã xác nhận và không xuất hiện trong nợ từng bên.
- [ ] Cùng thời điểm chốt, các ca không áp dụng vượt và không còn khoản chờ xử lý ngược thỏa `N = A + U`, `A = S + D`.
- [ ] Báo cáo tách `D`, `U`, `C` và hiển thị `R` khi có; không lấy `C` trừ tự động và không suy ra quá hạn từ dữ kiện thiếu hạn.
- [ ] Đề xuất chờ duyệt không đổi số chính thức; người lập không tự phê duyệt và mọi đường cập nhật đều kiểm tra quyền.
- [ ] Thử quyết định trên phiên bản phí cũ bị chặn; thông báo nêu rõ cần đối chiếu lại căn cứ nào.
- [ ] Thử nhận lại cùng quyết định không tạo phân bổ trùng; cập nhật chuyển ngăn không công bố trạng thái dở dang.
- [ ] Nhánh phê duyệt một phần giữ đúng `U` còn lại và không đóng phiếu như đã xử lý hết.
- [ ] Ca hủy dịch vụ đã có tiền giữ liên kết điều chỉnh và trạng thái hoàn riêng; không báo hoàn tất khi chỉ mới có quyết định hủy.
- [ ] Gộp hồ sơ có xem xét/phê duyệt của con người; sửa kết quả giữ v1–v2 và cả hai sự kiện không tự đổi phí hay bên chịu.
- [ ] Dấu vết có người, căn cứ, số trước/sau và hai mốc thời gian; quyền xuất báo cáo/dấu vết giới hạn đúng phạm vi, chỉ chứa dữ kiện giả lập cần dùng.
- [ ] Kiểm thử độc lập từng bài và từng nhánh thay thế; tài liệu tham khảo có phiên bản rõ và không trình bày quy tắc nội bộ như mã chuẩn HL7.

## 12. Điểm cần giữ khi phân tích

Theo dõi khoản chưa được xác nhận bên chi trả là quản lý **sự chưa chắc chắn có kiểm soát**, không phải tìm một bên để gắn nợ cho đủ tổng.

Một thiết kế tốt phải đồng thời trả lời được: khoản thuộc dòng phí và lượt nào, còn hiệu lực bao nhiêu, phần nào đã xác nhận bên chịu, phần nào chưa phân định, tiền nào đã thực sự áp dụng, ai được quyền quyết định và vì sao số liệu thay đổi giữa hai thời điểm.

Khi những câu hỏi đó tách bạch, cơ sở có thể điều phối việc đối chiếu mà không đánh đồng lịch hẹn với dịch vụ, hồ sơ người bệnh với lượt khám, kết quả với trách nhiệm chi trả hoặc tiền đang có với khoản đã được thanh toán đúng đối tượng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu ranh giới đối tượng và dấu vết trong hệ thống y tế; không thay thế quy tắc phê duyệt giả lập của bài và không quy định các công thức `N/A/U/S/D/C/R` hay mã `UNDETERMINED`.

1. [HL7 FHIR R5 — Account, Scope and Usage / Background and Context](https://hl7.org/fhir/R5/account.html): Tra vai trò theo dõi phí và trách nhiệm, cùng ranh giới việc tính số dư/phân bổ bên trong hệ thống viện phí; không coi Account là một quyết định tự xác nhận bên chịu.
2. [HL7 FHIR R5 — ChargeItem, Boundaries and Relationships](https://hl7.org/fhir/R5/chargeitem.html): Tra dữ liệu nguồn phục vụ tính phí và quan hệ với lượt/tài khoản; giúp tránh đồng nhất dòng dữ liệu dịch vụ với giao dịch tiền đã xảy ra.
3. [HL7 FHIR R5 — Provenance, Scope and Usage](https://hl7.org/fhir/R5/provenance.html): Tra cách ghi nguồn gốc, hoạt động và tác nhân tạo/sửa một phiên bản tài nguyên; dùng đối chiếu thiết kế truy vết căn cứ của quyết định phân bổ.
4. [HL7 FHIR R5 — AuditEvent, Background and Context](https://hl7.org/fhir/R5/auditevent.html): Tra sự kiện vận hành/truy cập, người tham gia, đối tượng và kết quả; dùng rà soát dấu vết cập nhật hoặc bị từ chối trong sổ viện phí, không dùng AuditEvent thay quyết định nghiệp vụ.
