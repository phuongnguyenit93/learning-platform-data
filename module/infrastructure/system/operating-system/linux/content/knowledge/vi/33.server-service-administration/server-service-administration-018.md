# Diễn tập lỗi nút và chuyển dịch vụ rồi xác minh điểm truy cập, tính liên tục dữ liệu và chỉ một chủ ghi hoạt động

## 1. Mục tiêu và giới hạn

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào việc vận hành và chẩn đoán một dịch vụ có trạng thái trên Ubuntu: gây lỗi có kiểm soát, chuyển vai trò, rồi chứng minh kết quả từ phía khách hàng.

Hoàn thành bài thực hành khi có đủ ba bằng chứng:

1. Ứng dụng vẫn dùng **cùng một điểm truy cập**, nhưng kết nối mới đến đúng nút tiếp quản.
2. Những thao tác ghi đã được xác nhận trước lỗi vẫn tồn tại với đúng nội dung.
3. Nút cũ bị ngăn ghi một cách có thể kiểm chứng; chỉ nút mới có quyền phục vụ ghi.

Dịch vụ chạy lại chưa đủ để kết luận failover thành công. Bài dùng PostgreSQL 16 làm dữ liệu mẫu và HAProxy làm điểm truy cập TCP cố định. Đây là **diễn tập chuyển vai trò thủ công**, không phải hướng dẫn xây dựng cụm HA tự động.

> Chỉ thực hiện trên máy ảo, dữ liệu giả và mạng lab mà bạn được phép quản trị. Lệnh cắt nguồn trong bài gây dừng máy đột ngột. Không áp dụng lên máy sản xuất, máy dùng chung hoặc phiên SSH quản trị duy nhất của bạn.

## 2. Ba khái niệm cần phân biệt

- **Switchover:** chuyển vai trò chủ động khi nút chính còn hoạt động và có thể phối hợp.
- **Failover:** đưa nút dự phòng lên phục vụ khi nút chính không thể tiếp tục.
- **Fencing:** dùng cơ chế độc lập để ngăn nút cũ tiếp tục ghi, chẳng hạn giữ máy ảo ở trạng thái tắt tại hypervisor.

