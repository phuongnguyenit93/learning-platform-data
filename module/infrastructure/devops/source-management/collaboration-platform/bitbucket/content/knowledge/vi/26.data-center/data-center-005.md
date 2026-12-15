# Cài đặt, cấu hình cơ sở dữ liệu và thư mục dữ liệu cho Bitbucket Data Center

> **Chương:** Data Center  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã, phát hành theo nhóm.  
> **Phạm vi:** Cài đặt Bitbucket Data Center trên Linux, cấu hình cơ sở dữ liệu ngoài (minh họa PostgreSQL), phân biệt installation directory, local home và shared home, chuẩn bị file system cho standalone/cluster, cấu hình `bitbucket.properties`, kiểm tra kết nối và backup nhất quán. Nội dung đối chiếu tài liệu **Bitbucket Data Center 11.0** tại **15/12/2026**. Các hostname, tài khoản, mật khẩu, đường dẫn và lệnh mẫu là giả định; thay bằng giá trị đã được tổ chức phê duyệt. Không chạy lệnh tạo/xóa database hoặc thay đổi storage trên production khi chưa có change plan, backup và cửa sổ bảo trì.

Một doanh nghiệp triển khai Bitbucket Data Center để lưu mã nguồn và quản lý pull requests cho các nhóm phát triển. Ban đầu hệ thống chạy trên một máy thử nghiệm với cơ sở dữ liệu tích hợp và thư mục dữ liệu nằm trên ổ đĩa cục bộ. Khi số repository, người dùng và Git operations tăng, nhóm muốn chuyển sang PostgreSQL riêng và mở rộng thành nhiều application nodes.

Nếu chỉ cài thêm node mà chưa hiểu **cơ sở dữ liệu lưu gì**, **thư mục nào chứa Git repositories**, **thư mục nào được chia sẻ**, và **backup phải chụp những thành phần nào cùng thời điểm**, hệ thống có thể khởi động không ổn định hoặc khôi phục không đầy đủ.

Bitbucket Data Center có ba thành phần dữ liệu quan trọng:

1. **Database:** lưu dữ liệu quản trị và cộng tác như users, groups, permissions, pull requests, comments và các metadata liên quan.
2. **Bitbucket home directory:** lưu repository data, cấu hình, plugins, logs, cache và các file cần thiết khác.
3. **Search service:** lưu chỉ mục tìm kiếm có thể xây dựng lại từ dữ liệu nguồn trong home và database.

Trong cluster, database được dùng chung bởi các application nodes; shared home cũng được mount tới mọi node theo cùng đường dẫn. Mỗi node vẫn có **local home** riêng. Ba khái niệm này cần được thiết kế và backup nhất quán.

**Nguyên tắc:** dùng database ngoài được hỗ trợ cho production, đặt `BITBUCKET_HOME` tách biệt khỏi installation directory, và trong cluster chỉ chia sẻ đúng thư mục `shared`. Không dùng database tích hợp hoặc một thư mục local duy nhất để giả lập kiến trúc HA.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Bitbucket Data Center với Bitbucket Cloud và giải thích khi nào cần cài đặt tự quản.
2. Phân biệt **installation directory**, **local home directory** và **shared home directory**.
3. Mô tả database và filesystem lưu các nhóm dữ liệu nào.
4. Xác định các nền tảng được Bitbucket Data Center 11.0 hỗ trợ và kiểm tra compatibility trước cài đặt.
5. Cài Bitbucket trên Linux bằng installer, tạo service account và chỉ định đường dẫn cài đặt/home.
6. Giải thích vì sao H2 tích hợp chỉ phù hợp evaluation và production cần external database được hỗ trợ.
7. Chuẩn bị PostgreSQL role/database riêng, UTF-8, network access, `pg_hba.conf` và thời gian sống của idle connections.
8. Kết nối Bitbucket với PostgreSQL qua Setup Wizard hoặc `bitbucket.properties`.
9. Cấu hình `jdbc.driver`, `jdbc.url`, `jdbc.user`, `jdbc.password` đúng vị trí và bảo vệ credentials.
10. Ước lượng connection capacity theo số application nodes và pool size.
11. Phân biệt dữ liệu nằm trong local home và shared home của cluster.
12. Chuẩn bị shared file system với NFS và quyền truy cập nhất quán trên các nodes.
13. Giải thích điều kiện dùng NFSv3/NFSv4 và những lựa chọn file system khi đã chuyển toàn bộ repositories sang Bitbucket Mesh.
14. Cấu hình database/file storage cho standalone và cluster theo đúng thứ tự.
15. Kiểm tra startup, database connectivity, repository storage, node membership và logs.
16. Di chuyển từ database tích hợp sang external DB bằng Database Migration Wizard với backup và downtime phù hợp.
17. Hiểu vì sao Database Migration Wizard phải chạy trước khi khởi động nhiều cluster nodes.
18. Backup đồng bộ database, home/shared data, Mesh node homes và encryption keys.
19. Chẩn đoán lỗi JDBC, connection pool, permissions, NFS mount, shared home và thiếu dung lượng.
20. Hoàn thành bài lab sandbox để xác minh một cài đặt Bitbucket kết nối database và sử dụng home directory đúng.

**Điều kiện:** Biết Linux cơ bản, TCP/IP, SQL và cách quản lý service. Cần quyền quản trị hệ điều hành, database và Bitbucket. Bài lab dùng môi trường thử nghiệm; không dùng mật khẩu ví dụ hoặc thay đổi cấu hình production trực tiếp.

## 2. Kiến trúc dữ liệu tổng quan

```text
Developer / Browser / Git clients
               │
               ▼
       Load balancer / proxy
               │
       ┌───────┴────────┐
       ▼                ▼
  Bitbucket node 1  Bitbucket node 2
  local home        local home
       │                │
       └───────┬────────┘
               │
      ┌────────┴─────────────┐
      ▼                      ▼
 Shared home             External database
 Git/config/shared       PRs, users, groups,
 plugins and data        permissions, metadata
      │
      └──────────────────────────┐
                                 ▼
                           Remote OpenSearch
                           Search indexes
```

### 2.1. Ba loại dữ liệu chính

| Thành phần | Chứa gì? | Chia sẻ trong cluster? |
| --- | --- | --- |
| **External database** | Users, groups, permissions, PRs, comments, metadata | Tất cả nodes dùng chung database service |
| **Shared home** | Git repositories (theo storage mode), shared configuration, shared plugins và dữ liệu chung | Có, cùng mount path trên tất cả nodes |
| **Local home** | Cache, logs, temporary files và dữ liệu riêng của node | Không, mỗi node có home riêng |
| **OpenSearch** | Search indexes | Dịch vụ search từ xa; index có thể được dựng lại |

Database và home directory **không thay thế nhau**. Một bản backup chỉ có database không có Git repositories; một bản sao thư mục Git không có users, groups, permissions hoặc pull requests.

### 2.2. Cấu trúc triển khai standalone và cluster

<text/>

**Standalone (một application node):**

```text
Node A
├── Bitbucket installation
├── BITBUCKET_HOME
│   ├── local files
│   └── shared/
│       ├── repositories and data
│       ├── config/
│       └── bitbucket.properties
├── External database
└── Search service (theo kiểu cài đặt)
```

**Cluster (nhiều application nodes):**

```text
Load balancer
    │
    ├── Node A
    │    ├── installation
    │    └── local BITBUCKET_HOME
    │         └── shared/ ─────────────┐
    │                                  │
    └── Node B                         │
         ├── installation              │
         └── local BITBUCKET_HOME      │
              └── shared/ ────────────┤
                                      ▼
                              Shared file system
                              (same mount path)
                                      │
                 ┌────────────────────┴─────────────────┐
                 ▼                                      ▼
          External database                         OpenSearch
          (shared service)                          (remote service)
```

Trong cluster, **chỉ thư mục `${BITBUCKET_HOME}/shared` được chia sẻ**. Những thư mục còn lại của `BITBUCKET_HOME` phải là local của từng node. Không mount nguyên home của node A lên node B.

## 3. Kiểm tra phiên bản và nền tảng trước cài đặt

