# Theo dõi độ trễ theo phân vùng và kiểm chứng lần tái đồng bộ bằng tập khóa chuẩn

Một consumer đọc tới cuối log chưa chắc đã tạo đúng trạng thái đích. Nó có thể bỏ sót một hàng, làm sống lại một đơn đã xóa hoặc commit vượt công việc chưa ghi bền vững. Ngược lại, trạng thái đích có thể đã đúng trong khi offset đã lưu còn cũ, khiến lần khởi động tiếp theo vẫn đọc lại dữ liệu.

Bài thực hành kết hợp hai lớp bằng chứng: tiến độ nguồn theo từng phân vùng và đối soát trạng thái theo tập khóa chuẩn. Tiến độ trả lời còn phần log nào cần giải quyết; tập khóa chuẩn trả lời đích có đúng những đơn và phiên bản cần có hay không.

Tình huống sử dụng mã `phat-lai-cdc`, với các bản ghi mô phỏng sau bước chuyển đổi từ nguồn. Dữ liệu không phải schema nguyên bản của Debezium. Bài cung cấp phép tính và tiêu chí kiểm chứng, không báo cáo đã chạy Kafka, Debezium hoặc một job tái đồng bộ.

## 1. Định nghĩa rõ điều đang được theo dõi

### 1.1. Bốn mốc khác nhau trên một phân vùng

| Ký hiệu | Ý nghĩa |
|---|---|
| E | End position của log theo chế độ đọc đang xét, biểu diễn bằng vị trí tiếp theo sau phần cuối có thể đọc |
| F | Vị trí tiếp theo sau phần client đã fetch/nhận vào bộ đệm |
| N | Vị trí tiếp theo sau phần đã được xử lý và bảo vệ kết quả theo định nghĩa của lượt thực hành |
| C | Vị trí đọc tiếp đã lưu bền vững, được dùng khi khởi động lại |

Một bản ghi có thể đã nằm trong bộ đệm nhưng chưa ghi sink. Vì vậy F không tự thay được N. Một bản ghi có thể đã cập nhật đích nhưng chưa nằm trong mốc tiến độ đã lưu, nên N có thể đi trước C.

Bài tập không cung cấp F. Chỉ tính được N và các mốc C đã được đề chỉ định. Không tự tạo số fetch để làm biểu đồ trông đầy đủ.

Với xử lý song song, vị trí đã hoàn tất phải là frontier liên tiếp được bảo vệ, không chỉ offset lớn nhất có một tác vụ đã xong. Nếu một bản trước còn chưa được ghi đúng, commit vượt nó có thể làm khôi phục bỏ qua dữ liệu.

### 1.2. Lag vị trí có nhiều định nghĩa

Trên từng partition p, cùng quy ước offset tiếp theo:

```text
lag_fetch_p     = E_p - F_p
lag_processed_p = E_p - N_p
lag_committed_p = E_p - C_p
```

Tên chỉ số thực tế của công cụ có thể khác. Cần ghi rõ đang đo loại nào, group nào, topic nào và thời điểm quan sát nào.

Lag fetch thấp chỉ nói client đã nhận gần tới cuối log. Lag committed thấp chỉ nói vị trí lưu đã gần cuối theo quy ước đang dùng; nó không tự chứng minh mọi tác động đích đã đúng nếu chương trình commit sai.

Trong fixture, offset nhìn thấy được là liên tiếp. Với log thật, chênh lệch vị trí không nhất thiết bằng chính xác số bản ghi nghiệp vụ còn phải áp dụng. Chế độ hiển thị, bản ghi điều khiển, khoảng vị trí không nhìn thấy hoặc cách nguồn cung cấp offset cần được hiểu trước khi gọi nó là số sự kiện.

### 1.3. Một vector thay cho một số offset chung

Có hai partition P0 và P1, nên tiến độ là một vector:

```text
E = (E0, E1)
N = (N0, N1)
C = (C0, C1)
```

Offset chỉ so sánh trong cùng phân vùng của cùng log đang xét. Không lấy `max(C0, C1)` làm checkpoint chung và không kết luận P1 đi trước P0 về nghiệp vụ vì số offset lớn hơn.

Có thể tổng hợp các lag đã tính đúng từng partition để quan sát lượng backlog vị trí, nhưng một tổng không thay các thành phần. Một partition bị giữ lâu có thể bị che bởi các partition đã bắt kịp hoặc ít lưu lượng.

## 2. Dữ kiện để tự thực hành

### 2.1. Snapshot và hợp đồng thay đổi

Snapshot ban đầu gồm:

| Khóa | Version | Amount |
|---|---:|---:|
| O1 | 2 | 100 |
| O2 | 1 | 60 |

O3 chưa có. Tổng đang hoạt động ban đầu là 160. Các amount dùng cùng một đơn vị học tập; tình huống không chỉ định loại tiền.

Version nghiệp vụ tăng theo từng order ID, độc lập với offset. Upsert là giá trị thay thế, không phải delta. Cùng version và cùng nội dung được bỏ tác động lặp; cùng version nhưng khác nội dung phải báo xung đột.

Các bản ghi cần xử lý theo đúng thứ tự dòng:

| Dòng | Vị trí | Khóa | Version | Loại | Amount |
|---:|---|---|---:|---|---:|
| 1 | P0:10 | O1 | 2 | upsert | 100 |
| 2 | P1:20 | O2 | 2 | upsert | 75 |
| 3 | P0:11 | O1 | 3 | upsert | 120 |
| 4 | P1:21 | O3 | 1 | upsert | 40 |
| 5 | P0:12 | O1 | 4 | delete | — |
| 6 | P0:13 | O1 | — | tombstone | — |
| 7 | P0:14 | O1 | 3 | upsert | 120 |
| 8 | P1:22 | O2 | 3 | upsert | 90 |

