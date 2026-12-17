# Phân biệt quan hệ một–một, một–nhiều và nhiều–nhiều trên ERD

Một bản ghi yêu cầu có thể được gửi lại nhiều lần, nhưng không vì vậy mà có thêm một giao dịch nghiệp vụ. Một đơn có nhiều mặt hàng, còn một sản phẩm có thể xuất hiện trong nhiều đơn. Nếu không làm rõ quan hệ và định danh, mô hình thông tin có thể làm đếm trùng, mất chi tiết hoặc gộp nhầm các đối tượng.

ERD, viết đầy đủ là **Entity Relationship Diagram**, thể hiện các loại thực thể, thuộc tính và quan hệ. Trong module BUSINESS_ANALYSIS, BA dùng ERD để làm rõ thông tin phục vụ quy trình BPMN, quy tắc DMN, đặc tả, nghiệm thu và đối soát SQL. Bài này tập trung vào số lượng thực thể có thể tham gia một quan hệ, gồm cả việc bắt buộc hay tùy chọn.

Sau bài học, bạn có thể:

- Đọc một quan hệ theo cả hai chiều, với số lượng tối thiểu và tối đa.
- Phân biệt một–một, một–nhiều và nhiều–nhiều theo quy tắc nghiệp vụ.
- Tách quan hệ nhiều–nhiều bằng thực thể liên kết có ý nghĩa.
- Phân biệt quan hệ của đối tượng nghiệp vụ với các dòng lịch sử hoặc lần nhận bản tin.
- Kiểm tra ERD bằng dữ liệu mẫu, trường hợp chưa có kết quả và truy vấn đối soát.

## 1. Thực thể, bản thể và quan hệ

**Loại thực thể** mô tả một nhóm đối tượng có ý nghĩa, như Đơn hàng, Sản phẩm hoặc Yêu cầu hoàn. **Bản thể** là một đối tượng cụ thể thuộc loại đó, như đơn O900. Trong bài, từ “thực thể” có thể được dùng ngắn cho loại thực thể khi ngữ cảnh đã rõ.

**Quan hệ** mô tả các đối tượng liên hệ theo ý nghĩa nghiệp vụ. Ví dụ: một đơn có các yêu cầu hoàn; một yêu cầu được nhận qua các bản tin; một giao dịch hoàn thực hiện một yêu cầu.

| Nội dung | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Loại thực thể | Yêu cầu hoàn | Một đối tượng đại diện cho ý định nghiệp vụ nào? |
| Định danh | Cặp mã đơn và mã yêu cầu trong bài | Mã duy nhất toàn hệ thống hay trong phạm vi nào? |
| Thuộc tính | Số tiền yêu cầu | Đơn vị, điều kiện và thời điểm áp dụng |
| Quan hệ | Đơn hàng có yêu cầu hoàn | Mỗi phía có thể liên hệ ít nhất/nhất nhiều bao nhiêu đối tượng? |
| Trạng thái | Giao dịch đã thành công | Nghĩa trạng thái và nguồn xác nhận kết quả |

Không lấy tên bảng hiện có làm bằng chứng mọi dòng đều là một thực thể nghiệp vụ riêng. Một bảng có thể lưu lần nhận, lịch sử trạng thái hoặc kết quả đã tổng hợp. BA cần xác định đơn vị trước khi suy ra quan hệ.

### Quan hệ có nghĩa khác với dữ liệu giống nhau

Hai bản ghi cùng số tiền chưa chứng minh chúng là một yêu cầu. Hai người có cùng họ tên chưa chứng minh cùng khách hàng. Quan hệ phải dựa trên khái niệm và định danh được xác nhận, không nối chỉ vì giá trị nhìn giống nhau.

## 2. Đọc số lượng theo cả hai chiều

Muốn xác định quan hệ giữa A và B, hỏi riêng:

1. Với **một A**, có thể liên hệ ít nhất bao nhiêu và nhiều nhất bao nhiêu B?
2. Với **một B**, có thể liên hệ ít nhất bao nhiêu và nhiều nhất bao nhiêu A?

Cần cả **tối thiểu** và **tối đa**:

| Ký hiệu số lượng | Ý nghĩa |
|---|---|
| 0..1 | Có thể chưa có; nếu có thì tối đa một |
| 1..1 | Phải có đúng một |
| 0..n | Có thể chưa có hoặc có nhiều |
| 1..n | Phải có ít nhất một, có thể nhiều |