Tài liệu được đối chiếu là **Bitbucket Data Center 11.0**, phát hành ngày **08/12/2026**. Đây là platform release có thay đổi tương thích đáng chú ý.

### 3.1. Các điều kiện quan trọng của Bitbucket Data Center 11.0

| Thành phần | Hỗ trợ theo tài liệu 11.0 | Lưu ý |
| --- | --- | --- |
| CPU | x86-64, tối thiểu 2 cores | Sizing production phụ thuộc tải |
| Memory | Tối thiểu 3 GB available | Tài liệu gợi ý 1 GB cho Bitbucket và 2 GB cho Git operations |
| OS | Linux cho production | macOS chỉ phục vụ evaluation, không dùng production |
| Java | Java 25 | Java 21 bị loại khỏi 11.0 |
| PostgreSQL | 16–18 | Kiểm tra patch/version cụ thể |
| SQL Server | 2019, 2022; release notes 11.0 bổ sung 2025 | Đối chiếu cả supported-platform matrix và release notes |
| Oracle | 19c, 23ai | Kiểm tra cấu hình được hỗ trợ |
| Azure PostgreSQL Flexible Server | Một primary node | Không tự giả định mọi topology đều được hỗ trợ |
| Amazon Aurora PostgreSQL | 16–17 | Topology được nêu là một writer, có thể có readers |
| H2 bundled | Evaluation cho Data Center | Không dùng làm production database |
| MySQL | Không hỗ trợ | Chuyển sang DBMS được hỗ trợ trước khi nâng cấp |

**Lưu ý:** Danh sách platform thay đổi theo release. Release notes 11.0 nêu SQL Server 2025 được bổ sung; nếu supported-platform matrix chưa phản ánh cùng lúc, kiểm tra trang cập nhật và compatibility matrix trước khi triển khai.

### 3.2. Không bỏ qua Java runtime

Bitbucket 11.0 yêu cầu Java 25. Nếu tự quản Java thay vì dùng JRE do installer cung cấp:

1. Cài đúng Java 25 trên từng node.
2. Cấu hình Bitbucket sử dụng runtime đó.
3. Kiểm tra `JAVA_HOME`/JVM path của service.
4. Không dùng Java 21 cho Bitbucket 11.0.
5. Kiểm tra app/plugin compatibility với Platform 9 trước khi nâng cấp.

### 3.3. Chọn topology ngay từ đầu

| Nhu cầu | Kiến trúc phù hợp |
| --- | --- |
| Lab hoặc nhóm nhỏ, chưa cần HA | Một node Data Center |
| Cần HA và mở rộng tải web/Git | Nhiều application nodes, shared DB, shared home, remote search |
| Muốn tăng tốc clone/pull tại nhiều vùng | Xem xét Bitbucket Mesh/Smart Mirroring theo kiến trúc |
| Cần DR | Backup database và filesystem nhất quán, có restore plan riêng |

Một Data Center license có thể chạy trên một node; việc dùng license Data Center không tự biến một máy đơn thành cluster có HA.

## 4. Phân biệt installation directory và `BITBUCKET_HOME`

### 4.1. Installation directory

Đây là nơi cài chương trình Bitbucket, ví dụ:

```text
/opt/atlassian/bitbucket
```

Nó chứa binaries, scripts, bundled libraries và các thành phần ứng dụng. Khi nâng cấp, installer có thể thay thế hoặc cập nhật nội dung ở đây.

### 4.2. Bitbucket home directory

Đây là nơi lưu dữ liệu và cấu hình runtime, ví dụ:

```text
/var/atlassian/application-data/bitbucket
```

Đường dẫn được installer tạo khi cài. Nếu cài thủ công từ archive, cần chỉ định `BITBUCKET_HOME` qua environment hoặc script `set-bitbucket-home.sh` trên Linux.

**Quy tắc quan trọng:** `BITBUCKET_HOME` phải tách khỏi installation directory; không đặt home bên trong installation directory hoặc làm hai thư mục trùng nhau. Nếu đặt sai, dữ liệu có thể bị ảnh hưởng khi nâng cấp và Bitbucket có thể không khởi động.

### 4.3. Cấu hình home khi cài từ archive

Ví dụ minh họa:

```bash
# Chỉ áp dụng cho cài đặt thủ công từ archive trên Linux.
# Chọn đường dẫn tuyệt đối, nằm ngoài installation directory.
export BITBUCKET_HOME=/var/atlassian/application-data/bitbucket
```

Hoặc cấu hình dòng `BITBUCKET_HOME` trong:

```text
<BITBUCKET_INSTALL>/bin/set-bitbucket-home.sh
```

Với installer chính thức, đường dẫn home được hỏi trong quá trình cài đặt. Không cần tự tạo một cấu hình khác nếu installer đã thiết lập đúng.

### 4.4. Không dùng một home cho nhiều instance độc lập

Mỗi Bitbucket instance độc lập cần home riêng. Chỉ các nodes thuộc **cùng một cluster** mới chia sẻ thư mục `shared` theo thiết kế. Hai instance khác nhau không được cùng ghi vào một shared home.

## 5. Dữ liệu nào nằm trong Bitbucket home?

Cấu trúc chính xác thay đổi theo phiên bản, topology và các tính năng được bật. Các thành phần quan trọng có thể gồm:

| Đường dẫn tương đối | Vai trò | Có được chia sẻ trong cluster? |
| --- | --- | --- |
| `shared/` | Dữ liệu và cấu hình chung | Có |
| `shared/bitbucket.properties` | System properties của Bitbucket | Có |
| `shared/config/` | Cấu hình ứng dụng | Có |
| `shared/data/` | Dữ liệu repository và các dữ liệu chia sẻ liên quan theo storage mode | Có |
| `shared/plugins/` | Dữ liệu plugin dùng chung | Có |
| `shared/keys/` | Encryption keys | Có; cần backup |
| `shared/secured/` | Secured configuration data | Có; cần backup |
| `shared/secrets-config.yaml` | Cấu hình secret storage | Có; cần backup |
| `caches/` | Cache và index cục bộ | Không |
| `log/` | Log của node | Không |
| `tmp/` | Temporary files | Không |
| `export/` | File export/migration | Theo node và workflow |
| `plugins/`, `lib/`, `bin/` | Thành phần local tùy cài đặt | Không |

Không sửa/xóa thủ công thư mục repository hoặc file dữ liệu trong khi Bitbucket đang chạy. Không coi mọi file trong home là file tạm; xóa nhầm `shared/data`, `shared/keys` hoặc `shared/secured` có thể làm mất dữ liệu hay khiến ứng dụng không giải mã được secrets.

### 5.1. Dung lượng cần theo dõi

Tách giám sát theo nhóm:

- Git repositories: dung lượng objects, packfiles và tăng trưởng lịch sử.
- Git LFS hoặc storage ngoài: phụ thuộc cấu hình.
- Shared configuration và plugins.
- Cache/index cục bộ.
- Logs và temporary files.
- Database data, transaction logs/WAL và backup snapshots.
- Mesh node storage nếu dùng Mesh.

Cần có headroom cho Git repack, migrations, indexing, backup và các tác vụ bảo trì. Không chỉ tính dung lượng working repository hiện tại.

## 6. Cài đặt Bitbucket Data Center trên Linux

Quy trình cài đặt production nên dùng service account chuyên biệt, không chạy ứng dụng bằng tài khoản người dùng cá nhân.

### 6.1. Chuẩn bị trước installer

- Kiểm tra Linux distribution/version trong supported platforms.
- Kiểm tra CPU, RAM, disk và filesystem.
- Chuẩn bị hostname/FQDN và DNS.
- Chọn installation directory.
- Chọn `BITBUCKET_HOME` nằm ở volume dữ liệu riêng.
- Chuẩn bị database đã được tạo và cho phép kết nối từ node.
- Chuẩn bị license và tài khoản admin ban đầu.
- Kiểm tra firewall, reverse proxy/load balancer và TLS.
- Với cluster, chuẩn bị shared file system và remote OpenSearch theo kiến trúc.

### 6.2. Cài bằng installer

Ví dụ:

```bash
# Chạy trong thư mục đã tải installer.
chmod +x atlassian-bitbucket-x.x.x-x64.bin

# Khởi chạy installer để tạo dedicated service account và service.
sudo ./atlassian-bitbucket-x.x.x-x64.bin
```

`x.x.x` phải được thay bằng phiên bản chính xác đã tải từ Atlassian. Installer sẽ yêu cầu các thông tin như:

1. Loại instance/topology.
2. Installation directory.
3. Home directory.
4. HTTP connector port và control port.

Chọn đúng loại triển khai theo hướng dẫn 11.0 cho single-node hoặc cluster. Không sao chép một tùy chọn installer của bản cũ sang phiên bản mới mà không kiểm tra tài liệu hiện hành.

### 6.3. Khởi động Setup Wizard

Sau khi installer hoàn tất và Bitbucket được khởi động, truy cập:

```text
http://localhost:7990
```

Trong môi trường production, hoàn thiện DNS, HTTPS và reverse proxy theo thiết kế trước khi mở truy cập cho người dùng. Cổng `7990` là cổng HTTP mặc định thường gặp trên node; load balancer có thể cung cấp HTTPS ở cổng bên ngoài.

### 6.4. Cấu hình ban đầu

Setup Wizard yêu cầu license, base URL và database connection. Nếu đã khai báo đầy đủ database properties trong `bitbucket.properties` trước lần chạy đầu, wizard có thể bỏ qua bước nhập database. Kiểm tra lại cấu hình thực tế sau khi wizard hoàn tất.

## 7. Vì sao production cần external database?

Bitbucket có database tích hợp để có thể chạy ngay cho evaluation. Đây không phải lựa chọn phù hợp cho production Data Center.

### 7.1. Database tích hợp

- H2 được bundled trong Bitbucket Data Center 11.0.
- H2 phù hợp cho evaluation/sandbox.
- Không dùng H2 như database production của một Data Center instance.
- HSQLDB không được hỗ trợ trong Bitbucket Data Center.
- H2 có một trường hợp riêng cho Bitbucket Mirror theo supported-platform matrix; không nhầm điều đó với database của Data Center primary instance.

### 7.2. External database

Production nên dùng DBMS có trong supported-platform matrix, ví dụ PostgreSQL, SQL Server hoặc Oracle ở phiên bản được hỗ trợ.

Lợi ích:

- Tách workload database khỏi application node.
- Dùng công cụ backup/monitoring của DBMS.
- Quản lý HA và capacity theo topology được hỗ trợ.
- Tăng khả năng kiểm soát transaction logs, storage, recovery và maintenance.
- Phục vụ kiến trúc cluster nhiều application nodes.

### 7.3. Không tự chọn DBMS chỉ vì ứng dụng kết nối được

Một JDBC driver có thể kết nối tới DBMS không có trong supported platforms, nhưng điều đó **không biến DBMS đó thành nền tảng được Atlassian hỗ trợ**. Kiểm tra version, topology và known issues trước khi thiết kế.

## 8. Chọn database được hỗ trợ

### 8.1. Ví dụ danh sách cho Bitbucket 11.0

| DBMS | Phiên bản được tài liệu liệt kê | Lưu ý |
| --- | --- | --- |
| PostgreSQL | 16–18 | Lựa chọn phổ biến cho cài đặt mới |
| Microsoft SQL Server | 2019, 2022; 2025 được nêu trong release notes 11.0 | Xác minh matrix/patch cụ thể |
| Oracle | 19c, 23ai | Kiểm tra cấu hình và driver |
| Azure PostgreSQL Flexible Server | Một primary node | Không tự giả định multi-primary |
| Amazon Aurora PostgreSQL | 16–17 | Một writer với reader replicas theo mô tả |
| H2 bundled | Evaluation-only cho Data Center | Không dùng production |
| MySQL | Không hỗ trợ | Cần chuyển sang DBMS được hỗ trợ |

### 8.2. Thiết kế topology database

- Tất cả application nodes kết nối tới **cùng dịch vụ database**.
- Dùng topology có trong supported platforms.
- Với dịch vụ managed/clustered, xác minh Bitbucket yêu cầu writable primary và cách failover.
- Không tự triển khai multi-writer/active-active nếu không có cấu hình được Atlassian hỗ trợ.
- Đặt database gần application nodes về network latency.
- Đặt firewall chỉ cho phép các Bitbucket nodes và quản trị viên DB cần thiết.

## 9. Chuẩn bị PostgreSQL cho Bitbucket

Ví dụ dưới đây dùng:

```text
PostgreSQL host: db01.example.internal
Database port: 5432
Database name: bitbucket
Database role: bitbucket_app
Bitbucket node: bb-node-01
```

Đây là thông tin giả định. Thay bằng hostname, role và policy của tổ chức.

### 9.1. Cài PostgreSQL phiên bản được hỗ trợ

1. Chọn PostgreSQL version có trong matrix Bitbucket 11.0.
2. Cài trên máy/managed service được phép.
3. Bật service và xác nhận trạng thái healthy.
4. Chuẩn bị volume/database storage đủ IOPS và dung lượng.
5. Thiết lập backup và point-in-time recovery theo policy.
6. Cấu hình TLS/network access từ Bitbucket nodes.

Không cài một major version mới nhất chỉ vì nhà cung cấp PostgreSQL đã phát hành nếu Bitbucket chưa hỗ trợ version đó.

### 9.2. Tạo role và database riêng

Dùng `psql` hoặc công cụ quản trị PostgreSQL với tài khoản DBA được phê duyệt:

```sql
CREATE ROLE bitbucket_app
  WITH LOGIN PASSWORD '<REPLACE_WITH_MANAGED_SECRET>';

CREATE DATABASE bitbucket
  WITH ENCODING = 'UTF8'
  OWNER = bitbucket_app;
```

**Không sử dụng chuỗi mật khẩu ví dụ hoặc ghi mật khẩu thật vào Git/ticket.** Lưu secret trong secret manager được tổ chức phê duyệt và inject theo quy trình an toàn.

### 9.3. Vì sao cần role riêng?

- Không dùng chung DB role với ứng dụng khác.
- Dễ audit hoạt động của Bitbucket.
- Có thể rotate credential theo lịch riêng.
- Giới hạn tác động khi credential bị lộ.
- Quản lý quyền và kết nối dễ hơn.

Bitbucket cần quyền database đủ để tạo và thay đổi schema objects phục vụ cài đặt/nâng cấp. Không cấp một role read-only cho ứng dụng; đồng thời không dùng tài khoản PostgreSQL superuser cho runtime Bitbucket.

### 9.4. UTF-8 và schema

Database cần UTF-8. PostgreSQL có default schema `public`; nếu tạo schema riêng, phải đặt schema đó thành default cho database role dùng bởi Bitbucket. Bitbucket sử dụng schema mặc định của role và không cung cấp một field riêng trong Setup Wizard để chỉ định schema.

Không tạo schema riêng rồi bỏ qua `search_path`, vì Bitbucket có thể không nhìn thấy bảng cần thiết.

## 10. Mở kết nối từ Bitbucket tới PostgreSQL

Nếu database chạy trên máy riêng:

1. PostgreSQL phải listen trên địa chỉ network phù hợp.
2. `pg_hba.conf` phải cho phép IP/subnet của các Bitbucket nodes.
3. Firewall/security group cho phép TCP tới port PostgreSQL.
4. DNS phải phân giải đúng từ mọi node.
5. TLS/certificate được cấu hình theo policy.
6. Kiểm tra kết nối từ từng node trước khi chạy Setup Wizard.

Ví dụ `pg_hba.conf` minh họa:

```text
# Placeholder: thay subnet bằng địa chỉ các Bitbucket nodes.
hostssl  bitbucket  bitbucket_app  10.20.30.0/24  scram-sha-256
```

Dòng này là ví dụ policy; phương thức auth và subnet phải phù hợp với PostgreSQL version, TLS và tiêu chuẩn của tổ chức. Không mở `0.0.0.0/0` hoặc toàn Internet để sửa lỗi kết nối.

### 10.1. Kiểm tra bằng psql từ node Bitbucket