`—` không phải số 0. Tombstone có value thông điệp rỗng; nó không làm mất mốc xóa version 4 trong nơi kiểm soát phiên bản.

Thứ tự dòng phục vụ bài thực hành, không tạo thứ tự toàn cục của Kafka giữa hai partition. Nhãn dòng 1–8 cũng không phải một cột offset chung.

### 2.2. Điểm dừng để kiểm tra tái đồng bộ

Sau ba dòng đầu, lưu vị trí đọc tiếp C bằng `(12, 21)`. Lúc này O1 ở version 3 bằng 120, O2 ở version 2 bằng 75, tổng 195.

Tiếp tục ghi O3 và xóa O1, rồi dừng trước khi cập nhật C. Đích lúc dừng có O2 và O3 đang hoạt động, tổng 115, đồng thời giữ marker O1 đã xóa ở version 4.

Khởi động lại từ C `(12, 21)`. Giữ đích đã ghi và marker xóa; không nạp đè snapshot cũ lên nó trong lượt khởi động lại này. Những bản đã tác động có thể được đọc lại nhưng không được tạo tác động thêm.

### 2.3. Điều kiện end position của bài

Sau toàn bộ fixture, vị trí đọc tiếp cần đạt P0 15 và P1 23. Nếu đó cũng là hai vị trí cuối log thì dùng:

```text
E = (15, 23)
```

Các bảng lag phía sau đều gắn với điều kiện log hữu hạn này. Nếu log thực đã nhận thêm dữ liệu, phải lấy lại E phù hợp; không áp nguyên các số lag của fixture lên một nguồn đang tiếp tục tăng.

Các số 15 và 23 là end position theo quy ước tiếp theo sau bản ghi cuối, không phải offset bản ghi cuối. Bản ghi cuối nhìn thấy của fixture là P0:14 và P1:22.

## 3. Lập tập khóa chuẩn để kiểm chứng đích

### 3.1. Chuẩn phải đến từ dữ kiện có thẩm quyền

Tập khóa chuẩn của lần thực hành được suy ra từ snapshot và các thay đổi hợp lệ theo version. Không lấy chính bảng đích đang nghi ngờ sai làm expected rồi chỉ kiểm tra nó có tự khớp không.

Với fixture, có thể tính expected bằng tay như một tham chiếu độc lập. Khi triển khai thật, tham chiếu có thể đến từ snapshot nguồn nhất quán hoặc một phép tính lại độc lập trên tập raw có mốc chốt rõ. Phải nêu rõ phạm vi và thời điểm dữ liệu mà tham chiếu đại diện.

Không dùng thao tác “lấy dòng có offset lớn nhất cho mỗi order ID” làm oracle. O1 ở P0:14 mang version 3 cũ hơn delete version 4 tại P0:12; cách lấy dòng cuối đó sẽ cho kết quả sai.

### 3.2. Hai tập cần kiểm tra riêng

Tập khóa đang hoạt động kỳ vọng:

```text
K_active_expected = {O2, O3}
```

State kiểm soát kỳ vọng trên toàn bộ khóa của tình huống:

| Khóa | Latest version | Đã xóa? | Amount hoạt động |
|---|---:|---|---:|
| O1 | 4 | Có | Không có |
| O2 | 3 | Không | 90 |
| O3 | 1 | Không | 40 |

Do đó, tập khóa trong nơi kiểm soát là `{O1, O2, O3}`, trong khi bảng hoạt động chỉ có hai khóa. Không thấy O1 trong bảng hoạt động là điều đúng; không còn bằng chứng version xóa O1 trong kho kiểm soát lại là thiếu state cần thiết.

Tombstone không trở thành một hàng đơn hàng thứ tư. Một bản ghi log và một hàng trạng thái cuối là hai đơn vị khác nhau.

### 3.3. Không chỉ kiểm tra tập khóa

Có đủ O2 và O3 chưa chứng minh amount hoặc version đúng. Kiểm chứng cần nhiều lớp:

1. Khóa hợp lệ và không có hàng trùng khóa trong state có thẩm quyền.
2. Không thiếu khóa hoạt động cần có, không thừa khóa hoạt động không được có.
3. Version, trạng thái xóa và amount khớp tham chiếu trên từng khóa.
4. Marker xóa còn tồn tại cho O1.
5. Tổng bảng hoạt động bằng 130 và số đơn hoạt động bằng 2.
6. Tiến độ cuối được lưu đúng theo từng partition.

Count và sum là kiểm tra bổ trợ. Hai amount sai có thể bù nhau trong tổng; hai tập khóa khác nhau có thể cùng số lượng. So sánh theo khóa mới chỉ ra cụ thể hàng nào thiếu, thừa hoặc khác nội dung.

## 4. Chốt phạm vi so sánh trước khi lấy số liệu

Một đích đang tiếp tục được cập nhật không nên được so với một snapshot tham chiếu cũ mà không tính phần dữ liệu phát sinh sau mốc chốt. Ngược lại, source end mới hơn C có thể làm lag tăng dù lượt tái đồng bộ đã hoàn thành đúng phạm vi được giao.

Một biên bản kiểm chứng nên có:

```text
định danh nguồn/topic và tập partition
vị trí bắt đầu và end position đã chốt
snapshot khởi đầu hoặc snapshot tham chiếu
phiên bản quy tắc xử lý/adapter
định danh group, job và lần tái đồng bộ
snapshot hoặc thời điểm nhất quán của bảng đích
loại tiến độ đang đo: fetch, processed hay committed
```

Đối với fixture, phạm vi đầu vào nhìn thấy là P0 `[10,15)` và P1 `[20,23)`, với snapshot ban đầu đã cho. Ký hiệu nửa mở bao gồm điểm đầu, không gồm điểm cuối.

Nếu kiểm chứng trên hệ thống thật, cần sử dụng snapshot/transaction hoặc một cách lấy dữ liệu nhất quán phù hợp với nền tảng. Không đọc số lượng từ thời điểm này, tổng từ thời điểm khác rồi coi chúng cùng mô tả một trạng thái đích duy nhất.