Tên một–một, một–nhiều và nhiều–nhiều thường nói về giới hạn tối đa. Nó chưa đủ cho biết một quan hệ có bắt buộc tồn tại hay không. Một khách hàng có thể chưa đặt đơn nào dù quan hệ khách hàng–đơn là một–nhiều theo quy tắc của một bối cảnh.

### Ví dụ cách đọc

> Một đơn có 0..n yêu cầu hoàn. Một yêu cầu hoàn thuộc đúng một đơn.

Hai câu này cho biết có thể có đơn chưa phát sinh hoàn, đồng thời mỗi yêu cầu phải liên hệ một đơn xác định. Không đọc thành một yêu cầu thuộc nhiều đơn chỉ vì phía đơn có nhiều yêu cầu.

### Quan hệ là quy tắc, không chỉ là ảnh chụp dữ liệu

Nếu mẫu hiện có mỗi đơn một yêu cầu, chưa chứng minh giới hạn tối đa là một. Có thể mẫu chưa có trường hợp hoàn từng phần. Ngược lại, nhiều dòng cho một mã đơn có thể là bản tin lặp, không chứng minh có nhiều yêu cầu độc lập.

Cần nguồn quy tắc, người có thẩm quyền và ví dụ biên. Dữ liệu giúp kiểm tra cách hiểu, nhưng mẫu đơn lẻ không tự xác định toàn bộ quan hệ được phép.

## 3. Quan hệ một–một

### 3.1. Ý nghĩa

Một–một nghĩa là mỗi A liên hệ tối đa một B và mỗi B liên hệ tối đa một A. Tối thiểu ở từng phía có thể khác nhau.

Ví dụ độc lập giả lập để luyện mô hình:

> Trong phạm vi một tổ chức của bài tập, mỗi nhân viên có tối đa một tài khoản nội bộ cá nhân hiện hành; mỗi tài khoản cá nhân thuộc đúng một nhân viên. Chưa cấp tài khoản cho nhân viên mới là tình huống được phép. Tài khoản dùng chung, nhiều tài khoản và lịch sử cấp lại nằm ngoài mô hình ví dụ này.

```mermaid
erDiagram
    NHAN_VIEN ||--o| TAI_KHOAN_CA_NHAN : "được cấp"
```

Đọc bằng lời: một nhân viên có **0..1** tài khoản; mỗi tài khoản thuộc **1..1** nhân viên. Ký pháp chân quạ trong hình dùng dấu tròn cho tùy chọn và vạch đứng cho giới hạn một.

Đây là quan hệ theo quy tắc giả lập, không phải quy tắc phổ quát của quản lý tài khoản. Nếu tổ chức cho phép nhiều tài khoản theo hệ thống, mô hình phải đổi hoặc thêm bối cảnh hệ thống; không giữ một–một chỉ vì hình ban đầu đơn giản.

### 3.2. Có bắt buộc tách thành hai thực thể không?

Không phải mọi nhóm thuộc tính nên tách riêng chỉ vì có thể vẽ một–một. Cần xem chúng có ý nghĩa, vòng đời, nguồn hoặc trách nhiệm riêng không. Ngược lại, cùng số lượng một–một không chứng minh phải gộp nếu chúng là hai khái niệm khác nhau.

Ở mức triển khai cơ sở dữ liệu quan hệ, một quan hệ một–một có thể được hỗ trợ bằng khóa ngoại có ràng buộc duy nhất hoặc khóa chung tùy thiết kế. Khóa ngoại đơn thuần chưa ngăn nhiều dòng cùng tham chiếu một dòng. Việc bắt buộc mọi A có B cũng cần cơ chế phù hợp, không tự được bảo đảm chỉ vì có một khóa ngoại ở phía B.

BA cần làm rõ nghĩa và điều kiện; không phải tự chốt cách lưu vật lý khi chưa thuộc phạm vi.

## 4. Quan hệ một–nhiều

### 4.1. Ý nghĩa

Một A có thể liên hệ nhiều B; mỗi B liên hệ tối đa một A trong quan hệ đang xét. Phải tiếp tục xác định B có bắt buộc thuộc một A không và A có thể chưa có B không.