```bash
psql "host=db01.example.internal port=5432 dbname=bitbucket user=bitbucket_app sslmode=require"
```

Công cụ sẽ yêu cầu mật khẩu theo phương thức nhập an toàn. Nếu tổ chức yêu cầu xác minh CA/hostname, dùng chế độ TLS tương ứng và CA certificate được phê duyệt.

Kiểm tra:

```sql
SELECT current_database();
SELECT current_user;
SHOW server_encoding;
SHOW search_path;
```

Kết quả cần xác nhận database đúng, role đúng, encoding UTF8 và schema path phù hợp.

### 10.2. Kiểm tra idle connection timeout

Atlassian yêu cầu PostgreSQL giữ idle connections ít nhất **10 phút**. Nếu database/proxy đóng connection sớm hơn, Bitbucket có thể gặp lỗi kết nối ngẫu nhiên khi tái sử dụng connection pool.

Kiểm tra cả:
- PostgreSQL server settings.
- Managed DB idle timeout.
- Connection proxy/pooler nếu có.
- Firewall/NAT timeout trên đường đi.

## 11. Kết nối PostgreSQL trong Setup Wizard

Khi chạy lần đầu:

1. Mở Bitbucket Setup Wizard.
2. Tại mục **Database**, chọn **External**.
3. Chọn **PostgreSQL**.
4. Nhập hostname hoặc IP.
5. Nhập TCP port (mặc định PostgreSQL thường dùng `5432`).
6. Nhập database name.
7. Nhập database username.
8. Nhập database password qua form an toàn.
9. Kiểm tra kết nối.
10. Tiếp tục wizard và hoàn tất cấu hình.

| Field | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Hostname | `db01.example.internal` | Database server |
| Port | `5432` | TCP port |
| Database | `bitbucket` | DB chứa Bitbucket data |
| Username | `bitbucket_app` | Role riêng của Bitbucket |
| Password | Secret manager value | Không lưu trong source control |

Sau khi wizard hoàn tất, vào khu vực quản trị Database để kiểm tra Bitbucket đang dùng đúng DB. Không chỉ dựa vào việc trang login hiển thị thành công.

## 12. Cấu hình database bằng `bitbucket.properties`

Bitbucket 11.0 dùng file:

```text
${BITBUCKET_HOME}/shared/bitbucket.properties
```

File được tạo tự động trong một số workflow, ví dụ database migration; có thể cần tạo thủ công nếu cài tự động. File dùng Java properties format. Thay đổi cấu hình yêu cầu restart Bitbucket.

### 12.1. Ví dụ cấu hình PostgreSQL

```properties
jdbc.driver=org.postgresql.Driver
jdbc.url=jdbc:postgresql://db01.example.internal:5432/bitbucket
jdbc.user=bitbucket_app
jdbc.password=<STORE_AS_A_SECRET>
```

Các giá trị phải khớp database và role đã tạo. `jdbc.url` phải là JDBC URL đúng với driver và topology.

**Không nhúng username/password vào JDBC URL.** Atlassian cảnh báo `jdbc.url` có thể được plugin đọc qua ApplicationPropertiesService và có thể xuất hiện trong support requests. Giữ username/password ở các property riêng.

### 12.2. Khi nào wizard bỏ qua màn hình database?

Nếu `jdbc.driver`, `jdbc.url`, `jdbc.user` và `jdbc.password` đã được cấu hình trong `bitbucket.properties` trước lần chạy Setup Wizard, Bitbucket sẽ dùng những giá trị đó và không hiển thị bước nhập database như thông thường.

Đây là hành vi hữu ích cho automated setup, nhưng cần kiểm tra file và secret injection trước khi start.

### 12.3. Bảo vệ file properties

- Chỉ service account Bitbucket và admin được ủy quyền có quyền đọc.
- Không commit file vào Git.
- Không đính kèm file có secret vào ticket.
- Không paste nội dung file vào chat.
- Bảo vệ backup chứa file này.
- Dùng secure properties/secret storage được hỗ trợ ở Bitbucket 11.0.
- Rotate DB credential theo quy trình và cập nhật secret storage an toàn.

## 13. Bảo vệ database password bằng secret storage

Bitbucket 11.0 hỗ trợ cơ chế secured properties. Theo cấu hình hiện hành, `jdbc.password` nằm trong nhóm properties cần được bảo vệ bằng secure storage.

Khi cơ chế bảo mật được thiết lập, Bitbucket có thể thay giá trị plaintext trong `bitbucket.properties` bằng marker như:

```properties
jdbc.password={ATL_SECURED}
```

Giá trị thực được chuyển vào backend secret storage theo `secrets-config.yaml`.

### 13.1. Những file cần bảo vệ

Trong shared home có các tài nguyên quan trọng:

```text
${BITBUCKET_HOME}/shared/keys/
${BITBUCKET_HOME}/shared/secured/
${BITBUCKET_HOME}/shared/secrets-config.yaml
```

- `keys/`: encryption keys.
- `secured/`: secured configuration data.
- `secrets-config.yaml`: cấu hình secret storage.

**Không backup mỗi `bitbucket.properties` rồi bỏ các encryption keys.** Khi restore, Bitbucket có thể không giải mã được secrets đã được bảo vệ nếu thiếu keys hoặc secured data tương ứng.

### 13.2. Quy trình rotate database password

1. Xác định database role và nơi lưu secret hiện tại.
2. Lập change window và xác nhận Bitbucket có thể dừng/restart.
3. Cập nhật password tại PostgreSQL bằng DBA.
4. Cập nhật secure secret backend/secured property theo hướng dẫn Bitbucket.
5. Restart Bitbucket khi cần.
6. Kiểm tra connection pool và startup logs.
7. Xác minh không có node nào còn dùng credential cũ.
8. Ghi nhận thời điểm rotation và người thực hiện.

Không đổi password trong PostgreSQL rồi để Bitbucket tiếp tục dùng credential cũ, cũng không sửa trực tiếp marker `{ATL_SECURED}` bằng plaintext tùy tiện.

## 14. Database connection pool và capacity

Bitbucket dùng connection pool HikariCP. Database phải có đủ connections cho tất cả application nodes và các ứng dụng/clients khác.

### 14.1. Những con số cần hiểu

Theo tài liệu PostgreSQL integration:

- Bitbucket thường sử dụng khoảng **25–30 connections** trong vận hành bình thường.
- Pool size tối đa là property có thể cấu hình.
- `db.pool.size.max` mặc định là **80 connections trên mỗi node**.

Mức 80 là giới hạn pool cấu hình, không phải số connection luôn mở.

### 14.2. Ước lượng cluster

Ví dụ cluster có 4 nodes:

```text
Maximum pool capacity per node = 80
Application nodes              = 4
Potential aggregate capacity   = 4 × 80 = 320
```

Database còn cần connections cho DBA, backup/monitoring, migration và các thành phần liên quan. Vì vậy không đặt PostgreSQL `max_connections` đúng bằng 320 rồi bỏ qua overhead.

### 14.3. Các property thường gặp

| Property | Default theo config docs | Ý nghĩa |
| --- | ---: | --- |
| `db.pool.size.max` | 80 | Maximum connections trong pool |
| `db.pool.size.idle` | 5 | Số idle connections pool cố gắng duy trì |
| `db.pool.timeout.connect` | 15 giây | Timeout khi mở connection |
| `db.pool.timeout.idle` | 1750 giây | Thời gian tối đa idle trước khi đóng |
| `db.pool.timeout.lifetime` | 30 phút | Lifetime tối đa của connection |
| `db.pool.timeout.leak` | 0 | Tắt leak detection mặc định |

Không tăng `db.pool.size.max` chỉ vì thấy pool exhausted. Cần kiểm tra query latency, DB CPU/IOPS, connection waits, node count, transaction duration và DB capacity trước.

### 14.4. Khi nào nên điều chỉnh?

- Connection pool thường xuyên cạn trong giờ cao điểm.
- Database còn dư capacity.
- Query/transaction không bị chậm vì DB CPU hoặc disk.
- Connection limit đã được tính cho tất cả nodes.
- Đã kiểm tra leak/long-running transactions.

