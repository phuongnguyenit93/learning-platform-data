# Đảm bảo tính nhất quán khi sao lưu cơ sở dữ liệu và ứng dụng đang chạy

## 1. Mục tiêu và phạm vi

Một tác vụ sao lưu có thể kết thúc với mã thoát bằng 0 nhưng vẫn tạo ra dữ liệu không thể phục hồi đúng. Với ứng dụng đang chạy trên Ubuntu, điều cần bảo vệ là **một trạng thái hợp lệ của dữ liệu**, không chỉ một tập tin đã được chép hết.

Sau bài này, bạn có thể:

- Phân biệt tính nhất quán ở tầng hệ thống tệp, giao dịch và nghiệp vụ.
- Chọn giữa dừng có kiểm soát, công cụ sao lưu trực tuyến của cơ sở dữ liệu và snapshot có điều phối.
- Xác định ranh giới nhất quán giữa cơ sở dữ liệu, tệp đính kèm và các tiến trình ghi nền.
- Thực hành sao lưu, phục hồi và kiểm chứng một cơ sở dữ liệu SQLite tổng hợp khi có tiến trình ghi.

Bài học thuộc phần **Sao lưu và phục hồi** của Linux. Ubuntu là môi trường thực hành; các sản phẩm cơ sở dữ liệu vẫn có quy trình riêng theo phiên bản. Không áp dụng một lệnh của SQLite cho PostgreSQL hay MySQL chỉ vì chúng cùng chạy trên Linux.

> Chỉ thực hiện trên dữ liệu bạn được phép quản trị. Bài lab dùng thư mục tạm và dữ liệu giả, không yêu cầu quyền root, không dừng dịch vụ và không ghi đè cơ sở dữ liệu có sẵn.

## 2. Tính nhất quán cần được bảo vệ ở đâu?

### 2.1. Ba tầng kiểm tra

| Tầng | Câu hỏi cần trả lời | Ví dụ lỗi |
| --- | --- | --- |
| Hệ thống tệp | Bản chụp có cấu trúc hệ thống tệp hợp lệ không? | Metadata của hệ thống tệp không khớp với các khối dữ liệu |
| Cơ sở dữ liệu | Các trang dữ liệu, chỉ mục và nhật ký có thể tạo thành trạng thái giao dịch hợp lệ không? | Chỉ có một phần thay đổi của giao dịch hoặc thiếu nhật ký phục hồi |
| Ứng dụng/nghiệp vụ | Các thành phần có cùng ranh giới dữ liệu và thỏa quy tắc nghiệp vụ không? | Bản ghi hóa đơn tồn tại nhưng tệp PDF tương ứng chưa được sao lưu |

Các nhãn thường gặp:

- **Crash-consistent**: trạng thái giống như hệ thống mất điện tại một thời điểm. Phần mềm có thể phải phát lại nhật ký hoặc hoàn tác giao dịch khi khởi động.
- **Transaction-consistent**: cơ sở dữ liệu được phục hồi về một ranh giới giao dịch hợp lệ; không giữ lại nửa giao dịch.
- **Application-consistent**: các tài nguyên liên quan của ứng dụng được phối hợp để phục hồi đúng nghiệp vụ.

Không nên hiểu các nhãn này như chứng nhận tự động. Hãy ghi rõ tài nguyên nào được bảo vệ và bằng cơ chế nào. Một snapshot có thể phù hợp để cơ sở dữ liệu tự phục hồi sau sự cố, nhưng chưa chứng minh rằng tệp tải lên và hàng đợi công việc đã khớp với cơ sở dữ liệu.

### 2.2. Ví dụ giao dịch chuyển điểm

Hai tài khoản giả có tổng cộng 2.000 điểm:

| Trạng thái | Tài khoản A | Tài khoản B | Tổng |
| --- | ---: | ---: | ---: |
| Trước giao dịch | 1.000 | 1.000 | 2.000 |
| Sau khi chuyển 100 điểm từ A sang B | 900 | 1.100 | 2.000 |