Ví dụ giả lập xuyên suốt bài:

> Một đơn có thể có nhiều yêu cầu hoàn, gồm các lần hoàn từng phần. Mỗi yêu cầu hoàn thuộc đúng một đơn. Một đơn chưa phát sinh hoàn có không yêu cầu hoàn.

```mermaid
erDiagram
    DON_HANG ||--o{ YEU_CAU_HOAN : "có"
```

Đọc: đơn có **0..n** yêu cầu; mỗi yêu cầu thuộc **1..1** đơn. Không đặt giới hạn “mỗi đơn chỉ một yêu cầu” nếu nghiệp vụ cho phép hai lần trả hàng độc lập.

### 4.2. Lần nhận là thực thể khác yêu cầu

Một yêu cầu có thể được nhận lại khi thiết bị gửi trùng. Có thể mô hình hóa:

> Mỗi lần nhận đã được liên hệ trong phạm vi bài thuộc đúng một yêu cầu. Một yêu cầu được hình thành từ các bản tin nhận có ít nhất một lần nhận và có thể nhiều lần.

```mermaid
erDiagram
    YEU_CAU_HOAN ||--|{ LAN_NHAN_YEU_CAU : "được nhận qua"
```

Mốc tối thiểu một lần nhận phù hợp mô hình mà yêu cầu chỉ tồn tại sau khi nhận. Nếu hệ thống cho tạo yêu cầu nháp trước mọi lần nhận, hoặc lưu bản tin chưa nhận diện được yêu cầu, cần mô hình khác. Đừng mặc định mô hình minh họa bao phủ những trạng thái chưa khảo sát.

Nhiều lần nhận cùng yêu cầu không tạo nhiều khoản hoàn. Tính đúng đó cần quy tắc và hành vi xử lý, không chỉ ERD. Mô hình giữ các đối tượng riêng để đặc tả và đối soát được.

### 4.3. Một–nhiều không có nghĩa luôn phải có nhiều

Một đơn có đúng một yêu cầu ở thời điểm hiện tại vẫn phù hợp 0..n. Số lượng được phép và số lượng thực có là hai khái niệm khác nhau. Cần thử cả không có, một và nhiều để kiểm tra điều kiện.

Ở thiết kế quan hệ, phía nhiều thường giữ khóa ngoại tham chiếu phía một. Khóa không được để trống có thể hỗ trợ việc mỗi B phải thuộc một A, nhưng chưa tự bảo đảm mọi A phải có ít nhất một B. Những điều kiện tối thiểu ở phía tập con cần xem cùng quy trình tạo và cơ chế kiểm soát.

## 5. Quan hệ nhiều–nhiều

### 5.1. Ý nghĩa và ví dụ

Ví dụ giả lập độc lập về đặt hàng:

> Một đơn đã được xác nhận có ít nhất một dòng hàng. Một sản phẩm có thể xuất hiện trong nhiều đơn hoặc chưa xuất hiện trong đơn nào. Cùng một sản phẩm có thể có nhiều dòng trong một đơn nếu các điều kiện dòng khác nhau theo quy tắc được chọn.

Ở mức khái niệm, Đơn hàng và Sản phẩm có quan hệ nhiều–nhiều: đơn có nhiều sản phẩm, sản phẩm có thể ở nhiều đơn. Mối liên hệ còn có số lượng, đơn giá và dữ kiện theo dòng.

### 5.2. Dùng thực thể liên kết

Có thể mô hình hóa qua **Dòng đơn hàng**:

```mermaid
erDiagram
    DON_HANG ||--|{ DONG_DON_HANG : "gồm"
    SAN_PHAM ||--o{ DONG_DON_HANG : "xuất hiện trên"

    DON_HANG {
        string ma_don PK
    }
    SAN_PHAM {
        string ma_san_pham PK
    }
    DONG_DON_HANG {
        string ma_dong PK
        string ma_don FK
        string ma_san_pham FK
        int so_luong
        decimal don_gia_theo_dong
    }
```

Đọc theo hai quan hệ:

- Mỗi dòng thuộc đúng một đơn; một đơn xác nhận có 1..n dòng.
- Mỗi dòng tham chiếu đúng một sản phẩm; một sản phẩm có 0..n dòng ở các đơn.