Đích staging hoặc một snapshot kết quả theo run ID có thể giúp cố định phạm vi. Việc đặt tên staging không tự bảo đảm dữ liệu đầy đủ; vẫn cần so tập khóa và mốc nguồn đã công bố.
## 5. Đề thực hành: thu thập bằng chứng theo từng dòng

Trước khi xem phần tự đối chiếu, hãy tự thực hiện ba lượt: liên tục, dừng rồi đọc lại từ C đã lưu và dựng lại độc lập từ snapshot ban đầu.

Bảng nộp cho mỗi lượt cần có:

```text
địa chỉ bản ghi, khóa, version và loại thay đổi
quyết định áp dụng/bỏ qua, lý do theo state trước
trạng thái từng khóa sau dòng và tổng hoạt động
N sau dòng, C tại các mốc có lưu tiến độ
lag từng partition theo loại tiến độ được chỉ rõ
```

Khi thấy một bản trùng hoặc cũ, không tăng tác động nghiệp vụ nhưng vẫn phải giải quyết vị trí nguồn theo giao thức. Nếu bỏ bản ghi mà không cho frontier tiến qua nó, consumer có thể đọc lại cùng một vị trí mãi mãi.

Với xung đột cùng version khác nội dung, bài yêu cầu báo lỗi. Việc dừng hoặc chuyển nhánh cần giữ bằng chứng bền vững trước khi coi vị trí đã giải quyết. Fixture hiện không có xung đột đó; không thêm một dòng mới vào kết quả chính.

Trong lần đo thực, không lấy một offset cao bất kỳ làm N nếu còn tác vụ trước chưa hoàn tất. Ghi rõ loại tiến độ và nguồn lấy số liệu ở tiêu đề bảng để người khác có thể tái tính lag.

## 6. Tự đối chiếu lượt liên tục

Ký hiệu state:

- `v/a`: đơn hoạt động ở version v, amount a.
- `D4`: đơn không hoạt động, kho kiểm soát giữ deleted version 4.
- `—`: chưa có state cho khóa.

Bảng lag dùng `E - N`, với E cố định `(15, 23)` theo điều kiện fixture. Đây không phải bảng lag committed sau mọi dòng.

| Dòng | Quyết định và lý do | O1 | O2 | O3 | Tổng | N sau dòng | Lag theo N: P0, P1 |
|---:|---|---|---|---|---:|---|---|
| Snapshot | Khởi tạo state/version đã cho | 2/100 | 1/60 | — | 160 | (10, 20) | (5, 3) |
| 1 | Bỏ trùng O1: v2, amount 100 đã có | 2/100 | 1/60 | — | 160 | (11, 20) | (4, 3) |
| 2 | Áp dụng O2 v2: thay 60 bằng 75 | 2/100 | 2/75 | — | 175 | (11, 21) | (4, 2) |
| 3 | Áp dụng O1 v3: thay 100 bằng 120 | 3/120 | 2/75 | — | 195 | (12, 21) | (3, 2) |
| 4 | Thêm O3 v1 bằng 40 | 3/120 | 2/75 | 1/40 | 235 | (12, 22) | (3, 1) |
| 5 | Xóa O1 ở v4, giữ marker D4 | D4 | 2/75 | 1/40 | 115 | (13, 22) | (2, 1) |
| 6 | Tombstone không làm mất D4 | D4 | 2/75 | 1/40 | 115 | (14, 22) | (1, 1) |
| 7 | Bỏ O1 v3 vì thấp hơn marker v4 | D4 | 2/75 | 1/40 | 115 | (15, 22) | (0, 1) |
| 8 | Áp dụng O2 v3: thay 75 bằng 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) | (0, 0) |

Sau dòng 7, P0 đã hết phạm vi nguồn, nhưng P1 còn một vị trí chưa giải quyết. Không dùng trạng thái P0 để báo cả nhóm đã hoàn thành.

Dòng 6 và dòng 7 không đổi tổng, nhưng vẫn làm N tiến. Mục đích của chúng khác nhau: tombstone giữ nguyên marker, còn upsert cũ bị từ chối tác động do version thấp.

### 6.1. Mốc lưu sau ba dòng

Sau dòng 3:

```text
N = (12, 21)
C được lưu = (12, 21)
E = (15, 23)
lag_processed = (3, 2)
lag_committed = (3, 2)
```

Trạng thái đích là O1 bằng 120, O2 bằng 75, tổng 195. Các lag còn lại mô tả vị trí nguồn của phần chưa đi qua mốc này; không thể diễn giải chúng thành số đơn còn thiếu trong bảng.

Trong năm bản ghi còn lại có một tombstone và một upsert cũ không làm đổi state cuối. Một đơn hàng có thể xuất hiện nhiều lần trong log, nên backlog vị trí và cardinality đơn hàng là hai đại lượng khác nhau.

### 6.2. Tổng bằng bao nhiêu không quyết định lag

Tổng lần lượt đi qua 195, 235 rồi 115, trong khi N vẫn tăng. Dữ liệu có thể cập nhật giảm hoặc xóa đơn, nên lag giảm không có nghĩa tổng amount phải tăng.

Ngược lại, tổng giữ 115 qua tombstone và upsert cũ cũng không có nghĩa consumer ngừng tiến. Muốn chẩn đoán tiến độ, phải nhìn đúng offset và quyết định, không dùng việc tổng không đổi làm bằng chứng job bị treo.

## 7. Tự đối chiếu lúc dừng và khởi động lại

### 7.1. Bảng trước dừng

Sau khi lưu C tại dòng 3, hai dòng tiếp theo đã ghi đích nhưng chưa lưu tiến độ mới:

| Mốc | Tổng đích | N | C | Lag theo N | Lag theo C |
|---|---:|---|---|---|---|
| Sau dòng 3 | 195 | (12, 21) | (12, 21) | (3, 2) | (3, 2) |
| Sau dòng 4 | 235 | (12, 22) | (12, 21) | (3, 1) | (3, 2) |
| Sau dòng 5, trước dừng | 115 | (13, 22) | (12, 21) | (2, 1) | (3, 2) |

Lag committed không đổi vì C không đổi. Đích đã có hai tác động mà checkpoint/commit nguồn chưa phản ánh; lần khởi động tiếp theo phải chấp nhận đọc lại chúng.

Không lấy riêng tổng 115 hoặc một dòng log “đã xóa O1” để tự nâng C. Cần sử dụng ranh giới tiến độ có thẩm quyền theo giao thức đã thiết kế.

### 7.2. Bảng của lượt đọc lại

Khi khởi động, N của lượt mới bắt đầu từ C `(12, 21)`, còn state đích giữ O1 D4, O2 2/75 và O3 1/40. Lag theo N lại là `(3, 2)` dù một phần tác động đích đã tồn tại.

Đọc các dòng còn lại theo thứ tự dòng gốc: 4, 5, 6, 7, 8.

| Dòng gốc | Quyết định sau khởi động | O1 | O2 | O3 | Tổng | N | Lag theo N |
|---:|---|---|---|---|---:|---|---|
| Trước đọc | Giữ đích, dùng C làm điểm đọc | D4 | 2/75 | 1/40 | 115 | (12, 21) | (3, 2) |
| 4 | Bỏ trùng O3 v1/40 | D4 | 2/75 | 1/40 | 115 | (12, 22) | (3, 1) |
| 5 | Bỏ delete lặp: O1 đã D4 | D4 | 2/75 | 1/40 | 115 | (13, 22) | (2, 1) |
| 6 | Tombstone vẫn giữ marker D4 | D4 | 2/75 | 1/40 | 115 | (14, 22) | (1, 1) |
| 7 | Bỏ O1 v3 cũ, không khôi phục đơn | D4 | 2/75 | 1/40 | 115 | (15, 22) | (0, 1) |
| 8 | O2 v3 thay 75 bằng 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) | (0, 0) |

Hai tác động đã có được đọc lại an toàn: O3 không bị cộng thêm 40 và delete O1 không trừ thêm lần nữa. Marker D4 ngăn upsert cũ làm sống lại đơn.

Nếu không có lần lưu trung gian trong lượt mới, C vẫn `(12, 21)` cho tới khi lưu cuối. Lúc đó, lag theo N đã bằng 0 nhưng lag theo C còn `(3, 2)`. Sau khi xác nhận lưu C bằng `(15, 23)`, lag theo C mới bằng `(0, 0)` dưới điều kiện E đang xét.

Một dashboard hiển thị loại lag nào sẽ tạo diễn biến khác nhau. Ghi rõ loại chỉ số giúp tránh kết luận sai rằng đích chưa thay đổi hoặc chưa có tiến độ chỉ vì committed lag giữ nguyên trong một khoảng.

### 7.3. Ba điều phải đúng tại lần lưu cuối

Trước khi báo lần tái đồng bộ đã hoàn tất, cần xác nhận:

```text
Đích:
    O1 D4; O2 v3/90; O3 v1/40

Tiến độ xử lý:
    N = (15, 23), không còn phần chưa bảo vệ trong phạm vi

Tiến độ phục hồi:
    C = (15, 23) đã lưu thành công theo giao thức
```

Nếu sink commit đã thành công nhưng client mất xác nhận, cần tra cứu hoặc áp dụng lại an toàn. Không chỉ đo việc vòng xử lý đã đi tới dòng cuối rồi tự báo cả ba điều trên.

## 8. Đối chiếu lượt dựng lại độc lập

Lượt dựng lại bắt đầu từ snapshot O1 2/100, O2 1/60, chưa có O3 và tiến độ `(10, 20)`. State của lượt trước không được dùng lẫn vào phép thử này.

Đọc đủ fixture với cùng quy tắc version tạo kết quả giống bảng liên tục. Tại mốc cuối đã được bảo vệ, so sánh:

| Lượt | Khóa hoạt động | State kiểm soát O1 | Count hoạt động | Tổng | Vị trí cuối |
|---|---|---|---:|---:|---|
| Liên tục | O2, O3 | Deleted v4 | 2 | 130 | (15, 23) |
| Dừng và khởi động lại | O2, O3 | Deleted v4 | 2 | 130 | (15, 23) |
| Dựng lại từ snapshot | O2, O3 | Deleted v4 | 2 | 130 | (15, 23) |

Ngoài bảng tóm tắt, phải so O2 đúng version 3/amount 90 và O3 đúng version 1/amount 40. Count 2 và sum 130 chưa thay được các kiểm tra đó.

Có thể lưu các kết quả vào các bảng hoặc snapshot cách ly theo run ID để so sánh, nhưng lớp chọn bản công bố có thẩm quyền vẫn cần rõ. Run ID phục vụ lineage, không tự làm dữ liệu của cùng đơn trở thành các đơn khác nhau.

Việc tái dựng đúng từ snapshot và fixture chứng minh phép xử lý trên phạm vi đã cho. Nó không tự chứng minh snapshot nguồn trong một môi trường thật đã được lấy nhất quán với log. Điều đó cần bằng chứng về cơ chế snapshot/log và các mốc nguồn thực tế.

## 9. Vì sao lag bằng 0 vẫn cần tập khóa chuẩn?

Một số trạng thái sai vẫn có thể đi cùng C bằng end position:

| Sai lệch | Điều lag không thể tự chỉ ra | Kiểm tra phát hiện |
|---|---|---|
| O1 bị khôi phục bởi version 3 | Consumer có thể đã đọc và commit hết log | Khóa hoạt động thừa O1, sai trạng thái so marker D4 |
| O3 không được ghi | Commit nguồn có thể đã vượt một tác động chưa có | Khóa thiếu O3 |
| O2 vẫn amount 75/version 2 | Dòng cuối có thể bị bỏ hoặc áp dụng sai | So version và amount theo khóa |
| Hai hàng O3 trong một đích append | C vẫn có thể đạt cuối | Tính duy nhất theo khóa và đối soát nội dung |
| Marker O1 bị mất | Bảng hoạt động hiện tại có thể còn đúng | Kiểm tra kho kiểm soát version riêng |
| Hai amount sai bù nhau trong tổng | Tổng có thể vẫn bằng 130 | So từng hàng với tham chiếu |

Đó là lý do tiêu chí hoàn thành cần cả tiến độ và trạng thái. Lag là phép đo tiến độ nguồn theo định nghĩa, không phải checksum của toàn bộ dữ liệu đích.

Ngược lại, tập khóa đúng tại một snapshot chưa chứng minh nguồn đã hết công việc. P1 còn một bản cập nhật O2 ở dòng 8 khi P0 đã bắt kịp, nên phải chờ đủ tiến độ cả hai phân vùng trước khi xác nhận kết quả cuối của phạm vi.
## 10. Kiểm tra tập khóa bằng các phép hiệu tập hợp

Gọi A là tập khóa hoạt động thực tế và K là tập khóa hoạt động chuẩn. Với bài tập, K bằng `{O2, O3}`.

```text
Thiếu = K - A
Thừa = A - K
```

Nếu cả hai tập hiệu rỗng, các tập khóa khớp. Sau đó vẫn cần so version/amount trên các khóa giao nhau và kiểm tra marker xóa.

### 10.1. Kiểm tra key null và trùng trước khi so tập

Một thao tác chuyển bảng thành tập có thể che việc một key xuất hiện hai lần. Vì vậy, cần kiểm tra tính duy nhất trước:

```sql
SELECT order_id, COUNT(*) AS row_count
FROM actual_order_state
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Đồng thời kiểm tra các khóa null hoặc không hợp lệ theo schema. Bảng kiểm soát cần đúng một state có thẩm quyền cho mỗi order ID trong mô hình này.

Truy vấn trùng trả về rỗng là kết quả mong đợi. Nó không chứng minh bảng đã có đủ các khóa; bước so expected vẫn cần chạy.

### 10.2. Bảng expected cho state cuối

Có thể nạp tham chiếu học tập vào một bảng thử có cấu trúc:

```text
expected_order_state:
    order_id, latest_version, is_deleted, amount

O1, 4, true,  null
O2, 3, false, 90
O3, 1, false, 40
```

Đây là state kiểm soát chuẩn, không phải ba đơn đang hoạt động. Hai bảng expected/actual cần dùng cùng kiểu dữ liệu, đơn vị và ý nghĩa null để việc so sánh có giá trị.

Trong SQL thực hành, có thể tạo bảng expected bằng các hằng hoặc nạp file thử. Không viết expected bằng cách sao chép actual sau khi job kết thúc rồi gọi đó là tham chiếu độc lập.

### 10.3. Tìm khóa hoạt động thiếu

```sql
SELECT e.order_id
FROM expected_order_state e
LEFT JOIN actual_order_state a
    ON a.order_id = e.order_id
   AND a.is_deleted = FALSE
WHERE e.is_deleted = FALSE
  AND a.order_id IS NULL;
```

Kết quả mong đợi là không có dòng. Nếu O3 bị mất hoặc bị đánh dấu xóa sai, O3 xuất hiện ở kết quả này.

### 10.4. Tìm khóa hoạt động thừa

```sql
SELECT a.order_id
FROM actual_order_state a
LEFT JOIN expected_order_state e
    ON e.order_id = a.order_id
   AND e.is_deleted = FALSE
WHERE a.is_deleted = FALSE
  AND e.order_id IS NULL;
```

Kết quả mong đợi là không có dòng. Nếu O1 sống lại, O1 xuất hiện như khóa thừa trong tập hoạt động dù nó vẫn là một khóa thuộc lịch sử tình huống.

### 10.5. So state kiểm soát và amount với null rõ ràng

Trước hết tìm khóa kiểm soát thiếu/thừa trên toàn bộ `{O1, O2, O3}`, không chỉ tập active. Sau khi xác nhận key duy nhất, có thể kiểm tra các hàng cùng key:

```sql
SELECT
    e.order_id,
    e.latest_version AS expected_version,
    a.latest_version AS actual_version,
    e.is_deleted AS expected_deleted,
    a.is_deleted AS actual_deleted,
    e.amount AS expected_amount,
    a.amount AS actual_amount
FROM expected_order_state e
JOIN actual_order_state a
    ON a.order_id = e.order_id
WHERE a.latest_version <> e.latest_version
   OR a.is_deleted <> e.is_deleted
   OR (
       e.is_deleted = FALSE
       AND (a.amount IS NULL OR a.amount <> e.amount)
   )
   OR (
       e.is_deleted = TRUE
       AND a.amount IS NOT NULL
   );
```

Truy vấn giả định `latest_version` và `is_deleted` không null theo schema, và amount expected của đơn active không null. Nếu schema cho phép khác, phải viết kiểm tra null tương ứng; không dùng một phép so sánh với null rồi mặc định nó luôn hoạt động như so số.

Với mô hình hai bảng, so active ở bảng hoạt động và marker ở bảng kiểm soát riêng. Không ép đích xóa vật lý hàng hoạt động phải có cột marker nếu marker thực sự nằm ở nơi có thẩm quyền khác.

### 10.6. Kiểm tra tổng và count sau khi so hàng

```sql
SELECT
    COUNT(*) AS active_order_count,
    COALESCE(SUM(amount), 0) AS active_amount_total
