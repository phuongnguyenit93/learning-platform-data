# Định tuyến /api, nội dung tĩnh và SPA trên cùng một tên miền

## 1. Mục tiêu bài thực hành

Trong bài lab này, bạn triển khai một Nginx làm điểm vào duy nhất cho một ứng dụng web. Nginx phân phối ba nhóm request trên cùng hostname:

- **API:** request có prefix `/api/` được reverse proxy tới backend Node.js.
- **Nội dung tĩnh:** file HTML, JavaScript, CSS và ảnh được phục vụ trực tiếp từ filesystem của Nginx.
- **SPA routes:** các URL phía client như `/about` hoặc `/settings` được fallback về `index.html` để JavaScript phía trình duyệt chọn màn hình.

Sau lab, trình duyệt chỉ truy cập một origin, ví dụ `http://localhost:8080`. Frontend gọi API bằng đường dẫn tương đối `/api/items`; người dùng có thể tải trực tiếp một deep link như `/about` mà không gặp 404 từ web server.

Bài học thuộc chương **Bài thực hành** của module **NETWORK_PROXY_NGINX**. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Kết quả cần đạt:**

1. Tổ chức được thư mục frontend, API và cấu hình Nginx.
2. Cấu hình upstream và reverse proxy cho `/api/`.
3. Phục vụ file tĩnh và trả 404 khi asset không tồn tại.
4. Dùng `try_files` để hỗ trợ SPA deep link.
5. Giữ request API lỗi ở backend, không fallback nhầm thành `index.html`.
6. Kiểm tra routing bằng curl, trình duyệt, access log và Nginx config test.
7. Giải thích được tác dụng của thứ tự location, `proxy_pass` và cache header.

## 2. Kiến trúc và luồng request

### 2.1. Topology

Lab dùng Docker Compose để chạy Nginx và API trên cùng một network nội bộ:

~~~text
Browser / curl
      |
      | http://localhost:8080
      v