Các tên và kiểu trong hình chỉ để minh họa, chưa là thiết kế vật lý hoặc quy tắc tiền đầy đủ. `ma_dong` giữ định danh riêng vì giả định bài cho phép cùng sản phẩm xuất hiện nhiều dòng trong một đơn. Không tự chọn cặp mã đơn–mã sản phẩm làm khóa duy nhất nếu điều đó loại mất trường hợp hợp lệ.

Nếu nghiệp vụ chỉ cho một dòng cho mỗi cặp, có thể đặt điều kiện duy nhất trên cặp ở thiết kế phù hợp. Phải xác nhận trước, không suy từ thói quen thiết kế.

### 5.3. Thuộc tính của mối liên hệ nằm ở đâu?

Số lượng và đơn giá theo dòng thuộc việc một sản phẩm được bán trong một đơn cụ thể, không phải thuộc riêng sản phẩm. Một sản phẩm có thể có nhiều mức đơn giá ở các giao dịch; sửa giá hiện tại của sản phẩm không tự làm đổi giá lịch sử của dòng.

Tương tự, nếu một người được phân công nhiều công việc và mỗi công việc có nhiều người, ngày phân công/vai trò trong việc thường thuộc mối liên hệ. Cần hỏi mối liên hệ có định danh hoặc vòng đời riêng không; đừng luôn coi nó chỉ là một bảng nối không có ý nghĩa nghiệp vụ.

## 6. Ký pháp và mức mô hình

Có nhiều cách vẽ ERD. Bài dùng chân quạ và diễn giải số tối thiểu/tối đa bằng lời. Mỗi hình phải có cách đọc hoặc chú giải phù hợp với người sử dụng.

| Loại quan hệ tối đa | Cách nhận biết | Câu hỏi còn phải trả lời |
|---|---|---|
| Một–một | Mỗi phía tối đa một phía còn lại | Mỗi phía bắt buộc hay tùy chọn; hai thực thể có ý nghĩa riêng gì? |
| Một–nhiều | Một phía có thể nhiều, phía còn lại tối đa một | Phía nhiều thuộc đúng một hay có thể chưa thuộc; phía một có thể chưa có con không? |
| Nhiều–nhiều | Mỗi phía có thể liên hệ nhiều phía còn lại | Thực thể liên kết, thuộc tính và khóa nhận diện mối liên hệ là gì? |

Ở mức khái niệm, có thể thể hiện nhiều–nhiều trực tiếp để trao đổi. Khi chuyển sang mô hình logic của cơ sở dữ liệu quan hệ, thường cần thực thể/bảng liên kết để lưu các cặp cùng thuộc tính. Mô hình nghiệp vụ không tự quyết định mọi tên bảng, kiểu vật lý hoặc chiến lược lưu.

Ký hiệu đường liền/nét đứt có ý nghĩa nhận diện trong một số quy ước. Bài không dùng lựa chọn kiểu đường để kết luận khóa của thực thể con; các giả định định danh được nêu bằng lời và thuộc tính minh họa. Nếu dự án cần phân biệt quan hệ định danh, phải thống nhất thêm quy ước thay vì suy từ hình mẫu.

## 7. Thực hành: mô hình dữ liệu hoàn từng phần và gửi trùng

### Dữ kiện giả lập

Đơn **O900** đã thanh toán **900.000 đồng**. Có hai yêu cầu hoàn độc lập:

- **R01:** 300.000 đồng.
- **R02:** 200.000 đồng; yêu cầu thứ hai được gửi trùng cùng định danh và nội dung.

Trong bài, cặp `(mã đơn, mã yêu cầu)` nhận diện một yêu cầu. Nhật ký có:

| Mã lần nhận | Mã đơn | Mã yêu cầu | Số tiền, đồng |
|---|---|---|---:|
| L01 | O900 | R01 | 300.000 |
| L02 | O900 | R02 | 200.000 |
| L03 | O900 | R02 | 200.000 |

Sổ đã đối soát tại T0 xác nhận:

| Mã giao dịch | Mã đơn | Mã yêu cầu | Số tiền, đồng | Trạng thái |
|---|---|---|---:|---|
| F01 | O900 | R01 | 300.000 | Thành công |
| F02 | O900 | R02 | 200.000 | Thành công |