FROM actual_order_state
WHERE is_deleted = FALSE;
```

Kết quả mong đợi cuối là count 2 và total 130. O1 deleted không được tính như một hàng hoạt động amount 0.

Các truy vấn là minh họa trên schema logic. Chúng chưa được chạy trên một database trong bài; cần điều chỉnh tên/kiểu theo đích thực và lấy actual từ một trạng thái nhất quán để đối chiếu.

## 11. Quy trình tái đồng bộ có mốc chốt

### 11.1. Chuẩn bị phạm vi và tham chiếu

Chốt snapshot khởi đầu, vị trí bắt đầu, end position và quy tắc version. Với fixture, đó là snapshot đã cho, đầu `(10, 20)`, cuối `(15, 23)` dưới điều kiện log kết thúc tại đó.

Xác định một đích/candidate có thể kiểm chứng, cùng run ID và phiên bản adapter. Nếu tái đồng bộ chạy song song với luồng trực tiếp, cần một giao thức công bố và mốc bàn giao; không để hai job ghi đè cùng khóa tùy thứ tự hoàn tất.

### 11.2. Theo dõi trong khi chạy

Thu thập N/C/E theo từng partition và quyết định sau từng dòng. Giữ metric/log đủ để phân biệt áp dụng mới, cùng version/cùng nội dung, thấp version, tombstone và xung đột.

Dữ liệu đã được bỏ tác động hợp lệ vẫn giúp frontier tiến. Dữ liệu lỗi chưa được bảo vệ cần một trạng thái riêng; không ép mọi exception vào cùng bộ đếm “đã xử lý”.

Nếu một partition chậm, xem request đích, lỗi lặp, quyền sở hữu và backlog của chính partition đó. Không đánh đồng “P0 đã bằng 0” với cả group hoàn tất khi P1 còn việc.

### 11.3. Chốt đầu ra sau khi xử lý đủ phạm vi

Khi N đã đạt E, còn cần xác nhận mọi ghi đích và trạng thái kiểm soát đã bền vững, checkpoint/commit được lưu theo hợp đồng và không có tác vụ cũ có thể ghi lùi sau đó.

Nếu C chưa đạt E, việc đọc lại sau lỗi vẫn có thể xảy ra. Có thể đích đã đúng, nhưng tiêu chí phục hồi cuối chưa đạt. Lưu báo cáo phân biệt trạng thái này thay vì chỉ ghi một nhãn “done”.

Một bước công bố snapshot có thể cần quyền riêng và thao tác nguyên tử theo nền tảng lakehouse/database. Đối chiếu candidate trước công bố không thay kiểm tra rằng bản người tiêu thụ đang đọc đúng là candidate đã xác nhận.

### 11.4. Chạy kiểm tra tập chuẩn và lưu bằng chứng

Lưu kết quả không trùng key, không thiếu/thừa khóa, không khác version/amount và marker O1 đúng. Lưu count 2, sum 130 cùng vector vị trí cuối và end position được dùng.

Báo cáo một query trả về rỗng nên ghi nó kiểm tra điều gì và expected là gì. Một file ảnh “mọi ô đều xanh” không đủ để người khác hiểu phạm vi nguồn hoặc ngữ nghĩa marker.

Trong nền tảng dữ liệu, các bước kiểm chứng có thể được điều phối cùng mô hình SQL, Spark hoặc dbt và gắn với snapshot lakehouse. Cần giữ lineage từ dòng nguồn tới state và kết quả kiểm tra, không chỉ giữ tổng trong dashboard.

### 11.5. So với lượt tham chiếu độc lập

Lượt dựng lại từ snapshot nên có đầu vào và state ban đầu xác định riêng. Đối chiếu kết quả với lượt phục hồi theo key, version, trạng thái xóa, amount và tiến độ.

Hai lần chạy dùng chung một hàm xử lý có thể lặp cùng lỗi. Vì vậy, expected tính tay từ fixture và các bất biến độc lập như O1 phải giữ D4 vẫn có giá trị ngoài việc hai job cho cùng output.

Không cộng các kết quả của ba lượt thực hành vào một bảng tổng chung. Chúng là ba phép đối chiếu của cùng tình huống, không phải ba tập đơn hàng độc lập cần cộng dồn.

## 12. Ánh xạ mẫu Debezium thật khi thực hành

Tình huống yêu cầu lưu một thông điệp thật từ môi trường thử và chỉ rõ cách ánh xạ từng trường. Cần giữ key, value và metadata Kafka từ công cụ quan sát, cùng thông tin connector/phiên bản/biến đổi liên quan.

| Nội dung trong bài | Cần chỉ rõ ở bằng chứng thật |
|---|---|
| `order_id` | Trường key hoặc payload thực sự cung cấp danh tính; key của tombstone còn giữ không? |
| Version nghiệp vụ | Trường có thẩm quyền và phạm vi tăng theo đơn; không thay bằng offset |
| Upsert thay thế | Trường giá trị mới, kiểu và đơn vị, quy tắc chuẩn hóa op |
| Delete | Biểu diễn bản xóa và nơi lấy được mốc version để giữ |
| Tombstone | Value rỗng thực tế, key và quyết định không xóa marker nghiệp vụ |
| Partition/offset | Metadata đúng topic/partition, không nhầm với log nguồn cơ sở dữ liệu |
| E/C/N trong báo cáo | Công cụ/API hoặc sổ tiến độ cung cấp từng loại, thời điểm và group tương ứng |

Một mẫu chỉ có upsert chưa chứng minh cách adapter xử lý delete hoặc tombstone. Đánh dấu loại chưa có bằng chứng thay vì dựng payload giả để gọi là quan sát thật.

Nếu mẫu thật không có version nghiệp vụ như fixture, cần ghi rõ thiếu điều kiện để áp cùng hợp đồng. Không đổi tên vị trí log nguồn hoặc offset Kafka thành version mà chưa chứng minh ý nghĩa so sánh.

Fixture không có timestamp, nên bảng học tập không đo được latency thời gian. Nếu báo cáo thời gian ở lab thật, cần chỉ rõ timestamp và ranh giới quan sát, đồng hồ/timezone/đơn vị cùng tính chất của dữ liệu đang đo. Không lấy chênh lệch offset để gán thành giây.

Khi xuất dữ liệu, giữ phân biệt value rỗng, object có trường null và chuỗi ký tự `"null"`. Việc công cụ hiển thị chúng gần giống nhau không có nghĩa adapter được phép dùng chung nhánh.
## 13. Đọc kết quả để điều tra sai lệch

Có thể dùng trình tự sau khi một lần tái đồng bộ không đạt tiêu chí:

1. **Kiểm tra phạm vi.** Expected, actual và E có cùng mốc nguồn, cùng tập partition và cùng định nghĩa state không?
2. **Kiểm tra loại tiến độ.** Số đang xem là fetch, processed hay committed? Còn tác vụ hoặc giao dịch nào chưa hoàn tất không?
3. **Kiểm tra cấu trúc khóa.** Có null/trùng, thiếu namespace hoặc adapter làm mất key không?
4. **Kiểm tra version và xóa.** Marker O1 còn 4 không? Có lệnh ghi vô điều kiện hoặc xử lý tombstone xóa marker không?
5. **Kiểm tra dữ liệu từng khóa.** O2 đã nhận bản thay thế 90 chưa, O3 có đúng 40 không?
6. **Đối chiếu lần phục hồi.** State đích, state kiểm soát và tiến độ có cùng ranh giới có thể khôi phục không?
7. **Sửa theo bằng chứng.** Tính lại vào candidate hoặc dùng điều chỉnh có định danh, phối hợp với writer đang sống và kiểm chứng lại đúng phạm vi bị ảnh hưởng.

Không reset offset chỉ để chỉ số lag về 0. Không xóa marker O1 chỉ vì nó không thuộc tập active. Hai thao tác đó có thể làm báo cáo tiến độ đẹp hơn trong khi mất khả năng chứng minh dữ liệu.

Nếu phát hiện expected và actual khác mốc chốt, trước hết đưa chúng về cùng phạm vi rồi mới kết luận pipeline sai. Nếu phát hiện cùng version khác nội dung, giữ bằng chứng và xử lý xung đột; không tự chọn payload giúp tổng trở lại 130.

Các kết quả kiểm chứng phải được gắn với lần chạy và phiên bản logic. Một báo cáo cũ đạt không chứng minh candidate hiện tại đạt nếu dữ liệu hoặc adapter đã thay đổi.

## 14. Bài tập củng cố

Dùng đúng dữ kiện `phat-lai-cdc`. Mọi tính lag trong câu hỏi dùng end position `(15, 23)` theo điều kiện log hữu hạn của bài, trừ khi câu nói rõ thay đổi.

### Bài 1: Tính lag sau ba dòng đầu

N và C đều là `(12, 21)`. Tính lag từng partition. Vì sao không dùng `23 - 12` hoặc một offset lớn nhất chung để báo backlog của cả nguồn?

### Bài 2: Hai loại lag lúc dừng

Sau dòng 5, N là `(13, 22)` nhưng C vẫn `(12, 21)`. Tính lag theo N và theo C. Tổng bảng hoạt động lúc này là bao nhiêu? Việc hai loại lag khác nhau có tự chứng minh đích sai không?

### Bài 3: Đầu lượt khởi động lại

Consumer mới bắt đầu từ C `(12, 21)`, còn đích đã có O3 và marker xóa O1. Vì sao lag theo N của lượt mới là `(3, 2)` dù hai bản đã có tác động? Nêu quyết định với hai dòng được đọc lại đó.

### Bài 4: Một partition đã bắt kịp

Sau dòng 7 của lượt liên tục, N là `(15, 22)`. Tính lag từng partition và nêu thay đổi nghiệp vụ còn lại. Có thể coi cả lần tái đồng bộ hoàn tất vì P0 đã lag 0 không?

### Bài 5: Tập khóa chuẩn

Nêu tập active expected và state kiểm soát expected cuối của từng O1/O2/O3. Nếu chỉ kiểm tra hai khóa hoạt động, lỗi nào liên quan tới O1 có thể chưa phát hiện?

### Bài 6: Lag 0 và dữ liệu sai

Một đích đã lưu C `(15, 23)` nhưng O1 bị upsert cũ khôi phục thành 120. Lag theo C là bao nhiêu và kiểm tra tập nào phát hiện lỗi? Tổng cuối sai sẽ là bao nhiêu nếu O2/O3 vẫn đúng?

### Bài 7: Count và sum chưa đủ

Một người chỉ nộp count 2 và sum 130. Vì sao còn cần kiểm tra key, version và amount? Hãy nêu các nhóm phép so sánh cần chạy mà không thay dữ liệu gốc của bài.

### Bài 8: N đã tới cuối nhưng C chưa lưu

Ở cuối lượt đọc lại, đích đúng và N `(15, 23)`, nhưng chưa lưu C cuối. Nếu không có lần lưu trung gian, C còn giá trị nào và committed lag là bao nhiêu? Báo cáo nên phân biệt điều gì?

### Bài 9: End position đã thay đổi

Tình huống tổng quát độc lập: sau khi fixture được xử lý, log thật có thêm dữ liệu và E không còn `(15, 23)`. Có thể dùng số lag cuối của bảng học tập để khẳng định consumer thật đã bắt kịp không? Cần ghi nhận những mốc nào?

### Bài 10: Dựng lại và lấy mẫu thật

Lượt dựng lại độc lập bắt đầu bằng state và vị trí nào? Khi thực hành Debezium, cần bổ sung bằng chứng gì để không nhầm version nghiệp vụ, metadata Kafka và biểu diễn tombstone?

## 15. Tự đối chiếu phần củng cố

**Bài 1.** Lag là `(15 - 12, 23 - 21) = (3, 2)`. Mỗi phép trừ phải cùng partition; trộn 23 của P1 với 12 của P0 không mô tả một backlog có ý nghĩa. Một offset chung mất thông tin tiến độ riêng của hai phân vùng.

**Bài 2.** Lag processed là `(2, 1)`, committed là `(3, 2)`, tổng hoạt động 115. Sự khác nhau được giải thích bởi đích đã ghi nhưng tiến độ nguồn chưa lưu. Cần kiểm tra giao thức phục hồi và khả năng áp dụng lại; không kết luận đích sai chỉ từ hai lag khác nhau.

**Bài 3.** N của lượt mới xuất phát từ ranh giới đã lưu, nên phần log cần đi qua lại vẫn có năm vị trí trong fixture. O3 v1/40 là cùng trạng thái đã có, delete O1 v4 cũng trùng với D4; cả hai bỏ tác động lặp nhưng cho tiến độ đi qua theo giao thức. Không cộng 40 hoặc trừ 120 thêm lần nữa.

**Bài 4.** Lag là `(0, 1)`. P1:22 còn cập nhật O2 từ version 2/75 thành version 3/90. Chưa hoàn tất cả phạm vi; tổng trước dòng cuối là 115 và sau dòng cuối mới là 130.

**Bài 5.** Active expected `{O2, O3}`. Kho kiểm soát cần O1 deleted v4, O2 active v3/90, O3 active v1/40. Chỉ xem active có thể chưa phát hiện marker O1 đã bị mất, trong khi lỗi đó mở nguy cơ một bản cũ làm sống lại đơn ở lần phát lại sau.

**Bài 6.** Lag committed vẫn `(0, 0)` theo E đã giả định. O1 là khóa thừa trong tập active và khác state expected deleted v4. Tổng sai thành `120 + 90 + 40 = 250`. Lag không thay kiểm chứng tính đúng của sink.

**Bài 7.** Count/sum có thể trùng dù khóa hoặc nội dung khác. Cần kiểm tra key null/trùng, khóa active thiếu/thừa, tập kiểm soát thiếu/thừa, version/trạng thái/amount theo từng khóa và riêng marker D4. Sau đó count 2, sum 130 là bằng chứng bổ trợ cùng tiến độ cuối.

**Bài 8.** C vẫn `(12, 21)`, committed lag còn `(3, 2)`. Báo cáo phải tách đầu ra/state đã đúng, xử lý đã tới cuối và điểm phục hồi cuối chưa lưu. Sau xác nhận lưu C `(15, 23)`, committed lag mới bằng 0 trong phạm vi này.

**Bài 9.** Không. Cần lấy E hiện tại hoặc chốt E của đúng phạm vi đánh giá, ghi N/C cùng group và thời điểm/phạm vi tương ứng. Một job có thể hoàn thành phạm vi replay đã chốt mà chưa bắt kịp nguồn đang ghi mới; hai kết luận này phải được diễn đạt riêng.

**Bài 10.** Khởi tạo O1 v2/100, O2 v1/60, chưa có O3 và vị trí `(10, 20)`. Bổ sung mẫu thật có key, value, metadata topic/partition/offset, thông tin connector/phiên bản/biến đổi và bảng ánh xạ từng trường. Version phải có ngữ nghĩa theo đơn; tombstone value rỗng không được nhầm chuỗi `"null"` hoặc object có null, và key cần còn để biết nó thuộc đơn nào.

## 16. Mẫu báo cáo kiểm chứng

Một báo cáo hoàn thành có thể dùng cấu trúc sau, kèm bảng từng dòng và kết quả truy vấn thay vì chỉ điền nhãn đạt:

```text
Tình huống: phat-lai-cdc
Dữ liệu: fixture mô phỏng sau chuyển đổi
Phạm vi đầu vào: P0 [10,15), P1 [20,23)
Quy ước: offset đọc tiếp; so offset trong cùng partition
End position dùng tính lag: (15,23), với điều kiện đây là cuối log