Nếu database đang quá tải, tăng pool có thể làm vấn đề nghiêm trọng hơn.

## 15. Cấu hình database trong cluster

Trong Bitbucket Data Center cluster:

- Tất cả application nodes dùng chung một external database service.
- Database phải nằm trên platform/topology được hỗ trợ.
- Mỗi node có pool connections riêng.
- Các nodes cần kết nối database qua network ổn định.
- Database failover cần phù hợp với driver và cấu hình connection URL.

### 15.1. Không migrate DB khi nhiều nodes đang chạy

Database Migration Wizard **không được hỗ trợ khi nhiều hơn một cluster node đang chạy**. Nếu cần migrate từ embedded database hoặc từ DBMS này sang DBMS khác:

1. Chuẩn bị DBMS đích và backup.
2. Thực hiện migration khi chỉ có một node theo quy trình hỗ trợ.
3. Kiểm tra migration thành công và data integrity.
4. Sau đó mới cấu hình/khởi động các nodes còn lại.

Không chạy wizard song song trên cluster đang hoạt động.

### 15.2. Tránh active-active database không được hỗ trợ

Bitbucket cần một database topology tương thích với supported platforms. Không tự cấu hình nhiều writable primaries cho cùng một Bitbucket instance. Với dịch vụ managed như Aurora PostgreSQL, kiểm tra topology được Atlassian liệt kê, ví dụ một writer với read replicas.

## 16. Database Migration Wizard

Nếu đã cài Bitbucket với database tích hợp hoặc cần chuyển sang external DB, dùng **Database Migration Wizard** theo hướng dẫn của phiên bản.

### 16.1. Trình tự

1. Tạo external database mới và role riêng.
2. Xác nhận version/encoding/permissions/network.
3. Backup database hiện tại.
4. Backup toàn bộ Bitbucket home directory.
5. Chọn thời gian bảo trì.
6. Đảm bảo chỉ một cluster node chạy khi migrate Data Center.
7. Đăng nhập Bitbucket Administration.
8. Mở **Settings → Database**.
9. Chọn **Migrate database**.
10. Chọn database type và nhập thông tin DB đích.
11. Chạy migration và theo dõi log.
12. Sau migration, kiểm tra repository, PR, users, permissions và Pipelines integrations.
13. Xác nhận `bitbucket.properties` được cập nhật đúng.
14. Giữ bản backup và migration evidence theo retention.
15. Chỉ mở lại traffic sau khi kiểm tra đầy đủ.

### 16.2. Những lưu ý quan trọng

- Bitbucket sẽ không khả dụng trong quá trình migration.
- Chạy ngoài giờ cao điểm.
- Dùng database đích mới, sạch và dành riêng cho Bitbucket.
- Nếu migration thất bại giữa chừng, DB đích có thể đã được ghi một phần; chuẩn bị phương án tạo DB sạch để thử lại.
- Database migration có thể lâu hơn đáng kể khi dữ liệu lớn.
- Backup cả home directory và database, không chỉ một trong hai.
- Với cluster, migration phải hoàn thành trước khi chạy nhiều nodes.

### 16.3. Sau migration

Kiểm tra:

```text
Administration → Database
```

Xác nhận DBMS/connection đúng. Tiếp tục kiểm tra:

- Bitbucket startup logs.
- Database connectivity từ tất cả nodes.
- Repository browse/clone/push trong sandbox.
- PR metadata, comments và permissions.
- Webhooks, integrations và background jobs.
- Search indexing.
- Backup job sau migration.

Không xóa dump trong `export/` hoặc evidence migration ngay khi wizard báo hoàn tất nếu tổ chức cần giữ chúng để hỗ trợ điều tra lỗi.

## 17. Local home và shared home trong cluster

### 17.1. Local home

Mỗi application node có một home riêng:

```text
Node A: /var/atlassian/application-data/bitbucket
Node B: /var/atlassian/application-data/bitbucket
```

Đường dẫn có thể giống nhau trên các node, nhưng filesystem phía dưới là local disk của từng máy. Đây là nơi chứa cache, logs, temporary files và node-specific data.

### 17.2. Shared home

Thư mục `shared` bên trong mỗi local home được mount từ cùng một shared file system:

```text
Node A:
  /var/atlassian/application-data/bitbucket/shared
           │
           └──────────────┐
                          ▼
                   NFS shared export
                          ▲
           ┌──────────────┘
Node B:
  /var/atlassian/application-data/bitbucket/shared
```

Tất cả nodes nhìn thấy cùng nội dung qua **cùng mount path**.

### 17.3. Chỉ chia sẻ `shared`

Atlassian yêu cầu:

- `${BITBUCKET_HOME}/shared` là shared.
- Các thư mục còn lại của `${BITBUCKET_HOME}` là node-local.
- Không mount toàn bộ `BITBUCKET_HOME` lên NFS.
- Không để hai nodes cùng ghi vào local home của nhau.

Sai mô hình này có thể khiến cluster không hình thành hoặc làm hỏng dữ liệu/cache.

## 18. Chuẩn bị NFS shared home

Nếu chưa chuyển toàn bộ Git repositories sang Bitbucket Mesh, file system cho shared home cần đáp ứng yêu cầu hiệu năng và consistency.

### 18.1. Điều kiện file server

- Dedicated file server; tránh chạy thêm dịch vụ không liên quan.
- Cùng physical data center với cluster nodes.
- Kết nối LAN tốc độ cao.
- NFS được mount như một mount point thống nhất.
- NFS lock service được bật.
- Có đủ throughput, IOPS và capacity.
- Monitoring cho latency, queue và filesystem health.

### 18.2. Phiên bản NFS

- **NFSv3** là lựa chọn được tài liệu cài đặt 11.0 hướng dẫn.
- Nếu đã chuyển **tất cả repositories** sang Bitbucket Mesh, có thể dùng NFSv4 và các file-system options được liệt kê như EFS hoặc FSx.
- Nếu vẫn còn repositories trong shared home, không tự chuyển NFSv4 hoặc storage backend chỉ dựa vào việc đã bật một phần Mesh.

### 18.3. Tài khoản file server

Atlassian yêu cầu user `bitbucket` trên file server có quyền read/write đối với shared subdirectory.

Để bảo đảm quyền nhất quán:

- User `bitbucket` sở hữu files/folders trong shared subdirectory.
- Umask được thiết lập `0027` theo hướng dẫn.
- UID của `bitbucket` phải giống nhau trên NFS server và mọi Bitbucket cluster nodes.

Nếu UID khác nhau, quyền truy cập có thể biểu hiện như lỗi permission dù username giống nhau.

### 18.4. Ví dụ mount NFSv3

Giả định:

```text
NFS export: nfs01.example.internal:/exports/bitbucket-shared
Local home: /var/atlassian/application-data/bitbucket
Shared mount: /var/atlassian/application-data/bitbucket/shared
```

Ví dụ `/etc/fstab`:

```text
nfs01.example.internal:/exports/bitbucket-shared \
/var/atlassian/application-data/bitbucket/shared \
nfs rw,nfsvers=3,lookupcache=pos,noatime,_netdev 0 0
```

Sau đó trên từng node:

```bash
sudo mkdir -p /var/atlassian/application-data/bitbucket/shared
sudo mount -a
mount | grep bitbucket
df -h /var/atlassian/application-data/bitbucket/shared
```

Lệnh mount phải được điều chỉnh theo Linux distribution, NFS server, storage provider và mount options được tổ chức kiểm chứng. Không copy ví dụ vào production nếu chưa xác nhận export và ownership.

## 19. Cấu hình shared home cho các nodes

Sau khi shared file system sẵn sàng:

1. Tạo local home riêng trên mỗi node.
2. Tạo thư mục `shared` trong mỗi local home.
3. Mount cùng NFS export vào đúng path `${BITBUCKET_HOME}/shared`.
4. Xác minh mọi node thấy cùng file kiểm tra.
5. Kiểm tra UID/GID và permissions.
6. Xác minh các thư mục ngoài `shared` không bị mount nhầm.
7. Kiểm tra NFS locking và filesystem health.
8. Đặt `bitbucket.properties` trong shared home.
9. Cấu hình cluster discovery và credentials theo hướng dẫn.
10. Start node đầu tiên, sau đó lần lượt join các node còn lại.