+-------------------------------+
| Nginx container :80           |
|                               |
|  /api       -> redirect /api/ |
|  /api/*     -> api:3000       |
|  /assets/*  -> static files   |
|  /about     -> /index.html    |
|  /settings  -> /index.html    |
+-------------------------------+
       |                  |
       |                  +--> /usr/share/nginx/html
       |                       index.html, assets/*
       |
       +---- Docker network ----> API container :3000
                                  /api/health
                                  /api/items
~~~

Nginx là dịch vụ duy nhất publish port ra host. API chỉ expose port 3000 trong Docker network, vì vậy trình duyệt không gọi trực tiếp API container.

### 2.2. Một hostname, nhiều cách xử lý

| Request | Nơi xử lý | Kết quả mong đợi |
|---|---|---|
| `/` | Nginx static + SPA | `index.html` |
| `/assets/app.js` | Nginx static | JavaScript file |
| `/assets/missing.js` | Nginx static | 404 |
| `/api` | Nginx redirect | 308 tới `/api/` |
| `/api/health` | API upstream | JSON health response |
| `/api/items?category=network` | API upstream | JSON danh sách item |
| `/api/unknown` | API upstream | JSON 404 |
| `/about` | Nginx SPA fallback | `index.html`, sau đó frontend render About |
| `/settings/profile` | Nginx SPA fallback | `index.html`, sau đó frontend render Settings |

Ranh giới quan trọng là prefix `/api/`. Khi request bắt đầu bằng `/api/`, Nginx phải chuyển tới backend. Một API route không tồn tại phải nhận 404 từ backend; không được trả HTML `index.html` như thể đó là trang SPA.

### 2.3. Vì sao dùng cùng origin?

Origin gồm scheme, hostname và port. Nếu frontend được tải từ `http://localhost:8080` và gọi API qua `/api/items`, browser gửi request tới cùng origin. Cách này đơn giản hóa CORS và cookie policy.

Nếu frontend gọi trực tiếp `http://localhost:3000`, origin sẽ khác port và cần cấu hình CORS phù hợp. Trong lab, Nginx làm điểm vào duy nhất nên frontend không cần biết hostname hoặc port của API container.

## 3. Chuẩn bị môi trường và cấu trúc thư mục

### 3.1. Điều kiện

Cần có:
- Docker Engine hoặc Docker Desktop đang chạy.
- Docker Compose plugin, dùng lệnh `docker compose`.
- Terminal có curl.
- Trình duyệt hiện đại.

Kiểm tra:

~~~bash
docker version
docker compose version
curl --version
~~~

Các lệnh được viết cho Linux/macOS shell hoặc terminal tương thích. Trên Windows có thể dùng PowerShell; cú pháp Docker Compose và URL test giữ nguyên.

### 3.2. Tạo cây thư mục

Tạo một thư mục làm việc, ví dụ `nginx-spa-lab`:

~~~text
nginx-spa-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── api/
│   └── server.js
└── web/
    ├── index.html
    └── assets/
        └── app.js
~~~

Mỗi phần có trách nhiệm riêng:
- `compose.yaml` tạo network và hai container.
- `nginx/default.conf` định nghĩa upstream, location và fallback.
- `api/server.js` là backend demo.
- `web/` chứa tài nguyên frontend mà Nginx phục vụ trực tiếp.

Tạo các thư mục trước khi lưu nội dung ở những phần tiếp theo.

## 4. Tạo backend API

### 4.1. File api/server.js

Backend dùng module HTTP tích hợp của Node.js, không cần cài package ngoài:

~~~javascript
const http = require('node:http');
const { URL } = require('node:url');

const items = [
  { id: 1, name: 'Nginx reverse proxy', category: 'network' },
  { id: 2, name: 'SPA routing', category: 'frontend' },
  { id: 3, name: 'Upstream health check', category: 'network' }
];

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, 'http://api.internal');

  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');

  if (req.method === 'GET' && requestUrl.pathname === '/api/health') {
    res.writeHead(200);
    res.end(JSON.stringify({
      status: 'ok',
      service: 'demo-api'
    }));
    return;
  }

  if (req.method === 'GET' && requestUrl.pathname === '/api/') {
    res.writeHead(200);
    res.end(JSON.stringify({
      status: 'ok',
      routes: ['/api/health', '/api/items']
    }));
    return;
  }

  if (req.method === 'GET' && requestUrl.pathname === '/api/items') {
    const category = requestUrl.searchParams.get('category');
    const filtered = category
      ? items.filter((item) => item.category === category)
      : items;

    res.writeHead(200);
    res.end(JSON.stringify({
      count: filtered.length,
      items: filtered
    }));
    return;
  }

  res.writeHead(404);
  res.end(JSON.stringify({
    error: 'API route not found',
    path: requestUrl.pathname
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('Demo API listening on port 3000');
});
~~~

### 4.2. Vì sao backend bind 0.0.0.0?

Container có network namespace riêng. Nếu Node.js chỉ bind 127.0.0.1, nó chỉ nhận kết nối trong loopback của chính container. Nginx container khác không thể kết nối tới địa chỉ loopback đó.

Bind `0.0.0.0:3000` cho phép các container cùng network kết nối tới API qua tên service `api` và port 3000. Không cần publish port API ra host.

### 4.3. Hợp đồng API

Backend có ba route:
- `GET /api/health` trả trạng thái service.
- `GET /api/` trả danh sách route API được hỗ trợ; endpoint này nhận request sau redirect từ `/api`.
- `GET /api/items` đọc query parameter `category` và lọc danh sách.

Các route khác trả JSON 404. Đây là chủ ý của lab: khi gọi `/api/unknown`, Nginx phải giữ nguyên đường đi API và để backend trả lỗi JSON. Nếu nhận `index.html`, cấu hình SPA fallback đang chiếm nhầm request API.

## 5. Tạo frontend SPA và file tĩnh

### 5.1. File web/index.html

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nginx SPA Routing Lab</title>
</head>
<body>
  <header>
    <h1>Nginx SPA Routing Lab</h1>
    <nav>
      <a href="/" data-route>Trang chủ</a>
      <a href="/about" data-route>Giới thiệu</a>
      <a href="/settings/profile" data-route>Cài đặt</a>
    </nav>
  </header>

  <main>
    <h2 id="page-title">Đang tải...</h2>
    <p id="page-description"></p>
    <button id="load-items" type="button">Tải dữ liệu API</button>
    <pre id="api-output"></pre>
  </main>

  <script src="/assets/app.js" defer></script>
</body>
</html>
~~~

### 5.2. File web/assets/app.js

~~~javascript
const title = document.getElementById('page-title');
const description = document.getElementById('page-description');
const output = document.getElementById('api-output');

function renderRoute() {
  const path = window.location.pathname;

  if (path === '/') {
    title.textContent = 'Trang chủ';
    description.textContent = 'Trang này được Nginx phục vụ từ index.html.';
    return;
  }

  if (path === '/about') {
    title.textContent = 'Giới thiệu';
    description.textContent = 'Đây là SPA route /about.';
    return;
  }

  if (path === '/settings/profile') {
    title.textContent = 'Hồ sơ cài đặt';
    description.textContent = 'Deep link được Nginx fallback về index.html.';
    return;
  }

  title.textContent = 'Không tìm thấy trang';
  description.textContent = 'Frontend không định nghĩa route ' + path;
}

document.querySelectorAll('[data-route]').forEach((link) => {
  link.addEventListener('click', (event) => {
    event.preventDefault();
    window.history.pushState({}, '', link.getAttribute('href'));
    renderRoute();
  });
});

window.addEventListener('popstate', renderRoute);

document.getElementById('load-items').addEventListener('click', async () => {
  output.textContent = 'Đang gọi API...';

  try {
    const response = await fetch('/api/items?category=network');

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    const data = await response.json();
    output.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    output.textContent = 'API error: ' + error.message;
  }
});

renderRoute();
~~~

### 5.3. Phân biệt static asset và SPA route

- `/assets/app.js` là file vật lý. Nếu file không tồn tại, server phải trả 404.
- `/about` không phải file vật lý. Nginx trả `index.html` để SPA router render màn hình tương ứng.
- `/api/items` là API route. Nginx chuyển request tới backend, không trả `index.html`.

Ba trường hợp cần có policy riêng. Nếu gom tất cả vào một location fallback, file JS bị thiếu hoặc API route sai có thể nhận HTML 200; lỗi chỉ lộ ra ở browser khi JavaScript cố parse response.

## 6. Cấu hình Docker Compose

### 6.1. File compose.yaml

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./api/server.js:/app/server.js:ro
    expose:
      - "3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/api/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 10

  nginx:
    image: nginx:1.28-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./web:/usr/share/nginx/html:ro
    depends_on:
      api:
        condition: service_healthy
~~~

API chỉ khai báo `expose 3000`, không có `ports` mapping. Nginx publish 8080 trên host và forward request nội bộ tới `api:3000`.

Health check giúp Compose đợi API sẵn sàng trước khi khởi động Nginx. Nếu thay phiên bản Node hoặc cách chạy backend, hãy bảo đảm health check vẫn dùng được.

## 7. Cấu hình Nginx định tuyến ba nhóm request

### 7.1. File nginx/default.conf

~~~nginx
upstream api_backend {
    server api:3000;
    keepalive 16;
}

server {
    listen 80 default_server;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    access_log /var/log/nginx/access.log;
    error_log  /var/log/nginx/error.log warn;

    # Chuẩn hóa endpoint gốc của API và giữ query string.
    location = /api {
        return 308 /api/$is_args$args;
    }

    # API luôn đi tới backend, kể cả khi route không tồn tại.
    location ^~ /api/ {
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;

        # Không có URI component: giữ prefix /api/ khi forward.
        proxy_pass http://api_backend;
    }

    # File asset phải tồn tại; không fallback về index.html.
    location ^~ /assets/ {
        try_files $uri =404;
        expires 5m;
    }

    # HTML entry point cần được kiểm tra phiên bản mới thường xuyên.
    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    # Route phía client của SPA fallback về index.html.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

### 7.2. Phân tích thứ tự location

Nginx chọn location dựa trên URI path đã chuẩn hóa. Trong cấu hình lab:
- `location = /api` xử lý chính xác path /api và trả redirect.
- `location ^~ /api/` giữ toàn bộ API prefix, ngăn regex location khác chiếm request.
- `location ^~ /assets/` chỉ phục vụ file asset trong thư mục assets.
- `location = /index.html` áp dụng cache policy cho HTML entry point.
- `location /` xử lý file tồn tại hoặc SPA fallback.

Exact location được xét ưu tiên. Prefix dài nhất được chọn; `^~` yêu cầu Nginx bỏ qua bước kiểm tra regex sau khi prefix này được chọn. Với lab không có regex location, `^~` làm rõ ranh giới API và assets khi cấu hình được mở rộng.

### 7.3. Vì sao API location phải đứng riêng?

Nếu chỉ dùng:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

thì request `/api/unknown` có thể được fallback thành `index.html` khi file không tồn tại. Browser nhận 200 text/html thay vì JSON 404. Điều này che giấu lỗi routing và làm frontend báo lỗi parse JSON.

Location `^~ /api/` đảm bảo mọi request dưới prefix API được proxy tới backend. Backend chịu trách nhiệm trả 404 cho route API không tồn tại.

### 7.4. Hiểu proxy_pass có và không có URI component

Trong lab dùng:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}
~~~

`proxy_pass` không có URI component phía sau tên upstream, nên request URI được chuyển tới backend với prefix `/api/` còn nguyên. Backend Node.js vì vậy nhận `/api/health` và `/api/items`.

Nếu đổi thành:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

URI prefix khớp location sẽ được thay bằng dấu slash trong URI của proxy_pass. Request `/api/items?category=network` được chuyển tới backend dưới dạng `/items?category=network`. Khi đó backend phải đổi route sang `/items`.

Chọn một hợp đồng nhất quán:
- Giữ prefix `/api/` ở backend: dùng `proxy_pass http://api_backend;`.
- Bỏ prefix trước khi tới backend: dùng `proxy_pass http://api_backend/;` và định nghĩa route backend tương ứng.

Không thêm hoặc bỏ slash sau upstream theo cảm tính; đây là thay đổi routing có thể làm API trả 404.

### 7.5. Cache policy cho SPA

`index.html` thường là entry point chứa tên asset bundle. Nên revalidate HTML thường xuyên để người dùng nhận manifest/bundle mới sau deployment.

Asset có tên chứa content hash, ví dụ `app.4f92a1.js`, có thể được cache lâu với `Cache-Control: public, max-age=31536000, immutable`. Lab dùng `app.js` chưa fingerprint nên chỉ đặt cache ngắn 5 phút; directive `expires 5m` tự tạo header `Cache-Control: max-age=300`.

Trong production, hãy:
- Dùng filename fingerprint cho asset.
- Chỉ đặt immutable cho file có URL thay đổi khi nội dung thay đổi.
- Giữ `index.html` có `no-cache` hoặc policy revalidation phù hợp.
- Không cache API response có dữ liệu cá nhân nếu chưa có policy rõ ràng.

## 8. Khởi chạy và kiểm tra cấu hình

### 8.1. Kiểm tra Nginx config

Khởi chạy container:

~~~bash
docker compose up -d
~~~

Kiểm tra trạng thái:

~~~bash
docker compose ps
~~~

Xác minh cú pháp Nginx trong container:

~~~bash
docker compose exec nginx nginx -t
~~~

Nếu Nginx không chạy, đọc log:

~~~bash
docker compose logs --tail=100 nginx
docker compose logs --tail=100 api
~~~

Nginx cần mount được `default.conf` và `web` directory. API cần khởi động thành công và health check phải chuyển sang healthy.

### 8.2. Kiểm tra trang chủ và file tĩnh

~~~bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/index.html
curl -i http://localhost:8080/assets/app.js
~~~

Kỳ vọng:
- Trang chủ trả 200 và Content-Type HTML.
- `index.html` có Cache-Control no-cache.
- `app.js` trả 200 với JavaScript content type.
- Asset có cache header ngắn theo cấu hình.

Kiểm tra asset không tồn tại:

~~~bash
curl -i http://localhost:8080/assets/missing.js
~~~

Kỳ vọng là 404. Response không được chứa HTML của SPA.

### 8.3. Kiểm tra API

~~~bash
curl -i http://localhost:8080/api/health
curl -i 'http://localhost:8080/api/items?category=network'
curl -i http://localhost:8080/api/unknown
~~~

Kỳ vọng:
- `/api/health` trả 200 JSON.
- `/api/items` trả JSON chỉ gồm item category network.
- `/api/unknown` trả 404 JSON do backend tạo.

Kiểm tra `/api` không có slash cuối:

~~~bash
curl -i 'http://localhost:8080/api?source=lab'
~~~

Kỳ vọng là 308 với Location trỏ tới `/api/?source=lab`. Kiểm tra cả response đầu tiên và request sau redirect:

~~~bash
curl -i -L 'http://localhost:8080/api?source=lab'
~~~

### 8.4. Kiểm tra SPA deep link

~~~bash
curl -i http://localhost:8080/about
curl -i http://localhost:8080/settings/profile
~~~

Cả hai request trả 200 HTML từ `index.html`. Mở trực tiếp các URL sau trong browser:
- `http://localhost:8080/about`
- `http://localhost:8080/settings/profile`

Frontend JavaScript cần render đúng tiêu đề. Thử refresh browser tại `/about`; Nginx vẫn trả `index.html` thay vì 404.

### 8.5. Kiểm tra cùng origin trên browser

Mở `http://localhost:8080`, bấm **Tải dữ liệu API** và xem Developer Tools → Network:
- Document được tải từ localhost:8080.
- JavaScript được tải từ localhost:8080/assets/app.js.
- Fetch gọi localhost:8080/api/items?category=network.
- API response có Content-Type application/json.
- Không có request trực tiếp tới port 3000.

Do frontend và API cùng origin, lab không cần cấu hình CORS cho request này.

## 9. Quan sát log và kiểm tra routing

### 9.1. Xem access log

~~~bash
docker compose logs -f nginx
~~~

Hoặc đọc file log trong container:

~~~bash
docker compose exec nginx sh -c 'tail -f /var/log/nginx/access.log'
~~~

Quan sát status:
- `/assets/app.js` và `/about` trả 200.
- `/assets/missing.js` trả 404.
- `/api/health` trả status từ backend.
- `/api/unknown` trả 404 từ backend.
- `/api` trả 308.

Access log mặc định ghi request URI và status, nhưng chưa có upstream timing. Có thể thêm `log_format` trong context http ở nginx.conf nếu cần điều tra sâu hơn. Không ghi token, cookie hoặc query nhạy cảm vào log production.

### 9.2. Xem error log

~~~bash
docker compose exec nginx sh -c 'tail -n 100 /var/log/nginx/error.log'
~~~

Nếu API trả 502, kiểm tra:
- API container có healthy không?
- Service name có đúng là `api` không?
- Backend có listen `0.0.0.0:3000` không?
- Nginx và API có cùng Docker network không?
- Upstream port có đúng 3000 không?

Nếu Nginx không khởi động, chạy `nginx -t` và đọc dòng lỗi để xác định file/line.

### 9.3. Kiểm tra response Content-Type

~~~bash
curl -sS -D - -o /dev/null http://localhost:8080/about
curl -sS -D - -o /dev/null http://localhost:8080/assets/app.js
curl -sS -D - -o /dev/null http://localhost:8080/api/health
~~~

SPA fallback phải trả HTML; static JS phải trả JavaScript; API phải trả JSON. Nếu `/api/unknown` trả text/html, kiểm tra location matching và fallback. Nếu `/assets/missing.js` trả HTML, location asset chưa chặn fallback hoặc request đang vào virtual host khác.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| `/api/health` trả 502 | API không chạy, sai service/port hoặc Nginx không resolve upstream | `docker compose ps`, log API, kiểm tra upstream api:3000 |
| `/api/unknown` trả index.html | API bị SPA fallback bắt nhầm | Tạo location riêng `^~ /api/` trước fallback |
| `/assets/missing.js` trả 200 HTML | Static asset dùng chung fallback SPA | Dùng `try_files $uri =404` trong `/assets/` |
| Refresh `/about` trả 404 | Thiếu SPA fallback | Dùng `try_files $uri $uri/ /index.html` |
| `/api/items` trả 404 | proxy_pass đã strip prefix nhưng backend vẫn đợi /api/items, hoặc ngược lại | So sánh URI backend nhận và proxy_pass URI component |
| `/api` chuyển sai query | Redirect không giữ args hoặc client theo redirect không như mong đợi | Dùng `/api/$is_args$args`, kiểm tra Location header |
| Browser báo CORS | Frontend gọi API qua hostname/port khác | Dùng relative URL `/api/...` hoặc cấu hình CORS có chủ đích |
| Asset cũ sau deploy | Cache policy hoặc filename không fingerprint | Revalidate index.html, fingerprint asset |
| Nginx không khởi động sau API recreate | Upstream hostname đã resolve tại thời điểm Nginx load config và địa chỉ container thay đổi | Recreate/reload Nginx cùng API hoặc cấu hình DNS resolver động phù hợp |
| API container healthy nhưng Nginx trả 502 | Hai container không cùng network hoặc Nginx dùng sai upstream name | Kiểm tra Compose project/network và config hiệu lực |

### 10.1. Upstream DNS trong Docker Compose

Khi Nginx dùng upstream tĩnh `server api:3000`, hostname service được phân giải khi Nginx nạp cấu hình. Nếu container API bị recreate và nhận IP khác, Nginx có thể tiếp tục dùng địa chỉ đã phân giải trước đó cho tới khi reload/restart hoặc cấu hình DNS động phù hợp.

Trong lab, sau khi recreate API, có thể khởi động lại Nginx:

~~~bash
docker compose up -d --force-recreate api nginx
~~~

Trong production có service discovery/DNS động, chọn cấu hình resolver và cơ chế cập nhật upstream phù hợp phiên bản Nginx đang dùng. Không coi `depends_on` là cơ chế health check liên tục hoặc tự cập nhật địa chỉ upstream.

## 11. Mở rộng: TLS, host và triển khai production

Lab dùng HTTP trên localhost để tập trung vào routing. Khi đưa lên môi trường thật:
- Thay `server_name _` bằng hostname được quản lý.
- Cấu hình TLS certificate, private key và redirect HTTP sang HTTPS.
- Kiểm tra Host header và SNI nếu có nhiều virtual host.
- Giới hạn truy cập API/admin theo authentication và authorization ở backend.
- Không publish port backend nếu chỉ Nginx cần truy cập.
- Đặt security header phù hợp với ứng dụng.
- Dùng rate limit cho API theo identity/IP và policy đã xác định.
- Cấu hình access/error log, request ID và upstream timing.
- Kiểm tra health/readiness endpoint trước khi đưa node vào load balancer.
- Dùng immutable asset và cache policy theo content hash.
- Có rollout/rollback cho cả frontend bundle, API và Nginx config.

Nếu Nginx đứng sau load balancer, chỉ tin forwarded headers từ proxy đáng tin cậy. Không lấy X-Forwarded-For tùy tiện từ client để quyết định authorization hoặc rate-limit identity.

## 12. Bài tập thực hành

### Bài 1 — Tách prefix API

Đổi `proxy_pass http://api_backend;` thành `proxy_pass http://api_backend/;`. Gọi `/api/items`.

**Câu hỏi:** Vì sao backend trả 404?

**Gợi ý:** URI component `/` thay prefix location `/api/`, nên backend nhận `/items`. Cập nhật backend route hoặc khôi phục proxy_pass không có URI component.

### Bài 2 — API route sai bị trả index.html

Tạm bỏ location `/api/` rồi gọi `/api/unknown`.

**Câu hỏi:** Vì sao status có thể là 200 nhưng frontend không parse được JSON?

**Gợi ý:** SPA fallback trả `index.html`. Khôi phục location API riêng để backend trả JSON 404.

### Bài 3 — Asset thiếu trả 404

Xóa hoặc đổi tên `app.js` rồi tải lại trang.

**Câu hỏi:** Response của `/assets/app.js` cần là gì?

**Gợi ý:** 404 từ `try_files $uri =404`, không phải `index.html`.

### Bài 4 — Deep link

Mở trực tiếp `/settings/profile` rồi refresh.

**Câu hỏi:** Tại sao server vẫn phải trả `index.html`?

**Gợi ý:** Route được quản lý bởi SPA router ở browser; Nginx cần fallback cho các path ứng dụng không tương ứng file vật lý.

### Bài 5 — Query string trên redirect

Gọi `/api?source=mobile`.

**Câu hỏi:** Header Location cần giữ thông tin nào?

**Gợi ý:** `/api/?source=mobile`. Dùng `$is_args$args` trong URI redirect và kiểm tra bằng curl -i.

### Bài 6 — Kiểm tra API cùng origin

Mở Developer Tools và bấm tải dữ liệu.

**Câu hỏi:** Request API có cần CORS không?

**Gợi ý:** Không trong lab này vì document và API cùng scheme, host, port. Nếu frontend đổi origin, phải đánh giá CORS riêng.

### Bài 7 — Cache asset

Đổi nội dung `app.js` nhưng giữ nguyên tên file.

**Câu hỏi:** Vì sao browser có thể dùng bản cũ?

**Gợi ý:** Cache còn hiệu lực. Trong production, fingerprint tên file và cache dài cho asset bất biến; HTML entry point cần revalidate.

### Bài 8 — Backend recreate

Recreate API container rồi gọi lại `/api/health`.

**Câu hỏi:** Vì sao có thể cần reload Nginx?

**Gợi ý:** Upstream hostname tĩnh có thể đã được resolve khi Nginx load config. Reload giúp phân giải lại hostname trong mô hình lab này.

## 13. Checklist hoàn thành

- [ ] Docker Compose khởi động được API và Nginx.
- [ ] Chỉ Nginx publish port ra host.
- [ ] `nginx -t` thành công.
- [ ] `/` trả index.html.
- [ ] `/assets/app.js` trả JavaScript.
- [ ] `/assets/missing.js` trả 404.
- [ ] `/api/health` trả JSON 200.
- [ ] `/api/items?category=network` trả dữ liệu lọc.
- [ ] `/api/unknown` trả JSON 404, không trả index.html.
- [ ] `/api` redirect 308 sang `/api/` và giữ query.
- [ ] `/about` và `/settings/profile` tải được khi mở trực tiếp hoặc refresh.
- [ ] Frontend gọi API bằng relative URL cùng origin.
- [ ] Browser Network panel không gọi trực tiếp API port 3000.
- [ ] Access/error log cho phép xác định route và upstream lỗi.
- [ ] Hiểu được khác biệt `proxy_pass` có và không có URI component.

## 14. Tổng kết

Bài lab xây dựng một Nginx làm điểm vào duy nhất cho API, file tĩnh và SPA. Mỗi nhóm request có policy rõ:
- `/api/` được proxy tới upstream, giữ hoặc thay prefix theo hợp đồng `proxy_pass`.
- `/assets/` chỉ phục vụ file tồn tại và trả 404 nếu thiếu.
- Các route SPA fallback về `index.html`, cho phép deep link và refresh.
- `/api` được chuẩn hóa bằng redirect sang `/api/`.
- Frontend gọi API bằng relative URL nên cùng origin và không cần CORS trong topology lab.

Khi triển khai thực tế, cần kết hợp TLS, virtual host, cache policy, access control, rate limit, health check và observability. Quan trọng nhất là API route không bị SPA fallback che lỗi, asset thiếu không bị trả HTML 200, và backend chỉ được expose qua Nginx theo network policy đã định.

**Tài liệu tham khảo chính thức:**

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Location matching](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — try_files directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)
- [Nginx — Proxy module and proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Docker Compose — Services and depends_on](https://docs.docker.com/compose/how-tos/startup-order/)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