Mỗi mã giao dịch có một dòng; không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh khác tại T0. Phần giá trị đơn chưa hoàn bằng số tiền đã trả trừ tổng hoàn thành công, chưa tự xác định quyền hoàn tiếp theo chính sách thực tế.

**Giả định mô hình để luyện tập:** mỗi yêu cầu có tối đa một giao dịch hoàn thành công, mỗi giao dịch thành công thực hiện đúng một yêu cầu. Yêu cầu chưa thành công có thể chưa có giao dịch thành công. Lịch sử các lần thử kỹ thuật hoặc giao dịch thất bại chưa được gộp vào thực thể “Giao dịch hoàn thành công” này; nếu cần lưu chúng phải phân tích riêng.

Giả định trên giúp mô hình trạng thái chưa có kết quả. Nó không suy ra mọi hệ thống thực tế có cùng cấu trúc hoặc không cần lịch sử.

### Đề bài

1. Vẽ ERD gồm Đơn hàng, Yêu cầu hoàn, Lần nhận và Giao dịch hoàn thành công. Ghi số tối thiểu/tối đa bằng lời ở cả hai chiều.
2. Xác định khóa và phạm vi duy nhất; giải thích vì sao mã yêu cầu riêng có thể chưa đủ ngoài một đơn.
3. Phân loại từng quan hệ thành một–một hoặc một–nhiều; phân biệt với số dòng thực tế trong mẫu.
4. Tính số lần nhận, số yêu cầu, số giao dịch thành công, tiền đã hoàn và phần chưa hoàn.
5. Giải thích kết quả sai nếu nối giao dịch vào mỗi dòng nhật ký rồi cộng tiền.
6. Đánh giá đề nghị dùng số tiền làm khóa loại trùng hoặc ép một đơn chỉ có một yêu cầu.
7. Nêu thay đổi cần khảo sát nếu một yêu cầu có thể có nhiều lần thử hoặc một giao dịch gộp nhiều yêu cầu.

## 8. Tự đối chiếu: ERD và cách đọc

Một mô hình phù hợp giả định:

```mermaid
erDiagram
    DON_HANG ||--o{ YEU_CAU_HOAN : "có"
    YEU_CAU_HOAN ||--|{ LAN_NHAN : "được nhận qua"
    YEU_CAU_HOAN ||--o| GIAO_DICH_HOAN_THANH_CONG : "được thực hiện bởi"

    DON_HANG {
        string ma_don PK
        int tien_da_thanh_toan_vnd
    }
    YEU_CAU_HOAN {
        string ma_don PK,FK
        string ma_yeu_cau PK
        int so_tien_yeu_cau_vnd
    }
    LAN_NHAN {
        string ma_lan_nhan PK
        string ma_don FK
        string ma_yeu_cau FK
    }
    GIAO_DICH_HOAN_THANH_CONG {
        string ma_giao_dich PK
        string ma_don FK
        string ma_yeu_cau FK
        int so_tien_hoan_vnd
    }
```

Trong hình, hai thuộc tính được đánh dấu PK của Yêu cầu hoàn hợp thành khóa ghép. Hai trường ở phía Lần nhận và Giao dịch cùng tham chiếu khóa yêu cầu; không phải mỗi trường tự là một quan hệ riêng. Hình không thể hiện mọi ràng buộc dữ liệu cần triển khai.

| Quan hệ | Một đối tượng phía đầu có | Một đối tượng phía sau thuộc/liên hệ | Phân loại |
|---|---|---|---|
| Đơn → Yêu cầu | 0..n yêu cầu | Mỗi yêu cầu đúng một đơn | Một–nhiều |
| Yêu cầu → Lần nhận | 1..n lần nhận theo giả định yêu cầu hình thành từ tiếp nhận | Mỗi lần nhận đã liên hệ đúng một yêu cầu | Một–nhiều |
| Yêu cầu → Giao dịch thành công | 0..1 giao dịch thành công | Mỗi giao dịch thành công đúng một yêu cầu | Một–một theo giới hạn tối đa |

Trong mẫu, R01 có một lần nhận; R02 có hai. Cả hai đều có một giao dịch thành công. Số lượng này phù hợp mô hình nhưng tự nó chưa chứng minh quy tắc tối đa; giới hạn một giao dịch thành công đến từ giả định và yêu cầu không ghi thêm vì gửi lại.