### 19.1. Đồng bộ thời gian

Tất cả nodes cần:

- Đồng bộ clock qua NTP hoặc cơ chế tương đương.
- Có timezone cấu hình giống nhau.
- Không bị clock drift lớn.

Thời gian lệch gây khó khăn khi xử lý session, logs, cluster events và điều tra sự cố.

### 19.2. Cluster communication

Trong cluster, cần kiểm tra:

- Các nodes chạy cùng Bitbucket version.
- Network cho Hazelcast cluster communication (mặc định thường là port `5701`).
- Load balancer hỗ trợ HTTP cho web traffic và TCP cho SSH.
- Session affinity/sticky sessions theo cấu hình được hỗ trợ.
- Remote OpenSearch service được kết nối.
- External DB và shared file system đều sẵn sàng.

Không mở cluster ports rộng hơn subnet/nodes cần thiết.

## 20. Cấu hình `bitbucket.properties` trong cluster

File cấu hình dùng chung:

```text
${BITBUCKET_HOME}/shared/bitbucket.properties
```

Ví dụ cluster discovery minh họa:

```properties
# Multicast discovery nếu network hỗ trợ.
hazelcast.network.multicast=true

# Đặt tên cluster duy nhất trên LAN.
hazelcast.group.name=commerce-bitbucket-cluster

# Thay bằng secret riêng được lưu an toàn.
hazelcast.group.password=<CLUSTER_SECRET>
```

Nếu network không hỗ trợ multicast, có thể dùng TCP/IP discovery theo hướng dẫn version hiện tại và liệt kê địa chỉ các cluster nodes.

**Không dùng cùng cluster group name/password cho các cluster độc lập trên cùng LAN.** Nếu cấu hình trùng, nodes có thể tham gia nhầm cluster.

### 20.1. Cấu hình reverse proxy/load balancer

Ví dụ properties khi TLS terminate tại HAProxy/load balancer:

```properties
server.proxy-name=bitbucket.example.com
server.proxy-port=443
server.secure=true
server.require-ssl=true
```

Cần kiểm tra `base URL`, scheme, context path và HTTPS headers. Không để người dùng truy cập HTTP trực tiếp khi chính sách yêu cầu HTTPS.

## 21. Repository storage và Bitbucket Mesh

Bitbucket Mesh có thể thay đổi nơi lưu Git repositories trong kiến trúc Data Center. Khi sử dụng Mesh:

- Git repositories có thể được lưu trên Mesh nodes.
- Mỗi Mesh node có home/storage riêng.
- Application nodes giao tiếp với Mesh theo kiến trúc sản phẩm.
- Shared home vẫn có các dữ liệu cấu hình và thành phần dùng chung.
- Backup phải bao gồm Mesh node homes khi Mesh quản lý repositories.

Không cho rằng bật Mesh đồng nghĩa toàn bộ dữ liệu đã rời shared home. Kiểm tra repository nào đã migrate và storage backend của từng nhóm.

### 21.1. Shared filesystem khi dùng Mesh

Nếu đã chuyển **tất cả Git repositories** sang Mesh, Bitbucket 11.0 cho phép một số lựa chọn file system bổ sung cho shared home, gồm:

- NFSv4.
- Amazon EFS.
- Amazon FSx for NetApp ONTAP NFS.
- Amazon FSx for OpenZFS.
- Amazon FSx for Lustre.

Chỉ chọn sau khi kiểm tra supported platforms, topology và hiệu năng của storage provider.

### 21.2. SCM Cache

SCM Cache plugin đi kèm Bitbucket Data Center có thể giảm tải cho shared file server. Cache này nằm trên disk/SSD **local của từng cluster node**, không phải NFS shared mount.

Có thể cấp đủ disk/SSD để cache hoạt động hiệu quả, nhưng phải theo dõi dung lượng và không tự xóa cache khi Bitbucket đang chạy.

## 22. Kiểm tra database connectivity và application startup

Sau khi cấu hình database:

1. Start Bitbucket bằng service account.
2. Theo dõi startup logs.
3. Xác minh không có lỗi JDBC/authentication/schema.
4. Mở trang Bitbucket.
5. Vào Administration → Database để xác nhận database.
6. Kiểm tra user/group setup.
7. Tạo repository sandbox.
8. Push/clone một commit thử.
9. Tạo PR và kiểm tra metadata.
10. Kiểm tra database connections và query latency.
11. Với cluster, xác minh từng node join đúng cluster.
12. Kiểm tra load balancer và remote search.

### 22.1. Các log cần xem

Vị trí chính xác tùy installation/home path. Các log thường cần kiểm tra:

- `atlassian-bitbucket.log`.
- Logs của service manager.
- PostgreSQL server logs.
- NFS/file server logs.
- OpenSearch logs.
- Load balancer/reverse proxy logs.

Không gửi log có JDBC URL, credentials, tokens hoặc dữ liệu nhạy cảm ra ticket công khai.

### 22.2. Kiểm tra database qua SQL

Ví dụ:

```sql
SELECT current_database();
SELECT current_user;
SELECT version();
SHOW server_encoding;
```

Để quan sát connections:

```sql
SELECT state, count(*)
FROM pg_stat_activity
WHERE datname = 'bitbucket'
GROUP BY state;
```

Không chỉnh/xóa bảng Bitbucket trực tiếp bằng SQL để “sửa nhanh”. Các bảng là cấu trúc nội bộ của ứng dụng; thao tác ngoài quy trình được hỗ trợ có thể làm hỏng dữ liệu.

## 23. Backup phải bao gồm database và home directory nhất quán

Bitbucket Data Center lưu trạng thái trên nhiều nơi:

1. Home directory (shared/local data phù hợp).
2. External database.
3. Nếu dùng Mesh, home của từng Mesh node.
4. Encryption keys và secured configuration.
5. Các file cấu hình cần để khởi động và giải mã secrets.

### 23.1. Vì sao snapshot phải nhất quán?

Database chứa PRs, comments, users, groups và permissions. Home chứa Git repositories, plugins, configuration và data khác. Nếu chụp hai nguồn ở thời điểm khác nhau, restore có thể dẫn đến mismatch giữa repository state và metadata.

### 23.2. Những file quan trọng

Backup các thành phần được Atlassian chỉ rõ:

```text
${BITBUCKET_HOME}/shared/keys/
${BITBUCKET_HOME}/shared/secured/
${BITBUCKET_HOME}/shared/secrets-config.yaml
${BITBUCKET_HOME}/shared/bitbucket.properties
```

Không mất encryption keys khi backup/restore. Nếu mất keys, Bitbucket có thể không giải mã được secured secrets.

### 23.3. Search index

Nếu dùng remote OpenSearch, search indexes có thể được dựng lại từ dữ liệu trong home và database. Tuy nhiên phải có kế hoạch reindex và ước lượng thời gian rebuild; không nhầm “có thể tái tạo” với “không ảnh hưởng dịch vụ”.

### 23.4. Các phương án backup

Atlassian mô tả:

- **Zero Downtime Backup:** dùng snapshot nhất quán từ database và block-level filesystem snapshots.
- **DIY Backup:** phối hợp database dump/snapshot và filesystem snapshot, có thể cần khóa Bitbucket trong thời gian ngắn.
- Các snapshot home và database khi tất cả nodes đã dừng, theo quy trình phù hợp.

Chọn phương pháp dựa trên RPO/RTO, filesystem/database capabilities và mức downtime tổ chức chấp nhận.