Tham chiếu:
    active keys = {O2,O3}
    O1 = deleted version 4
    O2 = active version 3 amount 90
    O3 = active version 1 amount 40

Kết quả từng lượt:
    bảng liên tục sau từng dòng
    bảng trước dừng với N/C riêng
    bảng đọc lại sau từng dòng
    bảng dựng lại và so state cuối

Kiểm tra đích:
    key null/trùng
    active key thiếu/thừa
    state kiểm soát thiếu/thừa và khác nội dung
    marker O1
    count hoạt động = 2, sum = 130

Tiến độ cuối:
    N = (15,23)
    C = (15,23), nếu đã xác nhận lưu cuối
    lag_processed = (0,0)
    lag_committed = (0,0), khi C cuối đã lưu

Mẫu Debezium thật:
    tham chiếu mẫu từ môi trường thử và bảng ánh xạ
    trường/loại thay đổi chưa có bằng chứng ghi rõ chưa xác nhận
```

Cấu trúc này là mục tiêu của bài nộp, không phải báo cáo rằng một môi trường Kafka thật đã đạt. Nếu một mục chưa được thực hiện hoặc một mốc chưa lưu, ghi đúng trạng thái thay vì sao chép giá trị expected vào cột actual.

Một kết luận đủ bằng chứng gắn tiến độ từng phân vùng với tập khóa và state kiểm soát cuối. Trong tình huống này, lag bằng 0 theo điều kiện đã chốt, active chỉ có O2/O3, tổng 130 và marker O1 version 4 cùng cho biết lần tái đồng bộ đã đạt phạm vi yêu cầu. Thiếu một trong các lớp kiểm tra đó vẫn có thể để lại sai lệch mà một con số tổng hoặc lag riêng lẻ không phát hiện được.