Mất ping, mất SSH hay mất đường replication không chứng minh nút cũ đã ngừng ghi. Nếu cả hai bên đều tự nhận là primary, dữ liệu có thể phân nhánh. PostgreSQL không tự cung cấp toàn bộ cơ chế phát hiện lỗi và điều phối failover; cần thiết kế cơ chế ngăn primary cũ quay lại phục vụ. [PostgreSQL 16: Failover](https://www.postgresql.org/docs/16/warm-standby-failover.html).

Quy trình an toàn của bài:

~~~text
Đo trạng thái ban đầu
        |
Bắt đầu tải ghi có nhật ký xác nhận
        |
Cắt nguồn A và xác nhận fencing
        |
Kiểm tra B đủ điều kiện -> promote B
        |
Chuyển backend của điểm truy cập sang B
        |
Đối chiếu dữ liệu + vai trò + bằng chứng fencing
~~~

Không đảo thứ tự thành “đổi đường truy cập trước, kiểm tra vai trò sau”.

## 3. Mô hình lab và điều kiện đầu vào

### 3.1. Một tình huống duy nhất

| Thành phần | Địa chỉ lab | Vai trò trước lỗi |
|---|---|---|
| lab-a | 10.77.0.11:5432 | PostgreSQL primary |
| lab-b | 10.77.0.12:5432 | PostgreSQL hot standby của A |
| lab-gw | 10.77.0.10:5432 | HAProxy và chương trình khách |
| Hypervisor | Mạng quản trị riêng | KVM/libvirt, quản lý các VM lab |

Cả ba VM dùng Ubuntu 24.04 LTS. Hai nút cơ sở dữ liệu dùng PostgreSQL 16 cùng mức bản vá, mỗi máy một cluster `16/main`. HAProxy dùng cấu hình tương thích nhánh 2.8.

**Các điều kiện phải có trước khi bắt đầu:**

- A và B đã có physical streaming replication hoạt động; B có `application_name=lab_b` trong kết nối replication về A.
- Có bản sao lưu lab có thể phục hồi. Không coi replication là bản sao lưu chống xóa nhầm.
- Không có Patroni, Pacemaker, watchdog hay công cụ khác tự promote hoặc tự bật lại VM trong tình huống này.
- Không có bản clone đang chạy của A hoặc đường ghi ứng dụng đi vòng qua lab-gw.
- Chỉ có chương trình tải mẫu trong bài ghi vào cơ sở dữ liệu thực hành.
- Có quyền sudo trong VM và quyền quản trị đúng domain libvirt `lab-a`; đường quản trị hypervisor không phụ thuộc A.
- Mạng 10.77.0.0/24 là mạng lab riêng, không công khai cổng 5432. IP được cấu hình sẵn; không sửa Netplan giữa buổi diễn tập.

Bài không dựng replication từ đầu. Nếu chưa có cặp A/B, chuẩn bị và kiểm tra nó theo [hướng dẫn standby chính thức](https://www.postgresql.org/docs/16/warm-standby.html) rồi mới quay lại bước 4. Không dùng hai PostgreSQL độc lập và giả định chúng có cùng dữ liệu.

Gateway là điểm lỗi đơn trong mô hình này. Nếu các VM cùng một hypervisor, chúng cũng chung một miền lỗi vật lý. Bài chỉ diễn tập mất riêng nút A, không chứng minh khả năng chịu lỗi gateway, hypervisor hay toàn mạng.

### 3.2. Mục tiêu đo được

Mục tiêu học tập do bài đặt ra, không phải cam kết của sản phẩm:

| Hạng mục | Tiêu chí |
|---|---|
| Điểm truy cập | Client luôn dùng 10.77.0.10:5432 |
| Dữ liệu đã xác nhận | Không thiếu bản ghi ACK nào, nội dung không đổi |
| Thời gian phục hồi | Đặt mục tiêu thử nghiệm 120 giây từ lúc cắt nguồn đến ACK đầu tiên qua điểm truy cập sau chuyển |
| Chủ ghi | B ghi được; A được xác nhận tắt và không tự khởi động |
| Sau diễn tập | Ghi rõ hệ thống đang chỉ còn một bản dữ liệu hoạt động |

**RTO quan sát được** là khoảng thời gian từ lúc gây lỗi đến thao tác ghi thành công đầu tiên qua điểm truy cập. Nó bao gồm thời gian người vận hành quyết định và thao tác.

**RPO quan sát được** được đánh giá từ những ghi đã ACK nhưng bị thiếu sau chuyển. Không lấy số bản ghi sau khi đã thử lại để che việc mất dữ liệu ban đầu. Một lần thử đạt không chứng minh mọi loại lỗi đều có RPO bằng 0.

Đồng bộ đồng hồ trên VM và hypervisor; ghi mốc thời gian UTC. Nếu đồng hồ chưa đồng bộ, không dùng chênh lệch timestamp giữa hai máy làm số đo chính xác.

## 4. Chuẩn bị dữ liệu và đường truy cập

### 4.1. Xác nhận đúng cluster Linux

Trên **từng nút A và B**:

~~~bash
hostname
pg_lsclusters
sudo systemctl status postgresql@16-main --no-pager
sudo -u postgres psql -X -d postgres -c "SHOW server_version;"
sudo -u postgres psql -X -d postgres -c "SHOW config_file;"
sudo -u postgres psql -X -d postgres -c "SHOW hba_file;"
~~~

Đối chiếu phiên bản, cổng và cluster thực tế. Không dùng trạng thái của riêng unit tổng `postgresql.service` để suy ra cluster đang nhận kết nối. Đường dẫn cấu hình trong các bước dưới giả định gói PostgreSQL của Ubuntu và cluster `16/main`; nếu kết quả khác, dừng để điều chỉnh mô hình lab, không sửa một cluster khác. [Ubuntu Server: cấu hình PostgreSQL](https://ubuntu.com/server/docs/how-to/databases/install-postgresql/).

### 4.2. Tạo dữ liệu giả trên A

Chỉ chạy một lần trên **A**, trước khi bật chế độ chờ standby đồng bộ. Dùng một cơ sở dữ liệu lab mới, không ghi đè đối tượng sẵn có.

~~~bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres
~~~

Trong psql:

~~~sql
CREATE ROLE drill LOGIN;
\password drill
CREATE DATABASE failover_lab;
\connect failover_lab

CREATE TABLE public.drill_event (
    run_id  text NOT NULL,
    seq     integer NOT NULL CHECK (seq BETWEEN 1 AND 120),
    payload text NOT NULL,
    PRIMARY KEY (run_id, seq)
);

GRANT CONNECT ON DATABASE failover_lab TO drill;
GRANT USAGE ON SCHEMA public TO drill;
GRANT SELECT, INSERT ON public.drill_event TO drill;
\quit
~~~

Nhập mật khẩu riêng cho lab khi được hỏi. Không đưa mật khẩu vào câu lệnh, lịch sử shell hay bài báo cáo.

Mỗi yêu cầu có khóa `(run_id, seq)` và nội dung xác định `event-<seq>`. Khóa này phục vụ thử lại cùng một yêu cầu mà không tạo thêm hàng. Nó **không phải** cơ chế fencing và không ngăn hai primary độc lập phân nhánh.

Trên **cả A và B**, thêm quy tắc sau vào file `pg_hba.conf` đã xác nhận ở bước trên, tại vị trí phù hợp trước các quy tắc chặn tương ứng:

~~~text
host    failover_lab    drill    10.77.0.10/32    scram-sha-256
~~~

Giữ nguyên các quy tắc replication đã có. Chỉ cho phép lưu lượng lab-gw tới cổng 5432; không mở rộng thành mọi địa chỉ. Sau khi sửa trên từng nút:

~~~bash
sudo -u postgres psql -X -d postgres -c "SELECT pg_reload_conf();"
~~~

Role, database và bảng được nhân bản qua WAL; file cấu hình mạng/xác thực thì phải quản lý trên từng nút, không mặc định chúng được replication sao chép.

### 4.3. Điểm truy cập cố định trên lab-gw

HAProxy và `postgresql-client-16` phải có sẵn trên lab-gw. Trên VM gateway **chỉ dành cho lab**, sao lưu cấu hình trước khi sửa:

~~~bash
sudo cp -a /etc/haproxy/haproxy.cfg /etc/haproxy/haproxy.cfg.before-drill
sudoedit /etc/haproxy/haproxy.cfg
~~~

Dùng cấu hình tối thiểu sau trên gateway riêng này:

~~~haproxy
global
    log /dev/log local0
    user haproxy
    group haproxy
    daemon

defaults
    log global
    mode tcp
    option tcplog
    timeout connect 2s
    timeout client 15s
    timeout server 15s

frontend pg_write
    bind 10.77.0.10:5432
    default_backend pg_primary

backend pg_primary
    server current 10.77.0.11:5432 check inter 1s fall 2 rise 2
~~~

Kiểm tra cú pháp trước khi nạp:

~~~bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl reload haproxy
sudo systemctl status haproxy --no-pager
sudo ss -ltnp 'sport = :5432'
~~~

Chỉ reload nếu kiểm tra cấu hình thành công. Nếu dịch vụ chưa chạy, khởi động nó sau bước kiểm tra thay vì coi reload thất bại là đã áp dụng cấu hình.

Backend chỉ có **một** server. Không thêm B làm `backup` rồi để kiểm tra TCP tự đưa lưu lượng ghi sang standby. TCP check chỉ chứng minh có thể kết nối cổng, không chứng minh đó là primary được phép ghi. [HAProxy 2.8: cấu hình proxy và kiểm tra server](https://docs.haproxy.org/2.8/configuration.html), [HAProxy 2.8: kiểm tra cấu hình và reload](https://docs.haproxy.org/2.8/management.html).

### 4.4. Chuẩn bị xác thực client

Trên lab-gw, tạo file mật khẩu riêng bằng trình soạn thảo; điền mật khẩu đã tạo, không giữ nguyên chữ `MAT_KHAU_LAB`:

~~~text
10.77.0.10:5432:failover_lab:drill:MAT_KHAU_LAB
10.77.0.11:5432:failover_lab:drill:MAT_KHAU_LAB
10.77.0.12:5432:failover_lab:drill:MAT_KHAU_LAB
~~~

Lưu ở `$HOME/.pgpass-drill`, sau đó:

~~~bash
chmod 600 "$HOME/.pgpass-drill"
export PGPASSFILE="$HOME/.pgpass-drill"
export PGHOST=10.77.0.10 PGPORT=5432
export PGDATABASE=failover_lab PGUSER=drill
export PGCONNECT_TIMEOUT=2
export PGSSLMODE=disable
export PGOPTIONS="-c synchronous_commit=remote_apply -c statement_timeout=5000"
~~~

`sslmode=disable` chỉ dùng trong mạng lab cô lập này. Hệ thống thực phải có TLS và xác minh chứng thư thích hợp. Không đưa file mật khẩu vào gói bằng chứng. Định dạng và quyền file được quy định trong [PostgreSQL: Password File](https://www.postgresql.org/docs/16/libpq-pgpass.html).

## 5. Cổng kiểm tra trước khi gây lỗi

### 5.1. Kiểm tra vai trò và đồng bộ

Trên **A**, dùng tài khoản quản trị:

~~~bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres
~~~

~~~sql
SELECT pg_is_in_recovery();
SHOW fsync;
SHOW full_page_writes;

ALTER SYSTEM SET synchronous_standby_names = 'FIRST 1 (lab_b)';
SELECT pg_reload_conf();

SELECT application_name, client_addr, state, sync_state,
       sent_lsn, flush_lsn, replay_lsn
FROM pg_stat_replication;
~~~

Chạy lại câu SELECT cuối trong phiên truy vấn mới nếu cần. Điều kiện đi tiếp:

- A trả `pg_is_in_recovery() = false`.
- `fsync` và `full_page_writes` đều `on`.
- Có kết nối từ đúng B, tên `lab_b`, `state=streaming`, `sync_state=sync`.

Nếu `sync_state=async` hoặc không có hàng nào, **không bắt đầu tải và không gây lỗi**. Kiểm tra tên ứng dụng replication và cấu hình; không bỏ yêu cầu đồng bộ để làm bài “chạy được”. [PostgreSQL: synchronous_standby_names](https://www.postgresql.org/docs/16/runtime-config-replication.html), [PostgreSQL: pg_stat_replication](https://www.postgresql.org/docs/16/monitoring-stats.html#MONITORING-PG-STAT-REPLICATION-VIEW).

Client của bài yêu cầu `synchronous_commit=remote_apply`: khi A xác nhận commit, standby đồng bộ đã áp dụng bản ghi commit. Cấu hình này chỉ có ý nghĩa chờ từ xa khi danh sách standby đồng bộ có hiệu lực. Nếu B mất kết nối, ghi trên A có thể phải chờ; đây là đánh đổi giữa tính sẵn sàng và bảo toàn dữ liệu. [PostgreSQL: synchronous_commit](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT).

### 5.2. Kiểm tra từ phía client

Trên **lab-gw**, với biến môi trường ở bước 4:

~~~bash
psql -X -w -v ON_ERROR_STOP=1 -c   "SELECT inet_server_addr(), pg_is_in_recovery(), current_setting('synchronous_commit');"

psql -X -w -h 10.77.0.12 -v ON_ERROR_STOP=1 -c   "SELECT inet_server_addr(), pg_is_in_recovery();"
~~~

Kết quả cần thấy:

| Đường kết nối | Địa chỉ backend | Recovery |
|---|---|---|
| Qua gateway 10.77.0.10 | 10.77.0.11 | false |
| Trực tiếp B | 10.77.0.12 | true |

Xác minh B từ chối ghi bằng một giao dịch chỉ dùng để thăm dò:

~~~bash
psql -X -w -h 10.77.0.12 -v ON_ERROR_STOP=1   -v VERBOSITY=verbose -c   "BEGIN; INSERT INTO public.drill_event VALUES ('role-probe',1,'probe'); ROLLBACK;"
~~~

Lệnh này **phải thất bại vì read-only**, thường có SQLSTATE `25006`. Lỗi mật khẩu, lỗi quyền hay không có bảng không phải bằng chứng standby. Nếu INSERT chạy được, giao dịch sẽ rollback nhưng bài vẫn phải dừng vì vai trò sai.

Ghi lại cấu hình, vai trò và kết quả kiểm tra trước lỗi. Không bắt đầu khi chưa đạt toàn bộ cổng kiểm tra.

## 6. Chạy tải có nhật ký ACK

Trên **lab-gw**, giữ nguyên terminal này để dùng lại các biến sau diễn tập:

~~~bash
umask 077
export RUN="drill_$(date -u +%Y%m%dT%H%M%SZ)_$$"
export OUT="$HOME/failover-evidence/$RUN"
mkdir -p "$OUT"
printf '%s\n' "$RUN" > "$OUT/run-id.txt"
printf 'RUN=%s\nOUT=%s\n' "$RUN" "$OUT"

for n in $(seq 1 120); do
    if timeout 8s psql -X -w -q -v ON_ERROR_STOP=1 -c       "INSERT INTO public.drill_event(run_id,seq,payload)
       VALUES ('$RUN',$n,'event-$n')
       ON CONFLICT (run_id,seq) DO NOTHING;"       >> "$OUT/sql.out" 2>> "$OUT/sql.err"
    then
        printf '%s %s ACK 0\n' "$(date -u +%FT%T.%3NZ)" "$n"           >> "$OUT/attempts.log"
    else
        rc=$?
        printf '%s %s UNKNOWN %s\n' "$(date -u +%FT%T.%3NZ)" "$n" "$rc"           >> "$OUT/attempts.log"
    fi
    sleep 1
done
~~~

Trong terminal thứ hai trên lab-gw, dùng đúng đường dẫn OUT đã in để xem tiến trình:

~~~bash
tail -f /duong/dan/OUT/attempts.log
~~~

Đường dẫn trên là chỗ cần thay, không phải đường dẫn có sẵn. Đợi có ít nhất 10 ACK trước khi sang bước 7. Giữ chương trình chạy trong lúc chuyển vai trò.

**Cách đọc nhật ký:**

- ACK: psql hoàn tất thành công; đây là tập yêu cầu phải còn sau failover.
- UNKNOWN: client chưa có kết quả chắc chắn. Timeout hoặc mất kết nối có thể xảy ra sau khi server đã commit nhưng trước khi client nhận phản hồi.
- Không đổi UNKNOWN thành “chưa ghi” chỉ dựa trên mã lỗi mạng.

Mỗi lần gọi psql tạo kết nối mới nên bài đo khả năng tái kết nối, không giả định một phiên TCP cũ sống sót. `ON_ERROR_STOP` giúp lỗi SQL được phản ánh qua mã thoát; `timeout` giới hạn thời gian một lần thử. [PostgreSQL: psql và trạng thái thoát](https://www.postgresql.org/docs/16/app-psql.html).

## 7. Gây lỗi A và xác nhận fencing

Thực hiện trên **hypervisor**, không chạy trong A hoặc B.

Trước hết kiểm tra đúng máy và lưu UUID:

~~~bash
sudo virsh -c qemu:///system dominfo lab-a
sudo virsh -c qemu:///system domuuid lab-a
~~~

Đối chiếu UUID với VM lab đã được cấp phép. Nếu tên hoặc UUID không khớp, dừng.

Sau khi có ít nhất 10 ACK, ghi thời điểm và cắt nguồn riêng A:

~~~bash
date -u +%FT%T.%3NZ
sudo virsh -c qemu:///system autostart lab-a --disable
sudo virsh -c qemu:///system destroy lab-a
sudo virsh -c qemu:///system domstate lab-a
sudo virsh -c qemu:///system dominfo lab-a
~~~

Lưu đầu ra ở máy quản trị và đưa bản không chứa bí mật vào hồ sơ diễn tập. Cần thấy domain ở trạng thái `shut off` và autostart bị tắt. Phải chắc chắn không có hệ thống ngoài libvirt tự bật domain này. Trong suốt phần chuyển vai trò, một người chịu trách nhiệm giữ A tắt.

`destroy` ở đây là dừng cưỡng bức VM, không phải xóa định nghĩa hay đĩa, nhưng có thể làm mất dữ liệu chưa bền vững. Tắt autostart không ngăn được quản trị viên hoặc bộ điều phối khác bật máy; vì vậy nó không thay thế kiểm soát quyền và theo dõi trạng thái. [libvirt: virsh, destroy và autostart](https://www.libvirt.org/manpages/virsh.html).

Ghi riêng hai mốc nếu cần độ chính xác cao: lúc gửi yêu cầu cắt nguồn và lúc xác nhận VM đã tắt. Mốc đầu được dùng làm `t_fault` trong báo cáo bài này.

**Nếu không xác nhận được A đã bị fence, dừng ở đây. Không promote B.** Kết nối từ client tới A thất bại chỉ là bằng chứng phụ, không thay bằng chứng tại hypervisor.

## 8. Promote B rồi chuyển điểm truy cập

### 8.1. Thao tác tại B

Trên **B**, kiểm tra lại trạng thái và vị trí WAL trước chuyển:

~~~bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "SELECT pg_is_in_recovery(),
          pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn();"
~~~

B phải vẫn đang recovery. LSN là bằng chứng chẩn đoán bổ sung, không tự chứng minh mọi thao tác ứng dụng đã được bảo toàn.

Chỉ sau khi fencing PASS:

~~~bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "SELECT pg_promote(true, 60);"

sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "SELECT pg_is_in_recovery(); SHOW transaction_read_only;"
~~~

Cần thấy promote trả `true`, recovery là `false`, read-only là `off`. Nếu timeout hoặc kết quả không rõ, kiểm tra lại vai trò và log trước khi quyết định tiếp; không dựa vào việc lệnh đã được gửi. [PostgreSQL: các hàm recovery và promote](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-RECOVERY-CONTROL).

B hiện không có standby. Trước khi định tuyến client, chủ động đưa nó vào chế độ hoạt động một nút:

~~~bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "ALTER SYSTEM SET synchronous_standby_names = '';"
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "SELECT pg_reload_conf();"
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres -c   "SHOW synchronous_standby_names; SHOW fsync;"
~~~

Xác nhận danh sách rỗng và `fsync=on`. Đây là lựa chọn **được giới hạn cho lab**, cho phép B nhận ghi khi chỉ còn một nút. Dù client vẫn yêu cầu `remote_apply`, lúc này không còn bản sao đồng bộ để chờ. Các ghi mới chỉ được bảo vệ cục bộ trên B, không còn khả năng chịu thêm lỗi nút như trước. Không báo cáo hệ thống đã phục hồi đầy đủ độ dự phòng.

### 8.2. Thay backend tại lab-gw

Trong `/etc/haproxy/haproxy.cfg`, chỉ đổi dòng server thành:

~~~haproxy
backend pg_primary
    server current 10.77.0.12:5432 check inter 1s fall 2 rise 2
~~~

Sau đó:

~~~bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl reload haproxy
sudo systemctl status haproxy --no-pager
sudo journalctl -u haproxy --since "-5 minutes" --no-pager
~~~

Không reload khi cấu hình không hợp lệ. Không sửa PGHOST của chương trình tải thành địa chỉ B để làm kết quả trông thành công: điều cần kiểm chứng là điểm truy cập cố định đã chuyển đúng.

Reload không di chuyển một giao dịch đang mở sang máy khác. Ứng dụng thật phải có chính sách tái kết nối và xử lý yêu cầu chưa rõ kết quả; bài đang minh họa điều đó bằng các kết nối psql mới.

## 9. Xác minh ba lớp, theo đúng thứ tự

Đợi vòng tải kết thúc. Trong terminal lab-gw ban đầu, vẫn giữ `RUN`, `OUT` và các biến PostgreSQL.

### 9.1. Điểm truy cập có đến đúng chủ ghi?

~~~bash
psql -X -w -v ON_ERROR_STOP=1 -c   "SELECT inet_server_addr(), pg_is_in_recovery(),
          current_setting('transaction_read_only');"
~~~

Qua **10.77.0.10:5432**, kết quả phải là backend **10.77.0.12**, recovery `false`, read-only `off`. Chạy vài lần với kết nối mới để phát hiện cấu hình chưa được áp dụng ổn định.

Một truy vấn đọc thành công chưa đủ: phải có ACK ghi sau thời điểm chuyển trong `attempts.log`. Nếu vòng tải đã kết thúc trước khi chuyển xong, dùng một khóa của chính RUN để thử ghi lại idempotent ở bước 9.3, ghi thời gian ACK riêng và nêu rằng cửa sổ tải tự động chưa bao phủ hết gián đoạn.

### 9.2. Những ghi đã ACK có bị mất hoặc sai nội dung?

Lấy tập đã xác nhận và tập đang có:

~~~bash
awk '$3 == "ACK" {print $2}' "$OUT/attempts.log"   | LC_ALL=C sort -u > "$OUT/ack.sorted"

psql -X -w -A -t -v ON_ERROR_STOP=1 -c   "SELECT seq FROM public.drill_event
   WHERE run_id='$RUN' ORDER BY seq;" > "$OUT/db.ids"
~~~

Nếu psql trả lỗi, dừng, không đối chiếu một file xuất thiếu. Khi truy vấn thành công:

~~~bash
LC_ALL=C sort -u "$OUT/db.ids" > "$OUT/db.sorted"
LC_ALL=C comm -23 "$OUT/ack.sorted" "$OUT/db.sorted" > "$OUT/lost-ack.ids"
cat "$OUT/lost-ack.ids"
test ! -s "$OUT/lost-ack.ids"
~~~

Hai file đầu vào của `comm` phải cùng kiểu sắp xếp; ở đây cố ý dùng thứ tự ký tự theo locale C, không trộn với `sort -n`.

File `lost-ack.ids` phải rỗng. Kiểm tra nội dung hiện có:

~~~bash
psql -X -w -v ON_ERROR_STOP=1 -c   "SELECT count(*) AS wrong_payload
   FROM public.drill_event
   WHERE run_id='$RUN' AND payload <> 'event-' || seq::text;"
~~~

`wrong_payload` phải bằng 0. Đối với dữ liệu mẫu này, quy tắc nội dung xác định cho phép kiểm chứng trực tiếp thay vì chỉ so tổng số hàng. Nếu có ACK bị mất, lưu bằng chứng **trước mọi thử lại**, đánh dấu tiêu chí dữ liệu FAIL và điều tra.

### 9.3. Hòa giải UNKNOWN bằng thử lại có khóa ổn định

Chỉ thực hiện sau khi đã lưu kết quả bước 9.2. Thử lại cùng 120 khóa và cùng payload qua điểm truy cập, không tạo RUN mới:

~~~bash
for n in $(seq 1 120); do
    timeout 8s psql -X -w -q -v ON_ERROR_STOP=1 -c       "INSERT INTO public.drill_event(run_id,seq,payload)
       VALUES ('$RUN',$n,'event-$n')
       ON CONFLICT (run_id,seq) DO NOTHING;" || break
done
~~~

Nếu có lệnh thất bại, chưa kết luận hoàn tất; sửa nguyên nhân rồi thử lại cùng khóa. Với mẫu chỉ ghi thêm và payload bất biến này, yêu cầu đã có sẽ không tạo thêm hàng. Trong ứng dụng thật, còn phải kiểm tra việc tái sử dụng cùng khóa với nội dung khác; `DO NOTHING` không tự chứng minh nội dung giống nhau. [PostgreSQL: INSERT và ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html).

Tạo bộ kết quả kỳ vọng và so khớp toàn bộ dữ liệu:

~~~bash
for n in $(seq 1 120); do
    printf '%s|event-%s\n' "$n" "$n"
done > "$OUT/expected.rows"

psql -X -w -A -t -v ON_ERROR_STOP=1 -c   "SELECT seq,payload FROM public.drill_event
   WHERE run_id='$RUN' ORDER BY seq;" > "$OUT/actual.rows"
~~~

Chỉ khi psql xuất thành công, chạy:

~~~bash
diff -u "$OUT/expected.rows" "$OUT/actual.rows"
~~~

Không có khác biệt nghĩa là RUN đã có đúng 120 yêu cầu với đúng nội dung, sau hòa giải. Kết quả này chứng minh tính hoàn chỉnh **sau thử lại**, không thay cho phép kiểm tra bảo toàn ACK trước thử lại.

### 9.4. Có đúng một chủ ghi?

Kiểm tra đồng thời các bằng chứng sau:

| Đối tượng | Bằng chứng cần giữ |
|---|---|
| A | Hypervisor báo shut off, autostart tắt, không có bộ điều phối khác bật lại |
| B | Recovery false, read-only off, ghi thử qua gateway có ACK |
| Gateway | Cấu hình đã nạp chỉ trỏ B; truy vấn từ client trả địa chỉ B |
| Ứng dụng | Không có đường ghi riêng tới một bản A khác |

Có thể kiểm tra thêm rằng kết nối trực tiếp tới 10.77.0.11 thất bại, nhưng **không coi thất bại mạng là fencing**. Bảng có khóa chính cũng không chứng minh toàn cụm chỉ có một primary; hai cơ sở dữ liệu tách biệt đều có thể chấp nhận cùng khóa.

Trong bài, bằng chứng “một chủ ghi” đến từ **B đang ghi + A được giữ tắt bằng quyền quản trị độc lập**, không phải từ việc client chỉ nhìn thấy B.

## 10. Đọc kết quả và xử lý tình huống không đạt

| Hiện tượng | Ý nghĩa cần kiểm tra | Hành động an toàn |
|---|---|---|
| A mất SSH nhưng hypervisor không xác nhận tắt | Chưa biết A còn ghi hay không | Dừng promote, xử lý fencing |
| B streaming nhưng sync_state không phải sync trước lỗi | Không đạt điều kiện đồng bộ của bài | Sửa cấu hình trước khi gây lỗi |
| B đã promote nhưng ghi bị chờ | Có thể vẫn chờ standby không tồn tại | Kiểm tra cấu hình thực tế và log, không chỉnh mù |
| Gateway nhận TCP nhưng SQL báo read-only | Đang vào standby hoặc sai backend | Kiểm tra địa chỉ backend và vai trò |
| Đọc được nhưng không có ACK ghi mới | Chưa phục hồi đường ghi | Kiểm tra quyền, vai trò, cấu hình chờ commit |
| Có UNKNOWN nhưng không mất ACK | Kết quả client chưa rõ, không nhất thiết mất dữ liệu | Đối chiếu rồi thử lại cùng khóa |
| Có ACK thiếu sau chuyển | Không đạt tiêu chí bảo toàn dữ liệu | Giữ nguyên bằng chứng, dừng kết luận PASS |
| A tự bật lại | Hàng rào một chủ ghi không còn đáng tin | Cô lập lại A ngay, tạm dừng ghi nếu không chắc an toàn |

Không dùng “đổi lại backend sang A” làm rollback sau khi B đã nhận ghi. Kể từ lúc B trở thành primary và phát sinh dữ liệu mới, hai dòng lịch sử có thể khác nhau. Việc quay lại cần đồng bộ và chuyển vai trò theo một kế hoạch riêng.

Nếu lỗi xảy ra **trước promote**, có thể hủy diễn tập và khôi phục A sau khi xác nhận B vẫn là standby. Nếu đã promote nhưng chưa rõ B có ghi hay không, coi như đã qua ranh giới cần điều tra, không tự bật A làm primary.

## 11. Kết thúc diễn tập và đưa nút cũ trở lại an toàn

Kết thúc lượt thử ở trạng thái: **B primary, A vẫn bị fence, gateway trỏ B**. Không bắt buộc failback về A để đạt mục tiêu bài này.

Trình tự phục hồi dự phòng:

1. Giữ A tắt; bảo toàn đĩa cũ nếu cần điều tra. Không phục hồi snapshot A vào mạng dịch vụ khi B đang phục vụ.
2. Chuẩn bị A trong môi trường cách ly với đường ghi ứng dụng, bảo đảm PostgreSQL không tự khởi động bằng dữ liệu primary cũ.
3. Tạo lại A thành standby từ B bằng quy trình base backup được duyệt. `pg_basebackup -R` hỗ trợ tạo `standby.signal` và cấu hình kết nối recovery; thư mục đích phải đúng và rỗng. Bài không đưa lệnh xóa thư mục dữ liệu để tránh nhầm đích. [PostgreSQL: pg_basebackup](https://www.postgresql.org/docs/16/app-pgbasebackup.html).
4. Kiểm tra A có recovery `true`, từ chối ghi, theo đúng B; kiểm tra replication trên B đang streaming.
5. Nếu cần trở lại chính sách đồng bộ, cấu hình B chờ đúng application_name của A mới, xác minh `sync_state=sync` rồi kiểm thử commit. Không bật chế độ chờ khi standby chưa sẵn sàng.
6. Chỉ gỡ các hạn chế cách ly thích hợp sau khi vai trò standby được chứng minh. Không cho phép tự promote A.
7. Nếu muốn chuyển primary về A, lập một buổi switchover riêng có kiểm soát.

Đừng xóa file bằng chứng hoặc file mật khẩu trước khi đã xuất kết quả cần giữ. Khi không còn sử dụng lab, thu hồi role/mật khẩu và dọn môi trường theo quy trình lab, không dọn nhầm dữ liệu đang dùng.

## 12. Mẫu biên bản thực hành

~~~text
RUN:
Phiên bản Ubuntu / PostgreSQL / HAProxy:
UUID VM A:
Vai trò ban đầu: A=primary, B=standby
Replication trước lỗi: application_name=lab_b, streaming, sync
Endpoint không đổi: 10.77.0.10:5432

t_fault (UTC, gửi yêu cầu cắt nguồn):
t_fence_confirmed:
t_promote_confirmed:
t_endpoint_reloaded:
t_first_write_ack_after_failover:

RTO quan sát:
Số ACK:
Số UNKNOWN:
ACK bị thiếu trước thử lại:
Payload sai:
Đối chiếu đủ 120 hàng sau thử lại:

Bằng chứng một chủ ghi:
- A shut off, autostart disabled:
- Không có cơ chế ngoài tự bật A:
- B recovery=false, ghi thành công:
- Gateway chỉ trỏ B:

Kết luận từng tiêu chí: endpoint / dữ liệu / một chủ ghi / RTO
Trạng thái còn lại: B hoạt động đơn lẻ, chưa phục hồi dự phòng
Người phụ trách phục hồi A thành standby:
~~~

Giữ nguyên FAIL nếu vượt mục tiêu RTO dù các tiêu chí khác đạt. Ngược lại, phục hồi rất nhanh nhưng mất ACK hoặc chưa fence được A vẫn là failover không an toàn.

**Điểm chốt:** kiểm chứng từ phía client, đối chiếu dữ liệu đã được xác nhận và chứng minh nút cũ không còn khả năng ghi là ba việc riêng. Chỉ khi cả ba có bằng chứng phù hợp mới kết luận diễn tập đạt.