Nếu một quy trình xuất tự viết đọc A trước giao dịch rồi đọc B sau giao dịch, kết quả có thể là 1.000 + 1.100 = 2.100. Mỗi truy vấn riêng lẻ đều thành công, nhưng toàn bộ bản xuất không đại diện cho cùng một trạng thái.

Công cụ sao lưu phải có ranh giới đọc phù hợp, chẳng hạn snapshot giao dịch do chính cơ sở dữ liệu quản lý. Công cụ cũng không sửa được lỗi nghiệp vụ đã được ứng dụng commit trước đó.

## 3. Vì sao chép tệp thông thường chưa đủ?

Các công cụ như `cp`, `tar` và `rsync` không tự hiểu quan hệ giữa các trang dữ liệu, giao dịch và nhật ký của ứng dụng. Trong khi công cụ đang đi từ tệp đầu tiên đến tệp cuối cùng, ứng dụng có thể tiếp tục thay đổi dữ liệu.

Ba cách suy luận dễ sai:

1. **“Đã chạy `sync` nên chép lúc nào cũng được.”** Việc đẩy dữ liệu mà hệ điều hành quản lý xuống thiết bị không tạo ra snapshot giao dịch và không ngăn các lần ghi tiếp theo.
2. **“Không có người dùng truy cập nên dữ liệu đứng yên.”** Worker, lịch chạy, tác vụ dọn dẹp, tiến trình nền của cơ sở dữ liệu hoặc một nút ứng dụng khác vẫn có thể ghi.
3. **“Tổng kích thước và checksum khớp nên phục hồi chắc chắn đúng.”** Checksum giúp phát hiện thay đổi của chính hiện vật đã sao lưu; nó không chứng minh hiện vật đó nhất quán ngay từ lúc tạo.