## 24. Các lỗi thường gặp khi cấu hình database

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Setup Wizard không kết nối được DB | Host/port sai hoặc firewall | DNS, TCP port, network path | Sửa DB endpoint/firewall |
| PostgreSQL báo password authentication failed | Role/password không khớp | `pg_hba.conf`, role, secret store | Xác minh và rotate đúng credential |
| `no pg_hba.conf entry` | DB không cho IP Bitbucket | Client IP và HBA rule | Thêm rule giới hạn đúng subnet |
| `database does not exist` | DB name sai hoặc chưa tạo | `\l`, database name | Tạo/nhập đúng DB |
| Permission denied khi tạo bảng | Role thiếu DDL rights | Owner/schema privileges | Cấp quyền schema cần thiết |
| Encoding error | Database không dùng UTF-8 | `server_encoding` | Tạo database UTF-8 đúng |
| Lỗi ngẫu nhiên khi idle | DB/proxy đóng idle connection quá sớm | Idle timeout | Giữ idle connection tối thiểu 10 phút |
| Connection pool exhausted | DB chậm hoặc pool nhỏ/queries dài | Pool metrics, DB CPU/IO | Phân tích trước khi tăng pool |
| Too many connections | Tổng pool của nodes vượt DB limit | Số nodes × max pool + overhead | Capacity planning |
| JDBC driver class not found | Driver/version không phù hợp | `jdbc.driver`, bundled drivers | Chọn driver được hỗ trợ |
| Bitbucket dùng H2 trong production | Setup Wizard chọn nhầm embedded DB | Administration → Database | Chuyển external DB theo migration plan |
| MySQL connection hoạt động nhưng unsupported | DBMS không có trong supported matrix | Platform compatibility | Chuyển sang DBMS được hỗ trợ |
| DB failover khiến Bitbucket mất kết nối | JDBC URL/topology chưa tương thích | DB provider, logs | Dùng topology/driver được hỗ trợ |
| `jdbc.password` không giải mã | Mất keys/secured data | `shared/keys`, `shared/secured` | Khôi phục đồng bộ backup/config |
| DB migration timeout | Dữ liệu lớn hoặc còn activity | Migration logs, active users | Chọn maintenance window, backup, thử lại |
| Migration đích đã có dữ liệu một phần | Lần migration trước thất bại | DB target state | Dùng DB sạch theo quy trình |
| Database Wizard chạy khi nhiều nodes active | Sai thứ tự migration | Cluster node count | Dừng cluster về topology được hỗ trợ trước migrate |

## 25. Các lỗi thường gặp với thư mục dữ liệu và shared home

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Bitbucket không khởi động vì home path | Home nằm trong installation directory | `BITBUCKET_HOME` và install path | Chuyển home ra vị trí riêng |
| Installer tạo home sai volume | Chọn sai đường dẫn | Disk mount/installer settings | Sửa theo quy trình supported |
| Node không join cluster | Shared mount không đúng | `mount`, path và permissions | Mount đúng shared export |
| Hai nodes thấy dữ liệu khác nhau | Không cùng NFS export/path | `df`, mount source | Đồng bộ mount path |
| Permission denied trên shared | UID/GID khác nhau | `id bitbucket`, `ls -ln` | Đồng bộ UID/GID và ownership |
| Shared home đầy | Thiếu capacity/headroom | `df -h`, inode, IOPS | Mở rộng storage và cleanup an toàn |
| Node B ghi đè local cache của A | Mount nhầm toàn bộ home | Mount table | Chỉ chia sẻ `shared` |
| NFS latency cao | Storage/server/network quá tải | NFS metrics, latency | Tuning storage/network |
| NFS lock lỗi | Lock service/mount config | NFS logs | Sửa NFS locking |
| `bitbucket.properties` không áp dụng | Sai vị trí hoặc chưa restart | File path, permissions | Đặt trong shared và restart |
| Secrets không giải mã | Thiếu keys/secured config | `shared/keys`, `shared/secured` | Restore cùng snapshot |
| Search không có kết quả | OpenSearch unreachable hoặc index lỗi | Search logs/health | Khôi phục search, reindex |
| Mesh repo không truy cập được | Mesh node home/network/storage lỗi | Mesh logs và node health | Điều tra Mesh storage |
| Home backup có nhưng DB thiếu | Backup không nhất quán | Snapshot timestamps | Restore đồng bộ hai nguồn |
| DB backup có nhưng repo thiếu | Shared home/Mesh chưa backup | Home/mesh inventory | Bổ sung filesystem snapshots |

## 26. Quy trình kiểm tra sau cài đặt

### 26.1. Standalone

- [ ] Bitbucket service chạy dưới dedicated account.
- [ ] Installation directory và `BITBUCKET_HOME` tách biệt.
- [ ] Home nằm trên volume có dung lượng và quyền phù hợp.
- [ ] Database là external DB được hỗ trợ.
- [ ] Database role dành riêng cho Bitbucket.
- [ ] UTF-8, schema và connection settings đúng.
- [ ] `bitbucket.properties` nằm đúng vị trí.
- [ ] Credentials được bảo vệ.
- [ ] Repository sandbox tạo/clone/push được.
- [ ] Logs không có JDBC/authentication errors.
- [ ] Backup database và home được cấu hình.

### 26.2. Cluster

- [ ] Mọi nodes cùng Bitbucket version.
- [ ] Java runtime đúng version.
- [ ] Mỗi node có local home riêng.
- [ ] Chỉ `shared` được mount chung.
- [ ] Shared path giống nhau trên mọi nodes.
- [ ] NFS version/storage được supported cho Mesh status hiện tại.
- [ ] UID/GID của service account giống nhau.
- [ ] NFS lock và consistency được kiểm tra.
- [ ] External DB có đủ connections cho tất cả nodes.
- [ ] OpenSearch remote service healthy.
- [ ] Clock/timezone đồng bộ.
- [ ] Hazelcast cluster communication được phép.
- [ ] Load balancer sticky sessions và HTTP/TCP routing đúng.
- [ ] Restore/backup plan đã được diễn tập.

## 27. Bài thực hành

### Bài A — Phân biệt thư mục

Cho cấu trúc:

```text
/opt/atlassian/bitbucket
/var/atlassian/application-data/bitbucket
/var/atlassian/application-data/bitbucket/shared
```

Hãy xác định:

1. Đâu là installation directory?
2. Đâu là `BITBUCKET_HOME`?
3. Đâu là shared home trong cluster?
4. Vì sao không đặt home bên trong installation directory?
5. Nếu có hai instances độc lập, chúng có được dùng chung home không?

### Bài B — Chuẩn bị PostgreSQL sandbox

1. Chọn PostgreSQL version được Bitbucket 11.0 hỗ trợ.
2. Tạo role `bitbucket_app`.
3. Tạo database `bitbucket` UTF-8.
4. Cấu hình schema default.
5. Cho phép network từ Bitbucket node qua `pg_hba.conf`.
6. Kiểm tra kết nối bằng `psql`.
7. Xác minh idle timeout ít nhất 10 phút.
8. Không dùng password ví dụ; lấy secret từ kho được phê duyệt.

### Bài C — Kết nối qua Setup Wizard

1. Cài Bitbucket trên Linux sandbox.
2. Chọn external database.
3. Chọn PostgreSQL.
4. Nhập host/port/database/user/password.
5. Hoàn tất wizard.
6. Mở Administration → Database.
7. Xác nhận DBMS và connection.
8. Tạo repository thử nghiệm và push một commit.
9. Xem logs và database connections.

### Bài D — Cấu hình bằng `bitbucket.properties`

1. Xác định shared home.
2. Tạo `shared/bitbucket.properties`.
3. Khai báo JDBC driver/URL/user.
4. Bảo vệ password bằng secure properties/secret storage.
5. Restart Bitbucket theo change plan.
6. Kiểm tra Setup Wizard và database connection.
7. Xác minh file không bị commit hoặc lộ trong log.

### Bài E — Thiết kế cluster home

Với hai nodes:

```text
bb-node-01: /var/atlassian/application-data/bitbucket
bb-node-02: /var/atlassian/application-data/bitbucket
nfs01:      /exports/bitbucket-shared
```

Hãy:

- Mount cùng NFS export vào `.../bitbucket/shared` trên cả hai nodes.
- Kiểm tra các thư mục local vẫn local.
- Xác minh UID/GID `bitbucket`.
- Kiểm tra permissions và NFS locks.
- Xác minh file test trong shared xuất hiện trên cả hai nodes.
- Không chạy cluster production chỉ để làm bài lab.

### Bài F — Tính connection capacity

Cluster có 3 nodes, pool max mặc định 80 mỗi node. Hãy tính:

```text
3 × 80 = 240 possible pooled connections
```

Sau đó cộng connection budget cho DBA, backup/monitoring và các clients khác. Đề xuất database max connection phù hợp, có headroom và không dựa vào một con số cứng thiếu kiểm chứng.

### Bài G — Di chuyển database

Một instance đang dùng H2 evaluation và cần chuyển sang PostgreSQL:

1. Backup home directory.
2. Tạo PostgreSQL database/role.
3. Chọn maintenance window.
4. Chạy Database Migration Wizard.
5. Kiểm tra `bitbucket.properties`.
6. Xác minh repository/PR/permissions.
7. Với Data Center cluster, hoàn tất migration trước khi start nhiều nodes.
8. Ghi kết quả và giữ backup theo retention.

### Bài H — Diễn tập restore

Dùng snapshot sandbox để khôi phục đồng bộ database và home. Kiểm tra:

- Git repository data.
- Users/groups/permissions.
- Pull requests/comments.
- Shared encryption keys.
- Secured configuration.
- Mesh node data nếu có.
- Search index có thể rebuild.
- Thời gian phục hồi và consistency.

## 28. Câu hỏi tự đánh giá

1. Bitbucket Data Center khác Bitbucket Cloud ở trách nhiệm hạ tầng nào?
2. Installation directory và `BITBUCKET_HOME` khác nhau ra sao?
3. Vì sao home phải nằm ngoài installation directory?
4. Khi cài từ archive, đặt `BITBUCKET_HOME` ở đâu?
5. Database chứa những nhóm dữ liệu nào?
6. Git repository data nằm trong database hay home/storage?
7. H2 phù hợp cho mục đích nào?
8. Vì sao production cần external database?
9. MySQL có được hỗ trợ cho Bitbucket Data Center không?
10. Bitbucket 11.0 yêu cầu Java version nào?
11. Những PostgreSQL versions nào được liệt kê cho 11.0?
12. SQL Server 2025 được nhắc trong tài liệu release nào?
13. Vì sao database role nên dành riêng cho Bitbucket?
14. Database cần character set nào?
15. Vì sao `pg_hba.conf` phải cho phép đúng Bitbucket nodes?
16. Idle connection timeout tối thiểu theo tài liệu là bao lâu?
17. Bitbucket thường dùng bao nhiêu DB connections trong hoạt động bình thường?
18. `db.pool.size.max` mặc định là bao nhiêu?
19. Vì sao phải tính tổng connections theo số cluster nodes?
20. File `bitbucket.properties` nằm ở đâu?
21. Những JDBC properties nào dùng để cấu hình PostgreSQL?
22. Vì sao không nhúng password trong JDBC URL?
23. `jdbc.password={ATL_SECURED}` có ý nghĩa gì?
24. Vì sao phải backup `shared/keys` và `shared/secured`?
25. Shared home khác local home thế nào?
26. Trong cluster, thư mục nào được mount chung?
27. Vì sao không mount toàn bộ `BITBUCKET_HOME`?
28. NFSv3 và NFSv4 được dùng trong những điều kiện nào?
29. Vì sao UID của service account phải giống nhau trên các nodes?
30. NFS lock service có vai trò gì?
31. Bitbucket Mesh làm thay đổi repository storage thế nào?
32. OpenSearch có cần backup cùng database/home không?
33. Vì sao database migration không chạy khi nhiều nodes đang hoạt động?
34. Những dữ liệu nào cần backup nhất quán?
35. Tại sao chỉ backup database là không đủ?
36. Khi restore, vì sao thiếu encryption keys có thể làm hỏng truy cập secrets?
37. Vì sao cần kiểm tra repository clone/push sau cài đặt?
38. Lỗi pool exhausted có luôn được sửa bằng cách tăng pool size không?
39. Những dấu hiệu nào cho thấy shared home đang bị mount sai?
40. Một cluster hoàn chỉnh cần những thành phần hạ tầng nào ngoài application nodes?

**Tiêu chí đạt:** Người học giải thích được database/home/shared-home, tạo PostgreSQL database UTF-8 và kết nối được Bitbucket sandbox, cấu hình đúng `bitbucket.properties`, phân biệt local/shared directories trong cluster, và lập được kế hoạch backup nhất quán cho database, home và encryption keys.

## 29. Checklist triển khai production

### Nền tảng và cài đặt

- [ ] Bitbucket version còn được hỗ trợ.
- [ ] Java/OS/DBMS nằm trong supported platforms.
- [ ] Service account riêng, quyền tối thiểu.
- [ ] Installation directory và home directory tách biệt.
- [ ] DNS/FQDN, HTTPS và reverse proxy đúng.
- [ ] License và admin account được quản lý an toàn.
- [ ] Firewall chỉ mở các ports cần thiết.

### Database

- [ ] External DBMS được hỗ trợ.
- [ ] Database riêng và role riêng.
- [ ] UTF-8 và schema default đúng.
- [ ] `pg_hba.conf`/firewall chỉ cho phép nodes phù hợp.
- [ ] TLS và credential storage theo policy.
- [ ] Idle connections được giữ tối thiểu 10 phút.
- [ ] Connection pool tính theo số nodes.
- [ ] DB monitoring, backup và failover được thử.
- [ ] Không dùng active-active topology không được hỗ trợ.

### Home và storage

- [ ] `BITBUCKET_HOME` nằm ngoài installation directory.
- [ ] Mỗi node có local home riêng.
- [ ] Chỉ `${BITBUCKET_HOME}/shared` được mount chung.
- [ ] Shared file system đạt consistency/locking/performance.
- [ ] UID/GID và umask nhất quán.
- [ ] NFS version phù hợp với trạng thái Mesh.
- [ ] Có dung lượng và inode headroom.
- [ ] Mesh node homes được backup nếu dùng Mesh.

### Bảo mật và backup

- [ ] `bitbucket.properties` không bị lộ.
- [ ] DB password được bảo vệ qua secret storage.
- [ ] `shared/keys`, `shared/secured`, `secrets-config.yaml` được backup.
- [ ] Database và home snapshots nhất quán.
- [ ] Có offsite backup và retention.
- [ ] Restore drill định kỳ.
- [ ] Search index rebuild plan.
- [ ] Log/metrics cho database, NFS, nodes và OpenSearch.

## 30. Tài liệu tham khảo chính thức

Các nguồn dưới đây được đối chiếu với Bitbucket Data Center 11.0 và tài liệu Atlassian liên quan. Luôn kiểm tra lại supported platforms và patch release trước khi triển khai production.

- [Install Bitbucket Data Center — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html)
- [Supported platforms — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html)
- [Connect Bitbucket to PostgreSQL — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-postgresql-776640389.html)
- [Connect Bitbucket to an external database](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-an-external-database-776640378.html)
- [Configuration properties — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html)
- [Set the home directory — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/set-the-home-directory-1188783738.html)
- [Set up a Bitbucket Data Center cluster](https://confluence.atlassian.com/bitbucketserver/set-up-a-bitbucket-data-center-cluster-776640052.html)
- [Adding and removing Data Center nodes](https://confluence.atlassian.com/bitbucketserver/adding-and-removing-data-center-nodes-776640065.html)
- [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-776640081.html)
- [Data recovery and backups — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Bitbucket DIY Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640059.html)
- [Bitbucket Zero Downtime Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-776640061.html)
- [Install and configure a remote OpenSearch server](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-776640090.html)
- [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-776640103.html)

**Ghi nhớ:** Bitbucket Data Center cần database và home directory được cấu hình đúng cùng nhau. Database lưu metadata cộng tác và quyền; home/shared storage chứa Git repositories, cấu hình và dữ liệu ứng dụng. Trong cluster, tất cả nodes dùng chung external database và **chỉ** `${BITBUCKET_HOME}/shared`; các phần home còn lại là local. Production cần DBMS được hỗ trợ, UTF-8, role riêng, đủ connection capacity, file system có consistency/locking, và backup nhất quán cả database, home, Mesh data cùng encryption keys. Một lần cài đặt chỉ được xem là hoàn tất sau khi kiểm tra startup, clone/push, PR metadata, cluster membership và restore plan.