### Ràng buộc một–một cần được thể hiện ngoài hình khóa ngoại

`ma_giao_dich` duy nhất chỉ bảo đảm không trùng mã giao dịch. Nó chưa ngăn hai mã giao dịch khác nhau cùng tham chiếu một yêu cầu. Nếu triển khai mô hình đã chọn, cần ràng buộc/cơ chế phù hợp bảo đảm tối đa một giao dịch thành công cho cặp yêu cầu, cùng hành vi xử lý gửi lại.

ERD giúp chỉ ra yêu cầu đó, nhưng chưa tự bảo đảm chỉ có một lần tiền ra ở một dịch vụ ngoài. Phải kiểm chứng nguồn kết quả và cơ chế xử lý theo phạm vi thực tế. Không lấy việc bảng cục bộ chỉ có một dòng làm bằng chứng duy nhất khi có thể đã chuyển tiền hai lần ở nơi khác.

## 9. Tự đối chiếu: số liệu và nguy cơ nhân dòng

```text
Lần nhận = 3: L01, L02, L03
Yêu cầu nghiệp vụ = 2: O900–R01, O900–R02
Giao dịch thành công = 2: F01, F02
Tiền đã hoàn = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Nếu chỉ có nhật ký nhận, chưa đủ xác nhận tiền đã chuyển. Phép tính tiền ở đây có căn cứ từ sổ đầy đủ đã đối soát được bài cung cấp.

### Phép nối có thể làm lặp giao dịch

Nối Lần nhận với Giao dịch thành công theo cặp mã đơn–mã yêu cầu sẽ tạo:

| Lần nhận | Yêu cầu | Giao dịch được nối | Số tiền giao dịch |
|---|---|---|---:|
| L01 | R01 | F01 | 300.000 |
| L02 | R02 | F02 | 200.000 |
| L03 | R02 | F02 | 200.000 |

Cộng cột cuối cho **700.000 đồng**, đếm F02 hai lần. Mỗi nguồn vẫn có thể đúng; lỗi nằm ở việc tổng hợp sau quan hệ một–nhiều mà chưa giữ đúng đơn vị giao dịch.

Với sổ giao dịch đúng một dòng mỗi mã như mẫu, kiểm tra tiền đã hoàn có thể tổng hợp trực tiếp:

```sql
SELECT
    order_id,
    COUNT(*) AS successful_refund_count,
    SUM(amount_vnd) AS succeeded_refund_amount_vnd