Với PostgreSQL, sao chép tệp trực tiếp theo cách thông thường đòi hỏi dừng máy chủ cơ sở dữ liệu. Snapshot khi máy chủ đang chạy chỉ khả dụng nếu đáp ứng yêu cầu chụp nhất quán, bao gồm WAL và các vị trí lưu trữ liên quan. Nếu dữ liệu trải trên nhiều volume, các ảnh chụp phải được điều phối đúng; chụp lần lượt không tương đương chụp đồng thời. Xem [tài liệu PostgreSQL về sao lưu ở mức hệ thống tệp](https://www.postgresql.org/docs/current/backup-file.html).

## 4. Chọn phương pháp theo ranh giới dữ liệu

| Phương pháp | Phù hợp khi | Điều kiện nhất quán | Điểm cần đánh đổi |
| --- | --- | --- | --- |
| Dừng có kiểm soát rồi sao lưu | Có cửa sổ bảo trì và quy mô cho phép | Ngăn mọi nguồn ghi, đóng ứng dụng và cơ sở dữ liệu đúng quy trình, lấy đủ thành phần | Gián đoạn dịch vụ trong thời gian tương ứng |
| Sao lưu logic trực tuyến | Cần xuất dữ liệu trong lúc vẫn phục vụ giao dịch | Công cụ dùng snapshot/khóa đúng với engine và phạm vi cần bảo vệ | Tải đọc, thời gian phục hồi và giới hạn phạm vi xuất |
| Sao lưu vật lý trực tuyến của engine | Dữ liệu lớn, cần phục hồi nguyên cụm hoặc kết hợp nhật ký | Đủ tệp, metadata và chuỗi nhật ký mà công cụ yêu cầu | Phụ thuộc phiên bản, cấu hình và chuỗi phục hồi |
| Snapshot volume có điều phối | Nền tảng lưu trữ hỗ trợ và đã diễn tập phục hồi | Bao phủ toàn bộ tài nguyên liên quan; điều phối ứng dụng/cơ sở dữ liệu theo yêu cầu | Chụp nhanh nhưng không tự mang lại tính nhất quán nghiệp vụ |

**Cây quyết định ngắn:**

1. Nếu công cụ chính thức của sản phẩm hỗ trợ sao lưu online đúng nhu cầu, ưu tiên quy trình đó.
2. Nếu còn tệp ngoài cơ sở dữ liệu, xác định thêm cách đặt chúng vào cùng ranh giới phục hồi.
3. Nếu không có cơ chế nhất quán được hỗ trợ, chọn cửa sổ dừng có kiểm soát thay vì tự đoán cách chép tệp nóng.
4. Chỉ công nhận phương án sau khi phục hồi thử thành công trong môi trường tách biệt.

### 4.1. Một số khác biệt giữa các engine

**PostgreSQL.** `pg_dump` tạo bản xuất nhất quán của một cơ sở dữ liệu khi các giao dịch thông thường vẫn tiếp tục. Nó không tự tạo một snapshot chung cho nhiều lần dump độc lập. Không suy ra rằng mọi thao tác DDL đều không bị ảnh hưởng. [Tài liệu SQL Dump của PostgreSQL](https://www.postgresql.org/docs/current/backup-dump.html) giải thích ranh giới này.

`pg_dump` chỉ xử lý một cơ sở dữ liệu; các đối tượng toàn cụm như role và tablespace cần được tính riêng trong kế hoạch. Chọn đúng client theo phiên bản máy chủ và kiểm tra cảnh báo, thay vì coi có tệp đầu ra là đủ. Xem [tham chiếu chính thức của pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html).

Để phục hồi tới một thời điểm bằng phương án vật lý, cần bản sao lưu nền cùng chuỗi WAL cần thiết. Một khoảng trống trong chuỗi có thể làm mất khả năng phục hồi tới đích mong muốn. Đây không phải tính năng tự có của một tệp dump logic. Xem [PostgreSQL: Continuous Archiving and PITR](https://www.postgresql.org/docs/18/continuous-archiving.html).

**MySQL.** `mysqldump --single-transaction` phù hợp cho ảnh đọc nhất quán của bảng giao dịch như InnoDB. Nó không bảo đảm tương tự cho MyISAM hoặc MEMORY. Trong lúc dump cần tránh các DDL được tài liệu liệt kê, như thay đổi cấu trúc, đổi tên hoặc xóa bảng. Kiểm tra engine thực tế của tất cả bảng trước khi lựa chọn. Xem [tài liệu mysqldump của MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html).

**SQLite.** Online Backup API cho phép tạo bản sao nhất quán trong khi cơ sở dữ liệu vẫn được sử dụng. Việc đọc/ghi có thể phải phối hợp bằng khóa; “online” không có nghĩa là không có thời gian chờ. Bản sao hoàn tất là một snapshot, không phải bản đồng bộ liên tục. Xem [SQLite Online Backup API](https://www.sqlite.org/backup.html).

Nếu SQLite dùng WAL, các giao dịch đã commit có thể còn nằm trong tệp `-wal`. Không chỉ chép riêng tệp `.db`, không xóa `-wal` thủ công để làm bản sao “gọn hơn”. Việc chép tuần tự hai tệp đang thay đổi cũng không tự tạo snapshot nhất quán. Xem [SQLite: Write-Ahead Logging](https://www.sqlite.org/wal.html).

### 4.2. Snapshot và đóng băng hệ thống tệp

Đóng băng hệ thống tệp giúp điều phối các hoạt động ghi ở tầng hệ thống tệp. Nó không biết “một đơn hàng hoàn tất” gồm những thay đổi nào trong cơ sở dữ liệu, object storage và hàng đợi. Phải phối hợp thêm ở tầng ứng dụng nếu ranh giới nghiệp vụ yêu cầu như vậy.

Không thử đóng băng phân vùng gốc trên máy đang phục vụ chỉ để thực hành bài này. Một quy trình snapshot thực tế cần đường mở băng khi lỗi, giới hạn thời gian và phương án điều khiển độc lập. Chức năng của công cụ được mô tả trong [man page fsfreeze của dự án util-linux](https://github.com/util-linux/util-linux/blob/master/sys-utils/fsfreeze.8.adoc).

## 5. Đặt cơ sở dữ liệu và ứng dụng vào cùng một ranh giới

Giả sử một ứng dụng lưu bản ghi tài liệu trong cơ sở dữ liệu và lưu nội dung trong thư mục uploads:

```text
Cơ sở dữ liệu: document_id=42, object_key=documents/42.pdf
Tệp nội dung:  uploads/documents/42.pdf
```

Bản dump đúng ở thời điểm T không đủ nếu bản sao thư mục chỉ chứa tệp ở trước T và thiếu `42.pdf`. Ngược lại, các tệp dư chưa có bản ghi có thể không gây lỗi ngay, nhưng vẫn cần chính sách đối chiếu và dọn dẹp.

### 5.1. Quy trình có khoảng tạm ngừng ghi

Đây là quy trình thiết kế, không phải lệnh có thể áp dụng nguyên xi cho mọi dịch vụ:

1. **Liệt kê nguồn ghi:** máy chủ web, API, worker, scheduler, tác vụ quản trị, công cụ nhập dữ liệu và các nút khác.
2. **Ngăn nhận công việc ghi mới:** dùng cơ chế bảo trì hoặc read-only thực sự được ứng dụng hỗ trợ. Chỉ hiện một trang bảo trì ở reverse proxy có thể chưa chặn worker.
3. **Chờ công việc đang chạy hoàn tất:** đặt thời hạn; kiểm tra giao dịch đang mở, upload dở và tác vụ ngoài nền. Nếu không thoát hết, đánh dấu lần sao lưu chưa đạt thay vì bỏ qua.
4. **Xác lập ranh giới:** dùng cơ chế flush/checkpoint/backup của sản phẩm theo tài liệu. Không thay bằng một lệnh `sync` chung.
5. **Giữ trạng thái không ghi trong khi lấy các hiện vật cần thiết:** dump cơ sở dữ liệu và sao lưu tệp, hoặc tạo tập snapshot được hỗ trợ. Ghi chung mã lần sao lưu.
6. **Mở lại dịch vụ:** nếu đã có snapshot ổn định, có thể mở lại rồi truyền dữ liệu từ snapshot. Nếu đang chép trực tiếp từ dữ liệu gốc, phải giữ điều kiện nhất quán cho đến khi chép xong.
7. **Phục hồi thử và đối chiếu:** kiểm tra cả truy vấn cơ sở dữ liệu lẫn đường đọc tệp bằng ứng dụng.

Mọi nhánh lỗi phải dẫn tới kết quả rõ ràng: dịch vụ đã được mở lại an toàn hay cần can thiệp; bản sao lưu được chấp nhận hay bị loại. Không để công việc sao lưu lỗi nhưng chế độ bảo trì vẫn bật mà không có cảnh báo.

### 5.2. Khi không thể ngừng ghi

Cần thiết kế hỗ trợ từ ứng dụng, chẳng hạn nội dung bất biến có phiên bản và manifest tham chiếu đúng phiên bản mà snapshot cơ sở dữ liệu sử dụng. Phải kiểm soát cả việc xóa nội dung trong khi tạo backup.

Với nhiều cơ sở dữ liệu hoặc nhiều dịch vụ độc lập, timestamp gần nhau không phải bằng chứng có một snapshot phân tán. Cần giao thức điều phối hoặc quy tắc phục hồi/đối soát đã được thiết kế, kiểm thử.

Đối với cache và hàng đợi:

- Chỉ loại cache khỏi backup khi đã xác nhận có thể tái tạo từ nguồn dữ liệu được phục hồi.
- Không mặc định coi hàng đợi là cache. Có thể tồn tại công việc chưa xử lý, offset tiêu thụ hoặc dữ liệu duy nhất.
- Khi phục hồi thử, ngăn gửi email, gọi thanh toán hoặc phát công việc ra hệ thống thật. Việc đọc được dữ liệu chưa đủ an toàn để bật tất cả worker.

## 6. Thực hành an toàn: SQLite với tải ghi tổng hợp

### 6.1. Dữ kiện và điều kiện

Thực hiện trong Bash trên Ubuntu, với `sqlite3` CLI, `mktemp`, `seq`, `date` và `sha256sum` đã có sẵn. Dùng gói được duy trì và cập nhật theo chính sách máy lab. Mã không tự cài phần mềm.

Bài lab tạo mới:

- Hai tài khoản có 1.000 điểm mỗi tài khoản.
- Một bộ đếm `n` cho số lần chuyển đã commit.
- Một tiến trình ghi hữu hạn, thực hiện 200 giao dịch. Mỗi giao dịch chuyển 1 điểm từ tài khoản 1 sang tài khoản 2 và tăng `n` trong cùng transaction.
- Một bản sao được tạo bằng `.backup`, rồi phục hồi vào tệp khác bằng `.restore`.

Các bất biến phải đúng tại mọi ranh giới commit:

```text
0 <= n <= 200
balance(1) = 1000 - n
balance(2) = 1000 + n
balance(1) + balance(2) = 2000
```

Lab giữ chế độ journal mặc định của cơ sở dữ liệu mới, không ép bật WAL hoặc tắt các bảo đảm độ bền. Các dot-command `.backup`, `.restore` và `.timeout` là lệnh của CLI, không phải câu lệnh SQL dùng chung cho mọi engine. Xem [tài liệu sqlite3 CLI](https://www.sqlite.org/cli.html).

### 6.2. Chạy một lần trong thư mục tạm riêng

Chạy toàn bộ khối trong cùng terminal. Cặp ngoặc ngoài tạo subshell để các tùy chọn Bash không thay đổi terminal hiện tại. Không thay đường dẫn trong ví dụ bằng dữ liệu thật.

```bash
(
  set -euo pipefail
  umask 077

  command -v sqlite3 >/dev/null
  work=$(mktemp -d -t linux-consistent-backup.XXXXXX)
  src="$work/live.db"
  candidate="$work/candidate.db"
  backup="$work/backup.db"
  restored="$work/restored.db"

  printf 'Thu muc lab: %s\n' "$work"

  sqlite3 -bail "$src" <<'SQL'
CREATE TABLE accounts (
  id INTEGER PRIMARY KEY CHECK (id IN (1, 2)),
  balance INTEGER NOT NULL CHECK (balance >= 0)
);
CREATE TABLE progress (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  n INTEGER NOT NULL CHECK (n >= 0)
);
INSERT INTO accounts VALUES (1, 1000), (2, 1000);
INSERT INTO progress VALUES (1, 0);
SQL

  (
    for i in $(seq 1 200); do
      sqlite3 -bail -cmd '.timeout 5000' "$src" <<'SQL'
BEGIN IMMEDIATE;
UPDATE accounts SET balance = balance - 1 WHERE id = 1;
UPDATE accounts SET balance = balance + 1 WHERE id = 2;
UPDATE progress SET n = n + 1 WHERE id = 1;
COMMIT;
SQL
      sleep 0.05
    done
  ) >"$work/writer.log" 2>&1 &
  writer_pid=$!

  sleep 0.2
  if ! kill -0 "$writer_pid" 2>/dev/null; then
    wait "$writer_pid"
    printf 'Tai ghi da ket thuc truoc cua so sao luu; chay lai lab.\n' >&2
    exit 1
  fi

  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  sqlite3 -bail -cmd '.timeout 5000' "$src" ".backup '$candidate'"
  finished=$(date -u +%Y-%m-%dT%H:%M:%SZ)

  # Thu ma thoat cua tien trinh ghi; khong bo qua loi nen.
  wait "$writer_pid"
  test "$(sqlite3 -bail "$src" 'SELECT n FROM progress WHERE id=1;')" = 200

  # Dich phuc hoi moi, khong ghi de co so du lieu dang chay.
  test ! -e "$restored"
  sqlite3 -bail "$restored" ".restore '$candidate'"

  integrity=$(sqlite3 -readonly -bail "$restored" 'PRAGMA integrity_check;')
  test "$integrity" = ok

  business=$(sqlite3 -readonly -bail "$restored" <<'SQL'
SELECT CASE WHEN
  (SELECT COUNT(*) FROM accounts) = 2
  AND (SELECT COUNT(*) FROM progress) = 1
  AND (SELECT n FROM progress WHERE id=1) BETWEEN 0 AND 200
  AND (SELECT SUM(balance) FROM accounts) = 2000
  AND (SELECT balance FROM accounts WHERE id=1) =
      1000 - (SELECT n FROM progress WHERE id=1)
  AND (SELECT balance FROM accounts WHERE id=2) =
      1000 + (SELECT n FROM progress WHERE id=1)
THEN 'PASS' ELSE 'FAIL' END;
SQL
  )
  test "$business" = PASS

  # Chi dat ten ban sao duoc chap nhan sau khi phuc hoi va kiem tra.
  test ! -e "$backup"
  mv -- "$candidate" "$backup"

  {
    printf 'method=sqlite-cli-online-backup\n'
    printf 'started_utc=%s\nfinished_utc=%s\n' "$started" "$finished"
    printf 'restore_target=restored.db\nintegrity=ok\nbusiness=PASS\n'
    printf 'sqlite_version='
    sqlite3 --version
  } >"$work/manifest.txt"

  (
    cd "$work"
    sha256sum backup.db >backup.db.sha256
    sha256sum -c backup.db.sha256
  )

  printf '\nBan phuc hoi tai ranh gioi da chup:\n'
  sqlite3 -readonly -header -column "$restored" \
    'SELECT * FROM accounts; SELECT n AS snapshot_n FROM progress;'
  printf '\nNguon sau khi tai ghi ket thuc:\n'
  sqlite3 -readonly -header -column "$src" \
    'SELECT n AS final_n FROM progress;'
  printf '\nPASS: integrity=%s, business=%s\n' "$integrity" "$business"
  printf 'Hien vat lab duoc giu tai: %s\n' "$work"
)
```

Mã chỉ dùng `kill -0` để kiểm tra tiến trình còn tồn tại, không gửi tín hiệu dừng. Tiến trình ghi tự kết thúc sau vòng lặp hữu hạn. Nếu khối chính lỗi sớm, tiến trình này vẫn có thể chạy nốt trong một khoảng ngắn; nó chỉ chạm vào cơ sở dữ liệu giả trong thư mục lab.

### 6.3. Đọc kết quả

Một lần chạy đạt yêu cầu có:

- Kiểm tra checksum báo `backup.db: OK`.
- Dòng cuối báo `PASS: integrity=ok, business=PASS`.
- Cơ sở dữ liệu nguồn có `final_n = 200`.
- Cơ sở dữ liệu phục hồi có `snapshot_n` trong khoảng 0 đến 200 và hai số dư thỏa các công thức đã nêu.

Không cố định `snapshot_n` thành một con số trong đáp án. Nó phụ thuộc lịch chạy tiến trình và thời điểm lấy snapshot. Bản phục hồi có thể cũ hơn trạng thái nguồn ở cuối bài lab mà vẫn hoàn toàn đúng. Nếu máy lên lịch rất chậm và snapshot chỉ phản ánh trạng thái cuối, điều đó không chứng minh đã quan sát được giai đoạn chồng lấp ghi; có thể chạy lại lab để quan sát.

`PRAGMA integrity_check` kiểm tra cấu trúc cơ sở dữ liệu nhưng không kiểm tra mọi quy tắc nghiệp vụ. Nó cũng không thay thế `PRAGMA foreign_key_check` đối với cơ sở dữ liệu có khóa ngoại. Lab không tạo khóa ngoại; các công thức số dư là lớp kiểm tra bổ sung do chúng ta tự đặt ra. Xem [tham chiếu PRAGMA của SQLite](https://www.sqlite.org/pragma.html#pragma_integrity_check).

### 6.4. Giới hạn của minh họa

Đây là bản sao nhất quán của **một tệp cơ sở dữ liệu**, không phải bài chứng minh tính nhất quán giữa cơ sở dữ liệu và thư mục uploads.

Thư mục tạm nằm trên cùng máy không bảo vệ khỏi mất máy, mất ổ đĩa hoặc việc dọn `/tmp`. Trong vận hành thực tế phải chuyển bản sao đã được chấp nhận sang nơi lưu trữ phù hợp, bảo vệ quyền truy cập và quản lý thời hạn giữ bản sao. Không dùng hiện vật tạm của lab như backup thật.

Nếu lệnh sao lưu, `wait`, phục hồi hoặc một phép kiểm tra trả lỗi, script không công bố kết quả PASS. Giữ lại thư mục và `writer.log` để chẩn đoán; không dùng `candidate.db` như bản sao đã xác minh.

## 7. Thiết kế quy trình vận hành có thể kiểm chứng

### 7.1. Trước khi sao lưu

Ghi rõ:

- **Phạm vi:** cơ sở dữ liệu nào, thư mục nào, volume nào, cấu hình và phiên bản ứng dụng nào.
- **Mục tiêu phục hồi:** mất tối đa bao nhiêu dữ liệu, khôi phục trong bao lâu, cần một cơ sở dữ liệu hay toàn bộ ứng dụng.
- **Ranh giới:** snapshot của engine, dừng sạch hay cơ chế điều phối nào.
- **Phụ thuộc:** nhật ký, role/quyền, extension, định dạng dữ liệu, khóa giải mã và công cụ phục hồi cần thiết.
- **Tác động:** thời gian khóa dự kiến, dung lượng trống, tải I/O và cách xử lý giao dịch kéo dài.

Ví dụ mục tiêu mất dữ liệu tối đa 15 phút không tự được đáp ứng chỉ vì chạy full backup hằng đêm. Nếu dựa vào chuỗi nhật ký, phải kiểm tra chuỗi ấy đủ và truy xuất được. Thời gian phục hồi phải bao gồm tải bản sao, giải mã, phát lại nhật ký và kiểm tra ứng dụng.

### 7.2. Trong khi sao lưu

- Dùng mã lần sao lưu để gắn các hiện vật vào cùng một tập.
- Ghi thời gian bắt đầu/kết thúc bằng UTC; đừng gọi khoảng này là thời điểm snapshot chính xác nếu công cụ chưa cung cấp ranh giới ấy.
- Thu mã thoát và stderr của tất cả thành phần. Nếu dùng pipeline nén/truyền, kiểm tra lỗi ở cả các lệnh phía trước, không chỉ lệnh cuối.
- Theo dõi dung lượng, tải, thời gian khóa và tình trạng chế độ bảo trì.
- Ghi hiện vật đang tạo bằng tên tạm; chỉ chấp nhận sau khi đủ thành phần và đạt tiêu chí.
- Tránh hai tác vụ không được thiết kế để chạy đồng thời cùng xử lý một bộ hiện vật.

Một manifest hữu ích chứa phương pháp, phiên bản, phạm vi, mã snapshot hoặc vị trí nhật ký nếu có, danh sách hiện vật, checksum và kết quả phục hồi thử. Không đưa mật khẩu hoặc khóa bí mật vào manifest hay log.

### 7.3. Sau khi sao lưu

Phân biệt bốn bằng chứng:

| Bằng chứng | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Công cụ kết thúc thành công | Công cụ báo đã hoàn tất theo phạm vi được chọn | Phạm vi đó có đủ cho toàn ứng dụng hay không |
| Checksum đúng | Hiện vật khớp với checksum tham chiếu | Dữ liệu nghiệp vụ đúng |
| Cơ sở dữ liệu phục hồi và mở được | Định dạng/chuỗi phục hồi khả dụng trong môi trường thử | Toàn bộ luồng ứng dụng hoạt động |
| Kiểm thử ứng dụng và đối chiếu nghiệp vụ đạt | Các tiêu chí phục hồi đã đặt ra được đáp ứng | Mọi tình huống chưa được kiểm thử |

Bảo vệ bản sao theo mức nhạy cảm của dữ liệu gốc. Hạn chế quyền đọc, mã hóa khi cần, quản lý khóa tách biệt và kiểm tra người phục hồi có thể tiếp cận khóa theo quy trình được phép.

## 8. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Điều cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| Sao lưu bị chờ khóa | Giao dịch kéo dài, DDL hoặc chính sách khóa của engine | Xem phiên đang chặn và giới hạn chờ; không tự ý giết giao dịch nghiệp vụ |
| Dump thành công nhưng thiếu dữ liệu | Quyền đọc, bộ lọc bảng/schema, phạm vi cơ sở dữ liệu | Đối chiếu manifest với danh mục tài nguyên cần phục hồi |
| Snapshot khởi động được DB nhưng thiếu tệp | Ranh giới giữa DB và kho nội dung | Kiểm tra cơ chế tạm ngừng ghi hoặc tham chiếu phiên bản nội dung |
| SQLite báo bận hoặc lỗi I/O | Khóa, quyền thư mục, dung lượng và loại filesystem | Giữ log, coi lần sao lưu là lỗi; không xóa journal để ép chạy |
| Phục hồi vật lý yêu cầu thêm nhật ký | Chuỗi nhật ký, mốc bắt đầu và kết thúc của backup | Xác định phần thiếu; không công nhận mốc phục hồi chưa đạt |
| Dịch vụ mở lại nhưng worker tạo tác động ngoài ý muốn | Cấu hình môi trường phục hồi và kết nối ra ngoài | Cô lập môi trường thử, chỉ bật từng phần sau kiểm tra |
| Checksum đúng nhưng báo cáo sai | Các bất biến nghiệp vụ và thời điểm dữ liệu | Điều tra nguồn dữ liệu, snapshot và logic ứng dụng; không quy lỗi truyền tệp ngay |

Một lần sao lưu không đạt tiêu chí phải hiện rõ là chưa sử dụng được. Giữ bản sao đã xác minh trước đó theo chính sách giữ dữ liệu; không xóa nó chỉ vì một tác vụ mới vừa bắt đầu hoặc vừa tạo ra một tệp lớn.

## 9. Tự kiểm tra

### Câu hỏi

1. Vì sao chép thư mục dữ liệu của cơ sở dữ liệu đang chạy bằng `tar` chưa đủ để khẳng định có backup nhất quán?
2. Một bản dump cơ sở dữ liệu hợp lệ có bảo đảm thư mục uploads khớp với nó không?
3. Trong lab, nguồn đã có `n = 200`, bản phục hồi có `n = 12`, số dư là 988 và 1.012. Đây có phải lỗi sao lưu không?
4. Nếu checksum đúng nhưng tổng số dư là 2.001, nên công nhận bản sao hay điều tra tiếp?
5. Nếu không có cơ chế online được hỗ trợ và không thể chứng minh tính nhất quán của snapshot, nên chọn phương án nào?

### Hướng tự đối chiếu

1. Công cụ sao chép không đặt các tệp đang thay đổi vào cùng ranh giới giao dịch; có thể thiếu dữ liệu hoặc nhật ký cần phục hồi.
2. Không. Cần điều phối thêm hoặc cơ chế tham chiếu phiên bản nội dung.
3. Không. Các số dư khớp với `n = 12` và tổng vẫn là 2.000. Đây có thể là trạng thái hợp lệ sớm hơn trạng thái nguồn cuối cùng.
4. Điều tra tiếp. Checksum không xác nhận bất biến nghiệp vụ.
5. Lập cửa sổ dừng có kiểm soát và thực hiện quy trình được sản phẩm hỗ trợ, rồi diễn tập phục hồi.

## 10. Điểm cần nhớ

Tính nhất quán phải được thiết kế theo **ranh giới phục hồi của ứng dụng**. Ưu tiên công cụ hiểu cơ sở dữ liệu; với nhiều tài nguyên, phải có điều phối hoặc quy tắc đối soát rõ ràng. Chỉ coi bản sao sẵn sàng khi đã phục hồi thử, kiểm tra cấu trúc và kiểm tra các bất biến nghiệp vụ cần bảo vệ.