FROM succeeded_refund_transactions
WHERE order_id = 'O900'
GROUP BY order_id;
```

Các tên trường là ánh xạ minh họa sang bảng chứa giao dịch thành công. Kết quả kỳ vọng là 2 và 500.000 đồng. Nếu nguồn thật có nhiều phiên bản hoặc chứa cả trạng thái khác, phải xác định bản ghi/trạng thái phù hợp trước khi cộng; không áp truy vấn như thể mọi bảng đều có cấu trúc mẫu.

Không dùng `SUM(DISTINCT amount_vnd)` làm cách sửa chung. Nó có thể loại một trong hai giao dịch độc lập cùng số tiền. Cần định danh giao dịch và quan hệ đúng, không loại theo giá trị tiền.

### Những thay đổi cần mô hình khác

Nếu cần lưu nhiều lần thử cho một yêu cầu, có thể cần thực thể Lần thử hoặc các giao dịch với trạng thái riêng, cùng giới hạn kết quả thành công. Khi đó Yêu cầu–Giao dịch nói chung có thể là một–nhiều; đừng giữ một–một với mọi trạng thái chỉ vì bảng mẫu chỉ có thành công.

Nếu một giao dịch thực sự gộp nhiều yêu cầu theo nghiệp vụ được xác nhận, quan hệ thay đổi. Cần hỏi mỗi yêu cầu có thể được chia qua nhiều giao dịch không và tiền được phân bổ thế nào; có thể cần thực thể liên kết/phân bổ. Không tự áp mô hình một–một của bài hoặc tự tạo gộp vì tiện kỹ thuật.

## 10. Kiểm tra ERD bằng câu hỏi nghiệp vụ

Với mỗi quan hệ, đi qua:

1. Trường hợp chưa có đối tượng phía liên quan.
2. Có đúng một đối tượng.
3. Có nhiều đối tượng và các giá trị có thể trùng thuộc tính.
4. Gửi lại hoặc lịch sử có làm tăng bản thể nghiệp vụ không?
5. Một mã giống nhau có thuộc phạm vi cha khác không?
6. Đối tượng được tạo, sửa hoặc kết thúc ở thời điểm nào?
7. Các điều kiện đã xác nhận có được nguồn thực thi/ghi nhận không?

Một quan hệ có thể phụ thuộc trạng thái. Đơn nháp có thể chưa có dòng, trong khi đơn xác nhận phải có ít nhất một dòng theo giả định ví dụ. Cần nêu phạm vi hoặc điều kiện trạng thái thay vì để người đọc thấy một con số tối thiểu rồi áp cho mọi giai đoạn.

### Phân biệt nhiều–nhiều thực với dữ liệu lỗi

Nếu một yêu cầu trong nguồn đang nối với hai đơn, chưa tự có nghĩa nghiệp vụ cho phép nhiều–nhiều. Có thể mã chỉ duy nhất trong đơn, phép nối thiếu mã cha hoặc dữ liệu sai. Đối chiếu định nghĩa trước khi thay mô hình để phù hợp mọi dòng hiện có.

Ngược lại, không xóa các liên hệ hợp lệ chỉ để ép nguồn vào một quan hệ đơn giản. Mô hình phải phản ánh quy tắc đã xác nhận, đồng thời ghi khoảng thiếu dữ liệu hoặc yêu cầu sửa nguồn.

## 11. Liên kết với quy trình và đặc tả

ERD không biểu diễn thứ tự xử lý. Trong tình huống phiếu đề nghị chi độc lập, quy tắc vẫn yêu cầu kiểm tra số tiền nguyên dương trước; nếu hợp lệ nhưng thiếu chứng từ thì trả lại trước chọn cấp; chỉ phiếu hợp lệ, đủ hồ sơ mới giao trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng.

Một phiếu có nhiều chứng từ không tự có nghĩa đủ chứng từ; cần danh mục và quy tắc. Một phiếu có nhiều lượt giao không tự có nhiều cấp chuẩn cho cùng điều kiện/thời điểm. Khi đo thời gian chờ và tỷ lệ sai cấp, phải phân biệt phiếu, lượt và sự kiện, cùng nguồn mốc/định nghĩa; không đếm số dòng quan hệ con như số phiếu.

Tương tự, đối soát giao hàng cần cặp mã vận đơn–mã sự kiện của tình huống. Nhiều lần nhận cùng sự kiện không tạo thêm một sự kiện nghiệp vụ. Mã sự kiện có thể giống giữa hai vận đơn theo phạm vi định danh; nối thiếu mã cha có thể gộp nhầm.

Các ví dụ không yêu cầu ghép mọi tình huống vào một ERD. Chúng chỉ ra cùng nguyên tắc: hiểu đối tượng, định danh, số lượng và trạng thái trước khi mô tả hành vi hoặc tính số liệu.

## 12. Tự kiểm tra trước khi bàn giao

- Mỗi thực thể có nghĩa và đơn vị bản ghi rõ không?
- Quan hệ đã được đọc theo cả hai chiều, có tối thiểu và tối đa chưa?
- Quy tắc số lượng có nguồn hay chỉ suy từ mẫu hiện tại?
- Quan hệ một–một có điều kiện duy nhất và vòng đời được giải thích không?
- Quan hệ nhiều–nhiều có thực thể liên kết, thuộc tính và khóa phù hợp khi cần mô hình logic không?
- Khóa có đúng phạm vi, tránh nối bằng số tiền/tên hoặc thiếu mã cha không?
- Lần nhận, lịch sử và giao dịch có bị gộp thành một đối tượng không?
- Quan hệ có làm nhân dòng khi tổng hợp, và cách tính có giữ đúng đơn vị không?
- Điều kiện theo trạng thái hoặc phần chưa xác nhận đã được ghi rõ chưa?

ERD dùng được giúp các bên diễn đạt cùng cấu trúc thông tin và nhận ra hệ quả của số lượng liên quan. Khi số tối thiểu/tối đa, định danh và ý nghĩa bản ghi rõ, BA có nền tảng để viết quy tắc, đặc tả và đối soát mà không gộp nhầm hoặc đếm lặp kết quả nghiệp vụ.